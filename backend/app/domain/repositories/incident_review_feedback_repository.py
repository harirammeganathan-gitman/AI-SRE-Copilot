from typing import Protocol
from uuid import UUID

from backend.app.domain.entities.ground_truth_evaluation import (
    GroundTruthEvaluationPage,
)
from backend.app.domain.entities.incident_review_feedback import (
    IncidentReviewFeedback,
    ReviewMetrics,
)
from backend.app.domain.entities.review_intelligence import (
    EvaluationDatasetPage,
    ReviewChangeCounts,
    ReviewDatasetPage,
)


class IncidentReviewFeedbackRepository(Protocol):
    async def create(
        self,
        feedback: IncidentReviewFeedback,
    ) -> IncidentReviewFeedback: ...

    async def list_by_report(
        self,
        report_id: UUID,
        *,
        limit: int,
    ) -> tuple[IncidentReviewFeedback, ...]: ...

    async def get_metrics(self) -> ReviewMetrics: ...

    async def get_review_intelligence(self) -> ReviewChangeCounts: ...

    async def list_feedback_dataset(
        self,
        *,
        limit: int,
        cursor: str | None,
    ) -> ReviewDatasetPage: ...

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
    ) -> EvaluationDatasetPage: ...

    async def list_ground_truth_evaluation_comparisons(
        self,
        *,
        limit: int,
        cursor: str | None,
    ) -> GroundTruthEvaluationPage: ...
