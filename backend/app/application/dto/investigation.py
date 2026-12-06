from dataclasses import dataclass

from backend.app.domain.entities.rca_report import RcaReport


@dataclass(frozen=True, slots=True)
class AgenticValidationResult:
    passed: bool
    degraded: bool
    consistency_score: int
    attempts: int
    failed_rules: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AgenticInvestigationResult:
    report: RcaReport
    agent_trace: tuple[str, ...]
    validation_result: AgenticValidationResult
