from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ReviewChangeCounts:
    modified_reviews: int
    root_cause_changes: int
    impact_changes: int
    consequence_changes: int
    severity_changes: int
    recommendation_changes: int
    corrected_reviews: int
    approvals_by_week: tuple[tuple[str, int], ...]
    modifications_by_week: tuple[tuple[str, int], ...]
    most_modified_root_causes: tuple[tuple[str, int], ...]
    most_rejected_rca_categories: tuple[tuple[str, int], ...]
    most_modified_severity_levels: tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class ReviewDatasetRecord:
    review_id: UUID
    reviewed_at: datetime
    generated_rca: dict[str, Any]
    reviewed_rca: dict[str, Any]
    approval_status: str


@dataclass(frozen=True, slots=True)
class ReviewDatasetPage:
    items: tuple[ReviewDatasetRecord, ...]
    next_cursor: str | None


@dataclass(frozen=True, slots=True)
class EvaluationDatasetPage:
    items: tuple[ReviewDatasetRecord, ...]
    total_samples: int
    page: int
    page_size: int
