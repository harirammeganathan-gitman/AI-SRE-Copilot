from dataclasses import dataclass
from typing import Any
from uuid import UUID

from backend.app.domain.entities.incident_review_feedback import ReviewStatus


@dataclass(frozen=True, slots=True)
class ReviewRcaCommand:
    report_id: UUID
    review_status: ReviewStatus
    review_notes: str
    optional_modified_rca: dict[str, Any] | None = None
