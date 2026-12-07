from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class EvaluationCategoryCount:
    label: str
    count: int


@dataclass(frozen=True, slots=True)
class EvaluationCategoryAccuracy:
    category: str
    accuracy: float | None
    correct_items: int
    evaluated_items: int


@dataclass(frozen=True, slots=True)
class EvaluationAccuracyTrend:
    week: str
    overall_accuracy: float | None
    evaluated_samples: int


@dataclass(frozen=True, slots=True)
class EvaluationComparisonRecord:
    generated_rca: dict[str, Any]
    reviewed_rca: dict[str, Any] | None
    approval_status: str
    reviewed_at: datetime
    field_comparison: dict[str, bool | None]
    recommendation_acceptance: float | None


@dataclass(frozen=True, slots=True)
class EvaluationComparisonPage:
    items: tuple[EvaluationComparisonRecord, ...]
    next_cursor: str | None


@dataclass(frozen=True, slots=True)
class GroundTruthEvaluationMetrics:
    total_reviews: int
    evaluated_samples: int
    approved_samples: int
    modified_samples: int
    rejected_samples: int
    root_cause_accuracy: float | None
    severity_accuracy: float | None
    impact_accuracy: float | None
    consequence_accuracy: float | None
    recommendation_acceptance_rate: float | None
    overall_accuracy: float | None
    approval_rate: float
    modification_rate: float
    rejection_rate: float
    category_accuracy: tuple[EvaluationCategoryAccuracy, ...]
    top_modified_categories: tuple[EvaluationCategoryCount, ...]
    accuracy_trends: tuple[EvaluationAccuracyTrend, ...]
