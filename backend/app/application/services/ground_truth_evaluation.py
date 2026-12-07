from collections import defaultdict
from datetime import timedelta
from typing import Any

from backend.app.application.dto.ground_truth_evaluation import (
    EvaluationAccuracyTrend,
    EvaluationCategoryAccuracy,
    EvaluationCategoryCount,
    EvaluationComparisonPage,
    EvaluationComparisonRecord,
    GroundTruthEvaluationMetrics,
)
from backend.app.application.exceptions import InvalidQueryError
from backend.app.domain.entities.ground_truth_evaluation import (
    GroundTruthEvaluationRecord,
)
from backend.app.domain.repositories.incident_review_feedback_repository import (
    IncidentReviewFeedbackRepository,
)

_CATEGORIES = (
    ("Root Cause", "root_cause"),
    ("Severity", "severity"),
    ("Impact", "impact"),
    ("Consequences", "consequences"),
    ("Recommendations", "recommendations"),
)


class DefaultGroundTruthEvaluationService:
    def __init__(
        self,
        repository: IncidentReviewFeedbackRepository,
    ) -> None:
        self._repository = repository

    async def get_metrics(self) -> GroundTruthEvaluationMetrics:
        totals = self._new_totals()
        weekly: dict[str, dict[str, Any]] = {}
        changed_categories: defaultdict[str, int] = defaultdict(int)
        cursor: str | None = None
        while True:
            page = await self._repository.list_ground_truth_evaluation_comparisons(
                limit=1000,
                cursor=cursor,
            )
            for record in page.items:
                comparison, accepted, recommendation_count = self._compare(record)
                self._add_status(totals, record.approval_status)
                week = self._week(record)
                week_totals = weekly.setdefault(week, self._new_totals())
                self._add_status(week_totals, record.approval_status)
                self._add_comparison(totals, comparison, accepted, recommendation_count)
                self._add_comparison(
                    week_totals,
                    comparison,
                    accepted,
                    recommendation_count,
                )
                if record.approval_status == "modified":
                    for label, field in _CATEGORIES:
                        if comparison.field_comparison[field] is False:
                            changed_categories[label] += 1
            if page.next_cursor is None:
                break
            if page.next_cursor == cursor:
                raise RuntimeError("Evaluation comparison pagination did not advance")
            cursor = page.next_cursor

        categories = self._category_accuracy(totals)
        total_reviews = totals["total_reviews"]
        return GroundTruthEvaluationMetrics(
            total_reviews=total_reviews,
            evaluated_samples=totals["evaluated_samples"],
            approved_samples=totals["approved_samples"],
            modified_samples=totals["modified_samples"],
            rejected_samples=totals["rejected_samples"],
            root_cause_accuracy=self._accuracy(totals, "root_cause"),
            severity_accuracy=self._accuracy(totals, "severity"),
            impact_accuracy=self._accuracy(totals, "impact"),
            consequence_accuracy=self._accuracy(totals, "consequences"),
            recommendation_acceptance_rate=self._accuracy(
                totals,
                "recommendations",
            ),
            overall_accuracy=self._overall_accuracy(categories),
            approval_rate=(
                totals["approved_samples"] / total_reviews if total_reviews else 0.0
            ),
            modification_rate=(
                totals["modified_samples"] / total_reviews if total_reviews else 0.0
            ),
            rejection_rate=(
                totals["rejected_samples"] / total_reviews if total_reviews else 0.0
            ),
            category_accuracy=categories,
            top_modified_categories=tuple(
                EvaluationCategoryCount(label=label, count=count)
                for label, count in sorted(
                    changed_categories.items(),
                    key=lambda item: (-item[1], item[0]),
                )
            ),
            accuracy_trends=tuple(
                self._trend(week, weekly[week])
                for week in sorted(weekly)
            ),
        )

    async def get_comparisons(
        self,
        *,
        limit: int,
        cursor: str | None,
    ) -> EvaluationComparisonPage:
        try:
            page = await self._repository.list_ground_truth_evaluation_comparisons(
                limit=limit,
                cursor=cursor,
            )
        except ValueError as exc:
            raise InvalidQueryError(str(exc)) from exc
        return EvaluationComparisonPage(
            items=tuple(
                self._compare(record)[0]
                for record in page.items
            ),
            next_cursor=page.next_cursor,
        )

    @staticmethod
    def _new_totals() -> dict[str, Any]:
        return {
            "total_reviews": 0,
            "approved_samples": 0,
            "modified_samples": 0,
            "rejected_samples": 0,
            "evaluated_samples": 0,
            "categories": {
                field: {"correct": 0, "evaluated": 0}
                for _, field in _CATEGORIES
            },
        }

    @staticmethod
    def _add_status(totals: dict[str, Any], status: str) -> None:
        totals["total_reviews"] += 1
        status_key = f"{status}_samples"
        if status_key in totals:
            totals[status_key] += 1

    @classmethod
    def _add_comparison(
        cls,
        totals: dict[str, Any],
        comparison: EvaluationComparisonRecord,
        accepted_recommendations: int,
        generated_recommendations: int,
    ) -> None:
        if comparison.reviewed_rca is None:
            return
        totals["evaluated_samples"] += 1
        for _, field in _CATEGORIES[:-1]:
            matched = comparison.field_comparison[field]
            if matched is not None:
                totals["categories"][field]["evaluated"] += 1
                totals["categories"][field]["correct"] += int(matched)
        if generated_recommendations:
            totals["categories"]["recommendations"]["evaluated"] += (
                generated_recommendations
            )
            totals["categories"]["recommendations"]["correct"] += (
                accepted_recommendations
            )

    @classmethod
    def _category_accuracy(
        cls,
        totals: dict[str, Any],
    ) -> tuple[EvaluationCategoryAccuracy, ...]:
        output: list[EvaluationCategoryAccuracy] = []
        for label, field in _CATEGORIES:
            values = totals["categories"][field]
            evaluated = values["evaluated"]
            output.append(
                EvaluationCategoryAccuracy(
                    category=label,
                    accuracy=values["correct"] / evaluated if evaluated else None,
                    correct_items=values["correct"],
                    evaluated_items=evaluated,
                )
            )
        return tuple(output)

    @classmethod
    def _accuracy(cls, totals: dict[str, Any], field: str) -> float | None:
        values = totals["categories"][field]
        evaluated = values["evaluated"]
        return values["correct"] / evaluated if evaluated else None

    @staticmethod
    def _overall_accuracy(
        categories: tuple[EvaluationCategoryAccuracy, ...],
    ) -> float | None:
        values = [
            item.accuracy
            for item in categories
            if item.accuracy is not None
        ]
        return sum(values) / len(values) if values else None

    @classmethod
    def _trend(cls, week: str, totals: dict[str, Any]) -> EvaluationAccuracyTrend:
        categories = cls._category_accuracy(totals)
        eligible = totals["evaluated_samples"]
        return EvaluationAccuracyTrend(
            week=week,
            overall_accuracy=cls._overall_accuracy(categories),
            evaluated_samples=eligible,
        )

    @classmethod
    def _compare(
        cls,
        record: GroundTruthEvaluationRecord,
    ) -> tuple[EvaluationComparisonRecord, int, int]:
        generated = record.generated_rca
        reviewed = record.reviewed_rca
        if reviewed is None:
            field_comparison: dict[str, bool | None] = {
                field: None for _, field in _CATEGORIES
            }
            acceptance_rate = None
            accepted = recommendation_count = 0
        else:
            field_comparison = {
                "root_cause": cls._same_text(
                    generated.get("root_cause"),
                    reviewed.get("root_cause"),
                ),
                "severity": cls._same_text(
                    generated.get("severity"),
                    reviewed.get("severity"),
                ),
                "impact": cls._same_text(
                    generated.get("impact"),
                    reviewed.get("impact"),
                ),
                "consequences": (
                    cls._consequences(generated)
                    == cls._consequences(reviewed)
                ),
            }
            generated_recommendations = cls._normalized_values(
                generated.get("recommendations")
            )
            reviewed_recommendations = cls._normalized_values(
                reviewed.get("recommendations")
            )
            field_comparison["recommendations"] = (
                generated_recommendations == reviewed_recommendations
            )
            recommendation_count = len(generated_recommendations)
            accepted = len(generated_recommendations & reviewed_recommendations)
            acceptance_rate = (
                accepted / recommendation_count if recommendation_count else None
            )

        return (
            EvaluationComparisonRecord(
                generated_rca=generated,
                reviewed_rca=reviewed,
                approval_status=record.approval_status,
                reviewed_at=record.reviewed_at,
                field_comparison=field_comparison,
                recommendation_acceptance=acceptance_rate,
            ),
            accepted,
            recommendation_count,
        )

    @staticmethod
    def _same_text(left: Any, right: Any) -> bool | None:
        if not isinstance(left, str) or not isinstance(right, str):
            return None
        normalized_left = left.strip().casefold()
        normalized_right = right.strip().casefold()
        if not normalized_left or not normalized_right:
            return None
        return normalized_left == normalized_right

    @classmethod
    def _consequences(cls, rca: dict[str, Any]) -> tuple[str, ...]:
        values = rca.get("consequences")
        if not isinstance(values, list):
            evidence = rca.get("evidence")
            values = [
                item.get("claim")
                for item in evidence
                if isinstance(item, dict) and item.get("category") == "consequence"
            ] if isinstance(evidence, list) else []
        return tuple(sorted(cls._normalized_values(values)))

    @staticmethod
    def _normalized_values(value: Any) -> set[str]:
        if not isinstance(value, list):
            return set()
        return {
            item.strip().casefold()
            for item in value
            if isinstance(item, str) and item.strip()
        }

    @staticmethod
    def _week(record: GroundTruthEvaluationRecord) -> str:
        reviewed_date = record.reviewed_at.date()
        return (reviewed_date - timedelta(days=reviewed_date.weekday())).isoformat()
