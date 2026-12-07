import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from backend.app.application.container import ServiceContainer
from backend.app.application.services.evaluation import DefaultEvaluationService
from backend.app.domain.repositories.evaluation_repository import EvaluationSnapshot

pytestmark = pytest.mark.anyio


class FakeEvaluationRepository:
    async def get_snapshot(self) -> EvaluationSnapshot:
        return EvaluationSnapshot(
            total_reports=1,
            validated_reports=1,
            degraded_reports=0,
            confidence_distribution=(),
            severity_distribution=(),
            root_cause_categories=(),
            total_reviews=0,
            approved_reviews=0,
            rejected_reviews=0,
            modified_reviews=0,
            total_investigations=1,
            multi_agent_investigations=1,
            agent_frequencies=(("DNS Agent", 1),),
            agent_routing_frequencies=(("DNS Agent", 1),),
            validation_failures=0,
            common_rejection_rules=(),
            total_retries=0,
            reports_retried=0,
        )

    async def record_investigation(self, **_: object) -> None:
        return None


async def test_evaluation_dashboard_endpoint(client: AsyncClient, app: FastAPI) -> None:
    app.state.container = ServiceContainer(
        evaluation=DefaultEvaluationService(FakeEvaluationRepository())
    )

    response = await client.get("/api/v1/dashboard/evaluation")

    assert response.status_code == 200
    body = response.json()
    assert body["rca_statistics"]["total_reports"] == 1
    assert body["human_review_metrics"]["approval_rate"] == 0
    assert body["langgraph_metrics"]["multi_agent_investigation_count"] == 1
    assert body["benchmark_metrics"]["status"] == "pending"
    assert body["benchmark_metrics"]["coverage_percentage"] is None
    assert body["audit_metrics"]["validation_failures"] == 0
