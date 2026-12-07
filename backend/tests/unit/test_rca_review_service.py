from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from backend.app.application.dto.review import ReviewRcaCommand
from backend.app.application.exceptions import (
    InvalidQueryError,
    ResourceNotFoundError,
)
from backend.app.application.services.rca_review import DefaultRcaReviewService
from backend.app.domain.entities.incident_review_feedback import (
    IncidentReviewFeedback,
    ReviewMetrics,
)
from backend.app.domain.entities.rca_report import RcaReport
from backend.app.domain.value_objects.rca_evidence import RcaEvidenceClaim
from backend.app.domain.value_objects.statuses import RcaReportStatus


class FakeReportRepository:
    def __init__(self, report: RcaReport | None) -> None:
        self.report = report

    async def get_by_id(self, report_id: UUID) -> RcaReport | None:
        return self.report if self.report and report_id == self.report.report_id else None


class FakeReviewRepository:
    def __init__(self) -> None:
        self.feedback: list[IncidentReviewFeedback] = []
        self.metrics = ReviewMetrics(4, 2, 1, 1)

    async def create(
        self,
        feedback: IncidentReviewFeedback,
    ) -> IncidentReviewFeedback:
        self.feedback.append(feedback)
        return feedback

    async def list_by_report(
        self,
        report_id: UUID,
        *,
        limit: int,
    ) -> tuple[IncidentReviewFeedback, ...]:
        return tuple(
            item for item in self.feedback if item.report_id == report_id
        )[:limit]

    async def get_metrics(self) -> ReviewMetrics:
        return self.metrics


def _report() -> RcaReport:
    return RcaReport(
        report_id=uuid4(),
        incident_id=uuid4(),
        status=RcaReportStatus.COMPLETED,
        version=3,
        generated_at=datetime.now(UTC),
        root_cause="Generated root cause",
        impact="Generated impact",
        resolution="Generated resolution",
        confidence=0.8,
        severity="P2",
        recommendations=("Generated recommendation",),
        evidence_claims=(
            RcaEvidenceClaim(
                category="root_cause",
                claim="Generated root cause",
                source_ids=("chunk-1",),
            ),
        ),
    )


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("review_status", "approved", "rejected", "modified"),
    [
        ("approved", True, False, False),
        ("rejected", False, True, False),
    ],
)
async def test_review_service_records_approve_and_reject_actions(
    review_status: str,
    approved: bool,
    rejected: bool,
    modified: bool,
) -> None:
    report = _report()
    review_repository = FakeReviewRepository()
    service = DefaultRcaReviewService(
        FakeReportRepository(report),
        review_repository,
    )

    result = await service.review(
        ReviewRcaCommand(
            report_id=report.report_id,
            review_status=review_status,  # type: ignore[arg-type]
            review_notes="Checked against the incident evidence.",
        )
    )

    assert (result.approved, result.rejected, result.modified) == (
        approved,
        rejected,
        modified,
    )
    assert result.review_notes == "Checked against the incident evidence."
    assert result.modified_rca is None
    assert review_repository.feedback == [result]


@pytest.mark.anyio
async def test_modify_review_stores_full_snapshot_without_changing_original_report() -> None:
    report = _report()
    review_repository = FakeReviewRepository()
    service = DefaultRcaReviewService(
        FakeReportRepository(report),
        review_repository,
    )

    result = await service.review(
        ReviewRcaCommand(
            report_id=report.report_id,
            review_status="modified",
            review_notes="Updated the cause based on responder review.",
            optional_modified_rca={
                "root_cause": "Reviewer-corrected root cause",
                "consequences": ["Customer requests remained queued."],
                "recommendations": ["Reviewer recommendation"],
            },
        )
    )

    assert result.modified is True
    assert result.modified_rca is not None
    assert result.modified_rca["root_cause"] == "Reviewer-corrected root cause"
    assert result.modified_rca["impact"] == "Generated impact"
    assert result.modified_rca["recommendations"] == ["Reviewer recommendation"]
    assert result.modified_rca["consequences"] == [
        "Customer requests remained queued."
    ]
    assert result.modified_rca["evidence"] == [
        {
            "category": "root_cause",
            "claim": "Generated root cause",
            "source_ids": ["chunk-1"],
        }
    ]
    assert report.root_cause == "Generated root cause"


@pytest.mark.anyio
async def test_review_service_requires_modified_content_and_existing_report() -> None:
    report = _report()
    service = DefaultRcaReviewService(
        FakeReportRepository(report),
        FakeReviewRepository(),
    )

    with pytest.raises(InvalidQueryError, match="require modified RCA content"):
        await service.review(
            ReviewRcaCommand(
                report_id=report.report_id,
                review_status="modified",
                review_notes="",
            )
        )
    with pytest.raises(ResourceNotFoundError):
        await service.review(
            ReviewRcaCommand(
                report_id=uuid4(),
                review_status="approved",
                review_notes="",
            )
        )


@pytest.mark.anyio
async def test_review_metrics_returns_approval_rejection_and_modification_rates() -> None:
    service = DefaultRcaReviewService(
        FakeReportRepository(None),
        FakeReviewRepository(),
    )

    metrics = await service.get_metrics()

    assert metrics.total_reviews == 4
    assert metrics.approval_rate == 0.5
    assert metrics.rejection_rate == 0.25
    assert metrics.modification_rate == 0.25
    empty_metrics = ReviewMetrics(0, 0, 0, 0)
    assert empty_metrics.approval_rate == 0
    assert empty_metrics.rejection_rate == 0
    assert empty_metrics.modification_rate == 0
