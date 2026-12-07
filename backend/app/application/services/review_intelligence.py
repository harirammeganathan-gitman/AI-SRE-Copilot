from backend.app.application.dto.review_intelligence import (
    EvaluationDatasetPageDto,
    EvaluationDatasetStatsDto,
    ReviewChangeValue,
    ReviewDatasetPageDto,
    ReviewIntelligence,
    ReviewTrendPoint,
    build_evaluation_dataset_stats,
    to_dataset_page,
    to_evaluation_dataset_page,
)
from backend.app.application.exceptions import InvalidQueryError
from backend.app.domain.entities.incident_review_feedback import ReviewMetrics
from backend.app.domain.entities.review_intelligence import ReviewChangeCounts
from backend.app.domain.repositories.incident_review_feedback_repository import (
    IncidentReviewFeedbackRepository,
)


class DefaultReviewIntelligenceService:
    def __init__(
        self,
        repository: IncidentReviewFeedbackRepository,
    ) -> None:
        self._repository = repository

    async def get_intelligence(self) -> ReviewIntelligence:
        metrics = await self._repository.get_metrics()
        changes = await self._repository.get_review_intelligence()
        return self._build_intelligence(metrics, changes)

    async def get_dataset(
        self,
        *,
        limit: int,
        cursor: str | None,
    ) -> ReviewDatasetPageDto:
        try:
            page = await self._repository.list_feedback_dataset(
                limit=limit,
                cursor=cursor,
            )
        except ValueError as exc:
            raise InvalidQueryError(str(exc)) from exc
        return to_dataset_page(page)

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
        try:
            result = await self._repository.list_evaluation_dataset(
                search=search,
                approval_status=approval_status,
                severity=severity,
                category=category,
                sort_by=sort_by,
                sort_order=sort_order,
                page=page,
                page_size=page_size,
            )
        except ValueError as exc:
            raise InvalidQueryError(str(exc)) from exc
        return to_evaluation_dataset_page(result)

    async def get_dataset_stats(self) -> EvaluationDatasetStatsDto:
        metrics = await self._repository.get_metrics()
        changes = await self._repository.get_review_intelligence()
        return build_evaluation_dataset_stats(metrics, changes)

    @staticmethod
    def _build_intelligence(
        metrics: ReviewMetrics,
        changes: ReviewChangeCounts,
    ) -> ReviewIntelligence:
        return ReviewIntelligence(
            total_reviews=metrics.total_reviews,
            approval_rate=metrics.approval_rate,
            rejection_rate=metrics.rejection_rate,
            modification_rate=metrics.modification_rate,
            modified_reviews=changes.modified_reviews,
            corrected_reviews=changes.corrected_reviews,
            reviewer_correction_rate=(
                changes.corrected_reviews / changes.modified_reviews
                if changes.modified_reviews
                else 0.0
            ),
            root_cause_changes=changes.root_cause_changes,
            impact_changes=changes.impact_changes,
            consequence_changes=changes.consequence_changes,
            severity_changes=changes.severity_changes,
            recommendation_changes=changes.recommendation_changes,
            most_modified_root_causes=tuple(
                ReviewChangeValue(label=label, count=count)
                for label, count in changes.most_modified_root_causes
            ),
            most_rejected_rca_categories=tuple(
                ReviewChangeValue(label=label, count=count)
                for label, count in changes.most_rejected_rca_categories
            ),
            most_modified_severity_levels=tuple(
                ReviewChangeValue(label=label, count=count)
                for label, count in changes.most_modified_severity_levels
            ),
            approval_trends=tuple(
                ReviewTrendPoint(week=week, count=count)
                for week, count in changes.approvals_by_week
            ),
            modification_trends=tuple(
                ReviewTrendPoint(week=week, count=count)
                for week, count in changes.modifications_by_week
            ),
        )
