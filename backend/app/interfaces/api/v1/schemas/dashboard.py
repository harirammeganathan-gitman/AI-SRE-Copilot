from typing import Literal

from backend.app.interfaces.api.schemas.common import ApiSchema


class DashboardSummaryResponse(ApiSchema):
    total_documents: int
    total_chunks: int
    total_rca_reports: int


class EvaluationCountResponse(ApiSchema):
    label: str
    count: int


class AgentParticipationResponse(ApiSchema):
    agent: str
    investigation_count: int
    participation_rate: float
    routing_frequency: int


class RcaStatisticsResponse(ApiSchema):
    total_reports: int
    validated_reports: int
    degraded_reports: int
    fallback_rate: float


class HumanReviewStatisticsResponse(ApiSchema):
    total_reviews: int
    approved_count: int
    rejected_count: int
    modified_count: int
    approval_rate: float
    rejection_rate: float
    modification_rate: float


class RcaQualityStatisticsResponse(ApiSchema):
    confidence_distribution: list[EvaluationCountResponse]
    severity_distribution: list[EvaluationCountResponse]
    root_cause_categories: list[EvaluationCountResponse]


class LangGraphStatisticsResponse(ApiSchema):
    tracked_investigations: int
    agent_participation: list[AgentParticipationResponse]
    agent_routing_frequency: list[EvaluationCountResponse]
    most_active_agents: list[AgentParticipationResponse]
    multi_agent_investigation_count: int
    tracking_note: str


class BenchmarkStatisticsResponse(ApiSchema):
    status: Literal["pending"]
    pass_count: int
    partial_pass_count: int
    pending_count: int | None
    coverage_percentage: float | None
    message: str


class AuditStatisticsResponse(ApiSchema):
    validation_failures: int
    most_common_rejection_rules: list[EvaluationCountResponse]
    total_retries: int
    reports_retried: int
    retry_rate: float


class EvaluationDashboardResponse(ApiSchema):
    rca_statistics: RcaStatisticsResponse
    human_review_metrics: HumanReviewStatisticsResponse
    rca_quality_metrics: RcaQualityStatisticsResponse
    langgraph_metrics: LangGraphStatisticsResponse
    benchmark_metrics: BenchmarkStatisticsResponse
    audit_metrics: AuditStatisticsResponse
