from datetime import datetime
from typing import Any

from backend.app.interfaces.api.schemas.common import ApiSchema


class ReviewChangeCountResponse(ApiSchema):
    label: str
    count: int


class ReviewTrendPointResponse(ApiSchema):
    week: str
    count: int


class ReviewIntelligenceResponse(ApiSchema):
    total_reviews: int
    approval_rate: float
    rejection_rate: float
    modification_rate: float
    modified_reviews: int
    corrected_reviews: int
    reviewer_correction_rate: float
    root_cause_changes: int
    impact_changes: int
    consequence_changes: int
    severity_changes: int
    recommendation_changes: int
    most_modified_root_causes: list[ReviewChangeCountResponse]
    most_rejected_rca_categories: list[ReviewChangeCountResponse]
    most_modified_severity_levels: list[ReviewChangeCountResponse]
    approval_trends: list[ReviewTrendPointResponse]
    modification_trends: list[ReviewTrendPointResponse]


class ReviewDatasetRecordResponse(ApiSchema):
    generated_rca: dict[str, Any]
    reviewed_rca: dict[str, Any]
    approval_status: str
    reviewed_at: datetime


class ReviewDatasetResponse(ApiSchema):
    items: list[ReviewDatasetRecordResponse]
    next_cursor: str | None
