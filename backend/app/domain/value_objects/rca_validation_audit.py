from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

from backend.app.domain.value_objects.rca_evidence import RcaEvidenceCategory

RcaValidationFailureCategory = Literal[
    "evidence_validation",
    "citation_validation",
    "recommendation_validation",
    "preventive_action_validation",
    "severity_validation",
    "consistency_validation",
    "schema_validation",
    "generation_failure",
]
RcaValidationSupportType = Literal[
    "exact_quote",
    "lexical_overlap",
    "canonical_root_cause",
    "canonical_impact",
    "canonical_consequence",
]


@dataclass(frozen=True, slots=True)
class RcaValidationFailure:
    category: RcaValidationFailureCategory
    rule: str
    reason: str


@dataclass(frozen=True, slots=True)
class RcaValidationSupport:
    category: RcaEvidenceCategory
    support_type: RcaValidationSupportType
    source_id: str
    source_quote: str
    validated_claim: str


@dataclass(frozen=True, slots=True)
class RcaValidationAttempt:
    attempt: int
    generated_rca: str | None
    failed_rules: tuple[RcaValidationFailure, ...]
    rejection_reason: str
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    support_details: tuple[RcaValidationSupport, ...] = ()
