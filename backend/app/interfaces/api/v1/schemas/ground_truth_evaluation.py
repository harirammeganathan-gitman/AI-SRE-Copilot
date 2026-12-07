from datetime import datetime
from typing import Any

from pydantic import Field

from backend.app.interfaces.api.schemas.common import ApiSchema
from backend.app.interfaces.api.v1.schemas.review_intelligence import (
    ReviewChangeCountResponse,
)


class EvaluationCategoryAccuracyResponse(ApiSchema):
    category: str
    accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    correct_items: int = Field(ge=0)
    evaluated_items: int = Field(ge=0)


class EvaluationAccuracyTrendResponse(ApiSchema):
    week: str
    overall_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    evaluated_samples: int = Field(ge=0)


class GroundTruthEvaluationMetricsResponse(ApiSchema):
    total_reviews: int = Field(ge=0)
    evaluated_samples: int = Field(ge=0)
    approved_samples: int = Field(ge=0)
    modified_samples: int = Field(ge=0)
    rejected_samples: int = Field(ge=0)
    root_cause_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    severity_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    impact_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    consequence_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    recommendation_acceptance_rate: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )
    overall_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    approval_rate: float = Field(ge=0.0, le=1.0)
    modification_rate: float = Field(ge=0.0, le=1.0)
    rejection_rate: float = Field(ge=0.0, le=1.0)
    category_accuracy: list[EvaluationCategoryAccuracyResponse]
    top_modified_categories: list[ReviewChangeCountResponse]
    accuracy_trends: list[EvaluationAccuracyTrendResponse]


class EvaluationComparisonRecordResponse(ApiSchema):
    generated_rca: dict[str, Any]
    reviewed_rca: dict[str, Any] | None
    approval_status: str
    reviewed_at: datetime
    field_comparison: dict[str, bool | None]
    recommendation_acceptance: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )


class EvaluationComparisonPageResponse(ApiSchema):
    items: list[EvaluationComparisonRecordResponse]
    next_cursor: str | None
