from datetime import UTC, datetime
from uuid import uuid4

import pytest

from backend.app.application.services.review_intelligence import (
    DefaultReviewIntelligenceService,
)
from backend.app.domain.entities.incident_review_feedback import ReviewMetrics
from backend.app.domain.entities.review_intelligence import (
    EvaluationDatasetPage,
    ReviewChangeCounts,
    ReviewDatasetPage,
    ReviewDatasetRecord,
)


class FakeReviewRepository:
    def __init__(self) -> None:
        self.changes = ReviewChangeCounts(
            modified_reviews=4,
            root_cause_changes=2,
            impact_changes=1,
            consequence_changes=1,
            severity_changes=1,
            recommendation_changes=3,
            corrected_reviews=3,
            approvals_by_week=(("2026-11-30", 5),),
            modifications_by_week=(("2026-11-30", 4),),
            most_modified_root_causes=(("Memory Exhaustion", 2),),
            most_rejected_rca_categories=(("root_cause", 3),),
            most_modified_severity_levels=(("P2 → P1", 1),),
        )
        self.dataset_page = ReviewDatasetPage(
            items=(
                ReviewDatasetRecord(
                    review_id=uuid4(),
                    reviewed_at=datetime.now(UTC),
                    generated_rca={"root_cause": "Generated"},
                    reviewed_rca={"root_cause": "Reviewed"},
                    approval_status="modified",
                ),
            ),
            next_cursor="next-page",
        )

    async def get_metrics(self) -> ReviewMetrics:
        return ReviewMetrics(10, 5, 1, 4)

    async def get_review_intelligence(self) -> ReviewChangeCounts:
        return self.changes

    async def list_feedback_dataset(
        self,
        *,
        limit: int,
        cursor: str | None,
    ) -> ReviewDatasetPage:
        assert limit == 50
        assert cursor == "cursor"
        return self.dataset_page

    async def list_evaluation_dataset(
        self,
        *,
        search: str | None,
        approval_status: str | None,
        severity: str | None,
        category: str | None,
        sort_by: str,
        sort_order: str,
        page: int,
        page_size: int,
    ) -> EvaluationDatasetPage:
        assert search == "memory"
        assert approval_status == "modified"
        assert severity == "P2"
        assert category == "root_cause"
        assert sort_by == "root_cause"
        assert sort_order == "asc"
        assert page == 2
        assert page_size == 10
        record = self.dataset_page.items[0]
        return EvaluationDatasetPage(
            items=(record,),
            total_samples=11,
            page=page,
            page_size=page_size,
        )


@pytest.mark.anyio
async def test_review_intelligence_calculates_rates_corrections_and_trends() -> None:
    intelligence = await DefaultReviewIntelligenceService(
        FakeReviewRepository()
    ).get_intelligence()

    assert intelligence.approval_rate == 0.5
    assert intelligence.rejection_rate == 0.1
    assert intelligence.modification_rate == 0.4
    assert intelligence.reviewer_correction_rate == 0.75
    assert intelligence.root_cause_changes == 2
    assert intelligence.recommendation_changes == 3
    assert intelligence.most_modified_root_causes[0].label == "Memory Exhaustion"
    assert intelligence.most_rejected_rca_categories[0].label == "root_cause"
    assert intelligence.approval_trends[0].week == "2026-11-30"


@pytest.mark.anyio
async def test_review_dataset_preserves_generated_and_reviewed_versions() -> None:
    page = await DefaultReviewIntelligenceService(
        FakeReviewRepository()
    ).get_dataset(limit=50, cursor="cursor")

    assert page.items[0].generated_rca == {"root_cause": "Generated"}
    assert page.items[0].reviewed_rca == {"root_cause": "Reviewed"}
    assert page.items[0].approval_status == "modified"
    assert page.next_cursor == "next-page"


@pytest.mark.anyio
async def test_evaluation_dataset_applies_filters_and_returns_pagination() -> None:
    page = await DefaultReviewIntelligenceService(
        FakeReviewRepository()
    ).get_evaluation_dataset(
        search="memory",
        approval_status="modified",
        severity="P2",
        category="root_cause",
        sort_by="root_cause",
        sort_order="asc",
        page=2,
        page_size=10,
    )

    assert page.total_samples == 11
    assert page.page == 2
    assert page.page_size == 10
    assert page.items[0].reviewed_at.tzinfo is not None


@pytest.mark.anyio
async def test_evaluation_dataset_stats_include_rates_and_correction_categories() -> None:
    stats = await DefaultReviewIntelligenceService(
        FakeReviewRepository()
    ).get_dataset_stats()

    assert stats.total_samples == 10
    assert stats.approved_samples == 5
    assert stats.modified_samples == 4
    assert stats.rejected_samples == 1
    assert stats.approval_rate == 0.5
    assert stats.modification_rate == 0.4
    assert stats.rejection_rate == 0.1
    assert stats.top_corrections[0].label == "Memory Exhaustion"
    assert stats.most_modified_rca_categories[0].label == "Recommendations"


@pytest.mark.anyio
async def test_reviewer_correction_rate_is_zero_when_no_reviews_were_modified() -> None:
    repository = FakeReviewRepository()
    repository.changes = ReviewChangeCounts(
        modified_reviews=0,
        root_cause_changes=0,
        impact_changes=0,
        consequence_changes=0,
        severity_changes=0,
        recommendation_changes=0,
        corrected_reviews=0,
        approvals_by_week=(),
        modifications_by_week=(),
        most_modified_root_causes=(),
        most_rejected_rca_categories=(),
        most_modified_severity_levels=(),
    )

    intelligence = await DefaultReviewIntelligenceService(repository).get_intelligence()

    assert intelligence.reviewer_correction_rate == 0
