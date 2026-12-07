import pytest

from backend.app.application.services.evaluation import DefaultEvaluationService
from backend.app.domain.repositories.evaluation_repository import EvaluationSnapshot


class FakeEvaluationRepository:
    def __init__(self) -> None:
        self.snapshot = EvaluationSnapshot(
            total_reports=5,
            validated_reports=3,
            degraded_reports=1,
            confidence_distribution=(("0.80-1.00", 3), ("Unknown", 1)),
            severity_distribution=(("P2", 3), ("P1", 1)),
            root_cause_categories=(("DNS Resolution Failure", 2),),
            total_reviews=4,
            approved_reviews=2,
            rejected_reviews=1,
            modified_reviews=1,
            total_investigations=2,
            multi_agent_investigations=1,
            agent_frequencies=(("DNS Agent", 1), ("Supervisor Agent", 2)),
            agent_routing_frequencies=(("DNS Agent", 1),),
            validation_failures=3,
            common_rejection_rules=(("citations.claim_quotes_source", 2),),
            total_retries=1,
            reports_retried=1,
        )

    async def get_snapshot(self) -> EvaluationSnapshot:
        return self.snapshot

    async def record_investigation(self, **_: object) -> None:
        return None


@pytest.mark.anyio
async def test_evaluation_dashboard_aggregates_rates_distributions_and_routing() -> None:
    dashboard = await DefaultEvaluationService(FakeEvaluationRepository()).get_dashboard()

    assert dashboard.rca_statistics.total_reports == 5
    assert dashboard.rca_statistics.validated_reports == 3
    assert dashboard.rca_statistics.fallback_rate == pytest.approx(0.2)
    assert dashboard.human_review_metrics.approval_rate == pytest.approx(0.5)
    assert dashboard.human_review_metrics.rejection_rate == pytest.approx(0.25)
    assert dashboard.human_review_metrics.modification_rate == pytest.approx(0.25)

    confidence = {
        item.label: item.count
        for item in dashboard.rca_quality_metrics.confidence_distribution
    }
    assert confidence["0.80-1.00"] == 3
    assert confidence["0.00-0.19"] == 0
    assert dashboard.rca_quality_metrics.root_cause_categories[0].label == (
        "DNS Resolution Failure"
    )

    langgraph = dashboard.langgraph_metrics
    assert langgraph.multi_agent_investigation_count == 1
    assert langgraph.agent_participation[0].agent == "Supervisor Agent"
    assert langgraph.agent_participation[0].participation_rate == 1.0
    assert langgraph.agent_routing_frequency[0].count == 1
    assert langgraph.most_active_agents[0].agent == "DNS Agent"
    assert langgraph.tracked_investigations == 2

    assert dashboard.benchmark_metrics.status == "pending"
    assert dashboard.benchmark_metrics.pending_count is None
    assert dashboard.benchmark_metrics.coverage_percentage is None
    assert dashboard.audit_metrics.validation_failures == 3
    assert dashboard.audit_metrics.total_retries == 1
    assert dashboard.audit_metrics.retry_rate == pytest.approx(0.2)


@pytest.mark.anyio
async def test_empty_evaluation_snapshot_has_zero_rates_and_explicit_pending_benchmarks() -> None:
    repository = FakeEvaluationRepository()
    repository.snapshot = EvaluationSnapshot(
        total_reports=0,
        validated_reports=0,
        degraded_reports=0,
        confidence_distribution=(),
        severity_distribution=(),
        root_cause_categories=(),
        total_reviews=0,
        approved_reviews=0,
        rejected_reviews=0,
        modified_reviews=0,
        total_investigations=0,
        multi_agent_investigations=0,
        agent_frequencies=(),
        agent_routing_frequencies=(),
        validation_failures=0,
        common_rejection_rules=(),
        total_retries=0,
        reports_retried=0,
    )

    dashboard = await DefaultEvaluationService(repository).get_dashboard()

    assert dashboard.rca_statistics.fallback_rate == 0
    assert dashboard.human_review_metrics.approval_rate == 0
    assert dashboard.langgraph_metrics.agent_participation == ()
    assert dashboard.audit_metrics.retry_rate == 0
    assert dashboard.benchmark_metrics.status == "pending"
