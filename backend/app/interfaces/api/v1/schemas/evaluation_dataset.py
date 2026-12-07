from datetime import datetime
from typing import Any

from pydantic import Field

from backend.app.interfaces.api.schemas.common import ApiSchema
from backend.app.interfaces.api.v1.schemas.review_intelligence import (
    ReviewChangeCountResponse,
)


class EvaluationDatasetRecordResponse(ApiSchema):
    generated_rca: dict[str, Any]
    reviewed_rca: dict[str, Any]
    approval_status: str
    reviewed_at: datetime


class EvaluationDatasetPageResponse(ApiSchema):
    items: list[EvaluationDatasetRecordResponse]
    total_samples: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)


class EvaluationDatasetStatsResponse(ApiSchema):
    total_samples: int = Field(ge=0)
    approved_samples: int = Field(ge=0)
    modified_samples: int = Field(ge=0)
    rejected_samples: int = Field(ge=0)
    approval_rate: float = Field(ge=0.0, le=1.0)
    modification_rate: float = Field(ge=0.0, le=1.0)
    rejection_rate: float = Field(ge=0.0, le=1.0)
    top_corrections: list[ReviewChangeCountResponse]
    most_modified_rca_categories: list[ReviewChangeCountResponse]
