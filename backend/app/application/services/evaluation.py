from backend.app.application.dto.evaluation import (
    AgentParticipation,
    AuditStatistics,
    BenchmarkStatistics,
    EvaluationCount,
    EvaluationDashboard,
    HumanReviewStatistics,
    LangGraphStatistics,
    RcaQualityStatistics,
    RcaStatistics,
)
from backend.app.domain.repositories.evaluation_repository import EvaluationRepository

_CONFIDENCE_BUCKETS = (
    "0.00-0.19",
    "0.20-0.39",
    "0.40-0.59",
    "0.60-0.79",
    "0.80-1.00",
    "Unknown",
)
_SEVERITY_BUCKETS = ("P1", "P2", "P3", "P4", "unknown")
_LANGGRAPH_TRACKING_NOTE = (
    "Investigation traces are recorded from the v1.4.0 migration onward."
)
_BENCHMARK_PENDING_MESSAGE = (
    "No benchmark run results are recorded yet; benchmark counts and coverage "
    "will appear when a benchmark result source is configured."
)


class DefaultEvaluationService:
    def __init__(self, repository: EvaluationRepository) -> None:
        self._repository = repository

    async def get_dashboard(self) -> EvaluationDashboard:
        snapshot = await self._repository.get_snapshot()
        confidence_counts = dict(snapshot.confidence_distribution)
        severity_counts = dict(snapshot.severity_distribution)
        routing_counts = dict(snapshot.agent_routing_frequencies)
        review_denominator = snapshot.total_reviews
        report_denominator = snapshot.total_reports
        investigation_denominator = snapshot.total_investigations

        agent_participation = tuple(
            AgentParticipation(
                agent=agent,
                investigation_count=count,
                participation_rate=(
                    count / investigation_denominator
                    if investigation_denominator
                    else 0.0
                ),
                routing_frequency=routing_counts.get(agent, 0),
            )
            for agent, count in sorted(
                snapshot.agent_frequencies,
                key=lambda item: (-item[1], item[0].casefold()),
            )
        )
        routing_frequencies = tuple(
            EvaluationCount(label=agent, count=count)
            for agent, count in sorted(
                snapshot.agent_routing_frequencies,
                key=lambda item: (-item[1], item[0].casefold()),
            )
        )

        return EvaluationDashboard(
            rca_statistics=RcaStatistics(
                total_reports=snapshot.total_reports,
                validated_reports=snapshot.validated_reports,
                degraded_reports=snapshot.degraded_reports,
                fallback_rate=(
                    snapshot.degraded_reports / report_denominator
                    if report_denominator
                    else 0.0
                ),
            ),
            human_review_metrics=HumanReviewStatistics(
                total_reviews=snapshot.total_reviews,
                approved_count=snapshot.approved_reviews,
                rejected_count=snapshot.rejected_reviews,
                modified_count=snapshot.modified_reviews,
                approval_rate=(
                    snapshot.approved_reviews / review_denominator
                    if review_denominator
                    else 0.0
                ),
                rejection_rate=(
                    snapshot.rejected_reviews / review_denominator
                    if review_denominator
                    else 0.0
                ),
                modification_rate=(
                    snapshot.modified_reviews / review_denominator
                    if review_denominator
                    else 0.0
                ),
            ),
            rca_quality_metrics=RcaQualityStatistics(
                confidence_distribution=tuple(
                    EvaluationCount(label=bucket, count=confidence_counts.get(bucket, 0))
                    for bucket in _CONFIDENCE_BUCKETS
                ),
                severity_distribution=tuple(
                    EvaluationCount(label=bucket, count=severity_counts.get(bucket, 0))
                    for bucket in _SEVERITY_BUCKETS
                ),
                root_cause_categories=tuple(
                    EvaluationCount(label=label, count=count)
                    for label, count in snapshot.root_cause_categories
                ),
            ),
            langgraph_metrics=LangGraphStatistics(
                tracked_investigations=investigation_denominator,
                agent_participation=agent_participation,
                agent_routing_frequency=routing_frequencies,
                most_active_agents=tuple(
                    AgentParticipation(
                        agent=item.label,
                        investigation_count=item.count,
                        participation_rate=(
                            item.count / investigation_denominator
                            if investigation_denominator
                            else 0.0
                        ),
                        routing_frequency=item.count,
                    )
                    for item in routing_frequencies[:5]
                ),
                multi_agent_investigation_count=snapshot.multi_agent_investigations,
                tracking_note=_LANGGRAPH_TRACKING_NOTE,
            ),
            benchmark_metrics=BenchmarkStatistics(
                status="pending",
                pass_count=0,
                partial_pass_count=0,
                pending_count=None,
                coverage_percentage=None,
                message=_BENCHMARK_PENDING_MESSAGE,
            ),
            audit_metrics=AuditStatistics(
                validation_failures=snapshot.validation_failures,
                most_common_rejection_rules=tuple(
                    EvaluationCount(label=rule, count=count)
                    for rule, count in snapshot.common_rejection_rules
                ),
                total_retries=snapshot.total_retries,
                reports_retried=snapshot.reports_retried,
                retry_rate=(
                    snapshot.reports_retried / report_denominator
                    if report_denominator
                    else 0.0
                ),
            ),
        )

