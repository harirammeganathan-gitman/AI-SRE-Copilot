from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from backend.app.application.dto.review import ReviewRcaCommand
from backend.app.application.exceptions import InvalidQueryError, ResourceNotFoundError
from backend.app.domain.entities.incident_review_feedback import (
    IncidentReviewFeedback,
    ReviewMetrics,
)
from backend.app.domain.entities.rca_report import RcaReport
from backend.app.domain.repositories.incident_review_feedback_repository import (
    IncidentReviewFeedbackRepository,
)
from backend.app.domain.repositories.rca_report_repository import RcaReportRepository


class DefaultRcaReviewService:
    def __init__(
        self,
        report_repository: RcaReportRepository,
        review_repository: IncidentReviewFeedbackRepository,
    ) -> None:
        self._report_repository = report_repository
        self._review_repository = review_repository

    async def review(self, command: ReviewRcaCommand) -> IncidentReviewFeedback:
        report = await self._report_repository.get_by_id(command.report_id)
        if report is None:
            raise ResourceNotFoundError("RCA report was not found")
        if command.review_status == "modified":
            if not command.optional_modified_rca:
                raise InvalidQueryError("Modified reviews require modified RCA content")
            modified_rca = self._modified_snapshot(report, command.optional_modified_rca)
        else:
            if command.optional_modified_rca is not None:
                raise InvalidQueryError(
                    "Modified RCA content is only valid for a modified review"
                )
            modified_rca = None

        flags = {
            "approved": (True, False, False),
            "rejected": (False, True, False),
            "modified": (False, False, True),
        }[command.review_status]
        feedback = IncidentReviewFeedback(
            id=uuid4(),
            incident_id=report.incident_id,
            report_id=report.report_id,
            review_status=command.review_status,
            approved=flags[0],
            rejected=flags[1],
            modified=flags[2],
            review_notes=command.review_notes,
            reviewed_at=datetime.now(UTC),
            modified_rca=modified_rca,
        )
        return await self._review_repository.create(feedback)

    async def list_history(
        self,
        report_id: UUID,
        *,
        limit: int,
    ) -> tuple[IncidentReviewFeedback, ...]:
        report = await self._report_repository.get_by_id(report_id)
        if report is None:
            raise ResourceNotFoundError("RCA report was not found")
        return await self._review_repository.list_by_report(report_id, limit=limit)

    async def get_metrics(self) -> ReviewMetrics:
        return await self._review_repository.get_metrics()

    @staticmethod
    def _modified_snapshot(
        report: RcaReport,
        changes: dict[str, Any],
    ) -> dict[str, object]:
        snapshot: dict[str, object] = {
            "report_id": str(report.report_id),
            "incident_id": str(report.incident_id),
            "version": report.version,
            "status": report.status.value,
            "generated_at": report.generated_at.isoformat(),
            "root_cause": report.root_cause,
            "impact": report.impact,
            "resolution": report.resolution,
            "severity": report.severity,
            "confidence_score": report.confidence,
            "recommendations": list(report.recommendations),
            "preventive_actions": list(report.preventive_actions),
            "limitations": list(report.limitations),
            "consistency_score": report.consistency_score,
            "degraded": report.degraded,
            "evidence": [
                {
                    "category": claim.category,
                    "claim": claim.claim,
                    "source_ids": list(claim.source_ids),
                }
                for claim in report.evidence_claims
            ],
            "consequences": [
                claim.claim
                for claim in report.evidence_claims
                if claim.category == "consequence"
            ],
        }
        snapshot.update(changes)
        return snapshot
