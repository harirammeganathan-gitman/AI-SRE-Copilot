from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID


@dataclass(frozen=True, slots=True)
class GroundTruthEvaluationRecord:
    review_id: UUID
    reviewed_at: datetime
    approval_status: str
    generated_rca: dict[str, Any]
    reviewed_rca: dict[str, Any] | None


@dataclass(frozen=True, slots=True)
class GroundTruthEvaluationPage:
    items: tuple[GroundTruthEvaluationRecord, ...]
    next_cursor: str | None
