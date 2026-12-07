from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from backend.app.domain.exceptions import DomainValidationError

ReviewStatus = Literal["approved", "rejected", "modified"]


@dataclass(frozen=True, slots=True)
class IncidentReviewFeedback:
    id: UUID
    incident_id: UUID
    report_id: UUID
    review_status: ReviewStatus
    approved: bool
    rejected: bool
    modified: bool
    review_notes: str
    reviewed_at: datetime
    modified_rca: dict[str, object] | None = None

    def __post_init__(self) -> None:
        expected_flags = {
            "approved": (True, False, False),
            "rejected": (False, True, False),
            "modified": (False, False, True),
        }
        if self.review_status not in expected_flags:
            raise DomainValidationError("Review status must be approved, rejected, or modified")
        flags = (self.approved, self.rejected, self.modified)
        if flags != expected_flags[self.review_status]:
            raise DomainValidationError("Review flags must match the review status")
        if (self.review_status == "modified") != (self.modified_rca is not None):
            raise DomainValidationError("Modified reviews must contain an RCA snapshot")
        if self.reviewed_at.utcoffset() is None:
            raise DomainValidationError("Review timestamp must be timezone-aware")


@dataclass(frozen=True, slots=True)
class ReviewMetrics:
    total_reviews: int
    approved_count: int
    rejected_count: int
    modified_count: int

    def __post_init__(self) -> None:
        counts = (
            self.total_reviews,
            self.approved_count,
            self.rejected_count,
            self.modified_count,
        )
        if any(count < 0 for count in counts):
            raise DomainValidationError("Review counts must not be negative")
        if self.total_reviews != sum(counts[1:]):
            raise DomainValidationError("Review counts must sum to total reviews")

    @property
    def approval_rate(self) -> float:
        return self.approved_count / self.total_reviews if self.total_reviews else 0.0

    @property
    def rejection_rate(self) -> float:
        return self.rejected_count / self.total_reviews if self.total_reviews else 0.0

    @property
    def modification_rate(self) -> float:
        return self.modified_count / self.total_reviews if self.total_reviews else 0.0
