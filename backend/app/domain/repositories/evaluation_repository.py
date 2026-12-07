from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class EvaluationSnapshot:
    total_reports: int
    validated_reports: int
    degraded_reports: int
    confidence_distribution: tuple[tuple[str, int], ...]
    severity_distribution: tuple[tuple[str, int], ...]
    root_cause_categories: tuple[tuple[str, int], ...]
    total_reviews: int
    approved_reviews: int
    rejected_reviews: int
    modified_reviews: int
    total_investigations: int
    multi_agent_investigations: int
    agent_frequencies: tuple[tuple[str, int], ...]
    agent_routing_frequencies: tuple[tuple[str, int], ...]
    validation_failures: int
    common_rejection_rules: tuple[tuple[str, int], ...]
    total_retries: int
    reports_retried: int


class EvaluationRepository(Protocol):
    async def get_snapshot(self) -> EvaluationSnapshot: ...

    async def record_investigation(
        self,
        *,
        report_id: UUID,
        incident_id: UUID,
        participating_agents: tuple[str, ...],
        agent_trace: tuple[str, ...],
        routing_decision: str,
        created_at: datetime,
    ) -> None: ...
