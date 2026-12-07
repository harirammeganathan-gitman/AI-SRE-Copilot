from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, model_validator

from backend.app.interfaces.api.schemas.common import ApiSchema

ReviewStatusValue = Literal["approved", "rejected", "modified"]


class ModifiedRcaInput(ApiSchema):
    root_cause: str | None = Field(default=None, min_length=1, max_length=4000)
    impact: str | None = Field(default=None, min_length=1, max_length=4000)
    resolution: str | None = Field(default=None, min_length=1, max_length=4000)
    severity: Literal["P1", "P2", "P3", "P4", "unknown"] | None = None
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    consequences: list[str] | None = Field(default=None, max_length=100)
    recommendations: list[str] | None = Field(default=None, max_length=100)
    preventive_actions: list[str] | None = Field(default=None, max_length=100)
    limitations: list[str] | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def require_changes(self) -> "ModifiedRcaInput":
        if not self.model_fields_set:
            raise ValueError("At least one RCA field must be provided")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Modified RCA fields must not be null")
        return self


class RcaReviewRequest(ApiSchema):
    report_id: UUID
    review_status: ReviewStatusValue
    review_notes: str = Field(default="", max_length=4000)
    optional_modified_rca: ModifiedRcaInput | None = None

    @model_validator(mode="after")
    def validate_modified_content(self) -> "RcaReviewRequest":
        if self.review_status == "modified" and self.optional_modified_rca is None:
            raise ValueError("Modified reviews require optional_modified_rca")
        if self.review_status != "modified" and self.optional_modified_rca is not None:
            raise ValueError(
                "optional_modified_rca is only valid for modified reviews"
            )
        return self


class RcaReviewFeedbackResponse(ApiSchema):
    id: UUID
    incident_id: UUID
    report_id: UUID
    review_status: ReviewStatusValue
    approved: bool
    rejected: bool
    modified: bool
    review_notes: str
    reviewed_at: datetime
    modified_rca: dict[str, Any] | None


class RcaReviewHistoryResponse(ApiSchema):
    report_id: UUID
    reviews: list[RcaReviewFeedbackResponse]


class RcaReviewMetricsResponse(ApiSchema):
    total_reviews: int = Field(ge=0)
    approved_count: int = Field(ge=0)
    rejected_count: int = Field(ge=0)
    modified_count: int = Field(ge=0)
    approval_rate: float = Field(ge=0.0, le=1.0)
    rejection_rate: float = Field(ge=0.0, le=1.0)
    modification_rate: float = Field(ge=0.0, le=1.0)
