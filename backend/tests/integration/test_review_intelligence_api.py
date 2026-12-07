from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from backend.app.application.container import ServiceContainer
from backend.app.application.dto.review_intelligence import (
    EvaluationDatasetPageDto,
    EvaluationDatasetStatsDto,
    ReviewChangeValue,
    ReviewDatasetPageDto,
    ReviewDatasetRecordDto,
    ReviewIntelligence,
    ReviewTrendPoint,
)

pytestmark = pytest.mark.anyio


class FakeReviewIntelligenceService:
    async def get_intelligence(self) -> ReviewIntelligence:
        return ReviewIntelligence(
            total_reviews=3,
            approval_rate=1 / 3,
            rejection_rate=1 / 3,
            modification_rate=1 / 3,
            modified_reviews=1,
            corrected_reviews=1,
            reviewer_correction_rate=1.0,
            root_cause_changes=1,
            impact_changes=0,
            consequence_changes=0,
            severity_changes=1,
            recommendation_changes=0,
            most_modified_root_causes=(
                ReviewChangeValue("Memory Exhaustion", 1),
            ),
            most_rejected_rca_categories=(
                ReviewChangeValue("root_cause", 1),
            ),
            most_modified_severity_levels=(
                ReviewChangeValue("P2 → P1", 1),
            ),
            approval_trends=(ReviewTrendPoint("2026-11-30", 1),),
            modification_trends=(ReviewTrendPoint("2026-11-30", 1),),
        )

    async def get_dataset(
        self,
        *,
        limit: int,
        cursor: str | None,
    ) -> ReviewDatasetPageDto:
        assert limit == 50
        assert cursor is None
        return ReviewDatasetPageDto(
            items=(
                ReviewDatasetRecordDto(
                    generated_rca={"root_cause": "Generated cause"},
                    reviewed_rca={"root_cause": "Corrected cause"},
                    approval_status="modified",
                    reviewed_at=datetime(2026, 12, 1, tzinfo=UTC),
                ),
            ),
            next_cursor="next",
        )

    async def get_evaluation_dataset(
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
    ) -> EvaluationDatasetPageDto:
        assert search is None
        assert approval_status == "modified"
        assert severity == "P2"
        assert category is None
        assert sort_by == "reviewed_at"
        assert sort_order == "desc"
        assert page == 2
        assert page_size == 10
        return EvaluationDatasetPageDto(
            items=(
                ReviewDatasetRecordDto(
                    generated_rca={"root_cause": "Generated cause"},
                    reviewed_rca={"root_cause": "Corrected cause"},
                    approval_status="modified",
                    reviewed_at=datetime(2026, 12, 1, tzinfo=UTC),
                ),
            ),
            total_samples=11,
            page=2,
            page_size=10,
        )

    async def get_dataset_stats(self) -> EvaluationDatasetStatsDto:
        return EvaluationDatasetStatsDto(
            total_samples=3,
            approved_samples=1,
            modified_samples=1,
            rejected_samples=1,
            approval_rate=1 / 3,
            modification_rate=1 / 3,
            rejection_rate=1 / 3,
            top_corrections=(ReviewChangeValue("Memory exhaustion", 1),),
            most_modified_rca_categories=(ReviewChangeValue("Root cause", 1),),
        )


async def test_review_intelligence_and_dataset_endpoints(
    client: AsyncClient,
    app: FastAPI,
) -> None:
    app.state.container = ServiceContainer(
        review_intelligence=FakeReviewIntelligenceService()
    )

    intelligence = await client.get("/api/v1/review-rca/intelligence")
    dataset = await client.get("/api/v1/review-rca/dataset", params={"limit": 50})
    evaluation_dataset = await client.get(
        "/api/v1/evaluation/dataset",
        params={
            "approval_status": "modified",
            "severity": "P2",
            "page": 2,
            "page_size": 10,
        },
    )
    dataset_stats = await client.get("/api/v1/evaluation/stats")

    assert intelligence.status_code == 200
    metrics = intelligence.json()
    assert metrics["reviewer_correction_rate"] == 1
    assert metrics["severity_changes"] == 1
    assert metrics["most_rejected_rca_categories"][0]["label"] == "root_cause"
    assert metrics["approval_trends"][0] == {
        "week": "2026-11-30",
        "count": 1,
    }

    assert dataset.status_code == 200
    result = dataset.json()
    assert result["items"] == [
        {
            "generated_rca": {"root_cause": "Generated cause"},
            "reviewed_rca": {"root_cause": "Corrected cause"},
            "approval_status": "modified",
            "reviewed_at": "2026-12-01T00:00:00Z",
        }
    ]
    assert result["next_cursor"] == "next"
    assert evaluation_dataset.status_code == 200
    evaluated = evaluation_dataset.json()
    assert evaluated["total_samples"] == 11
    assert evaluated["items"][0]["reviewed_at"] == "2026-12-01T00:00:00Z"
    assert dataset_stats.status_code == 200
    stats = dataset_stats.json()
    assert stats["total_samples"] == 3
    assert stats["approval_rate"] == pytest.approx(1 / 3)
    assert stats["top_corrections"][0]["label"] == "Memory exhaustion"
