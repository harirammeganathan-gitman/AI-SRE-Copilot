from dataclasses import dataclass
from datetime import datetime
from typing import Any

from backend.app.domain.entities.incident_review_feedback import ReviewMetrics
from backend.app.domain.entities.review_intelligence import (
    EvaluationDatasetPage,
    ReviewChangeCounts,
    ReviewDatasetPage,
)


@dataclass(frozen=True, slots=True)
class ReviewChangeValue:
    label: str
    count: int


@dataclass(frozen=True, slots=True)
class ReviewTrendPoint:
    week: str
    count: int


@dataclass(frozen=True, slots=True)
class ReviewIntelligence:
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
    most_modified_root_causes: tuple[ReviewChangeValue, ...]
    most_rejected_rca_categories: tuple[ReviewChangeValue, ...]
    most_modified_severity_levels: tuple[ReviewChangeValue, ...]
    approval_trends: tuple[ReviewTrendPoint, ...]
    modification_trends: tuple[ReviewTrendPoint, ...]


@dataclass(frozen=True, slots=True)
class ReviewDatasetRecordDto:
    generated_rca: dict[str, Any]
    reviewed_rca: dict[str, Any]
    approval_status: str
    reviewed_at: datetime


@dataclass(frozen=True, slots=True)
class ReviewDatasetPageDto:
    items: tuple[ReviewDatasetRecordDto, ...]
    next_cursor: str | None


@dataclass(frozen=True, slots=True)
class EvaluationDatasetPageDto:
    items: tuple[ReviewDatasetRecordDto, ...]
    total_samples: int
    page: int
    page_size: int


@dataclass(frozen=True, slots=True)
class EvaluationDatasetStatsDto:
    total_samples: int
    approved_samples: int
    modified_samples: int
    rejected_samples: int
    approval_rate: float
    modification_rate: float
    rejection_rate: float
    top_corrections: tuple[ReviewChangeValue, ...]
    most_modified_rca_categories: tuple[ReviewChangeValue, ...]


def to_dataset_page(page: ReviewDatasetPage) -> ReviewDatasetPageDto:
    return ReviewDatasetPageDto(
        items=tuple(
            ReviewDatasetRecordDto(
                generated_rca=item.generated_rca,
                reviewed_rca=item.reviewed_rca,
                approval_status=item.approval_status,
                reviewed_at=item.reviewed_at,
            )
            for item in page.items
        ),
        next_cursor=page.next_cursor,
    )


def to_evaluation_dataset_page(
    page: EvaluationDatasetPage,
) -> EvaluationDatasetPageDto:
    return EvaluationDatasetPageDto(
        items=tuple(
            ReviewDatasetRecordDto(
                generated_rca=item.generated_rca,
                reviewed_rca=item.reviewed_rca,
                approval_status=item.approval_status,
                reviewed_at=item.reviewed_at,
            )
            for item in page.items
        ),
        total_samples=page.total_samples,
        page=page.page,
        page_size=page.page_size,
    )


def build_evaluation_dataset_stats(
    metrics: ReviewMetrics,
    changes: ReviewChangeCounts,
) -> EvaluationDatasetStatsDto:
    modified_categories = (
        ("Root cause", changes.root_cause_changes),
        ("Impact", changes.impact_changes),
        ("Consequences", changes.consequence_changes),
        ("Severity", changes.severity_changes),
        ("Recommendations", changes.recommendation_changes),
    )
    return EvaluationDatasetStatsDto(
        total_samples=metrics.total_reviews,
        approved_samples=metrics.approved_count,
        modified_samples=metrics.modified_count,
        rejected_samples=metrics.rejected_count,
        approval_rate=metrics.approval_rate,
        modification_rate=metrics.modification_rate,
        rejection_rate=metrics.rejection_rate,
        top_corrections=tuple(
            ReviewChangeValue(label=label, count=count)
            for label, count in changes.most_modified_root_causes
        ),
        most_modified_rca_categories=tuple(
            ReviewChangeValue(label=label, count=count)
            for label, count in sorted(
                (item for item in modified_categories if item[1] > 0),
                key=lambda item: (-item[1], item[0]),
            )
        ),
    )
