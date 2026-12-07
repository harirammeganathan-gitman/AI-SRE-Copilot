from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class RealIncidentCorpusEntry:
    corpus_id: UUID
    external_id: str
    source_name: str
    title: str
    description: str
    occurred_at: datetime | None
    service_name: str | None
    expected_root_cause: str
    expected_severity: str
    expected_impact: str
    expected_consequences: tuple[str, ...]
    source_url: str | None
    report_id: UUID | None
    review_status: str | None
    generated_rca: dict[str, Any] | None
    reviewed_rca: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class RealIncidentCorpusPage:
    items: tuple[RealIncidentCorpusEntry, ...]
    total: int
    page: int
    page_size: int


@dataclass(frozen=True, slots=True)
class RealIncidentCorpusMetrics:
    total_incidents: int
    linked_incidents: int
    evaluated_incidents: int
    corpus_accuracy: float | None
    root_cause_accuracy: float | None
    severity_accuracy: float | None
    impact_accuracy: float | None
    consequence_accuracy: float | None
    generated_reviewed_agreement_rate: float | None
    reviewed_ground_truth_agreement_rate: float | None
