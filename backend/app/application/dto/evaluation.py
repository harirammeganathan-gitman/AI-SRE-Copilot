from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class EvaluationCount:
    label: str
    count: int


@dataclass(frozen=True, slots=True)
class AgentParticipation:
    agent: str
    investigation_count: int
    participation_rate: float
    routing_frequency: int


@dataclass(frozen=True, slots=True)
class RcaStatistics:
    total_reports: int
    validated_reports: int
    degraded_reports: int
    fallback_rate: float


@dataclass(frozen=True, slots=True)
class HumanReviewStatistics:
    total_reviews: int
    approved_count: int
    rejected_count: int
    modified_count: int
    approval_rate: float
    rejection_rate: float
    modification_rate: float


@dataclass(frozen=True, slots=True)
class RcaQualityStatistics:
    confidence_distribution: tuple[EvaluationCount, ...]
    severity_distribution: tuple[EvaluationCount, ...]
    root_cause_categories: tuple[EvaluationCount, ...]


@dataclass(frozen=True, slots=True)
class LangGraphStatistics:
    tracked_investigations: int
    agent_participation: tuple[AgentParticipation, ...]
    agent_routing_frequency: tuple[EvaluationCount, ...]
    most_active_agents: tuple[AgentParticipation, ...]
    multi_agent_investigation_count: int
    tracking_note: str


@dataclass(frozen=True, slots=True)
class BenchmarkStatistics:
    status: Literal["pending"]
    pass_count: int
    partial_pass_count: int
    pending_count: int | None
    coverage_percentage: float | None
    message: str


@dataclass(frozen=True, slots=True)
class AuditStatistics:
    validation_failures: int
    most_common_rejection_rules: tuple[EvaluationCount, ...]
    total_retries: int
    reports_retried: int
    retry_rate: float


@dataclass(frozen=True, slots=True)
class EvaluationDashboard:
    rca_statistics: RcaStatistics
    human_review_metrics: HumanReviewStatistics
    rca_quality_metrics: RcaQualityStatistics
    langgraph_metrics: LangGraphStatistics
    benchmark_metrics: BenchmarkStatistics
    audit_metrics: AuditStatistics
