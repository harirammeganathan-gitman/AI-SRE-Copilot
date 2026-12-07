import pytest
from fastapi import FastAPI, Query
from httpx import AsyncClient

from backend.app.application.container import ServiceContainer
from backend.app.application.exceptions import ServiceUnavailableError
from backend.app.core.config import Settings

pytestmark = pytest.mark.anyio


class _HealthCheck:
    def __init__(self, healthy: bool) -> None:
        self.healthy = healthy

    async def is_healthy(self) -> bool:
        return self.healthy


async def test_liveness_returns_request_id(client: AsyncClient) -> None:
    response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "deployment_mode": "full",
        "checks": {},
    }
    assert response.headers["x-request-id"]


async def test_readiness_is_not_successful_until_services_are_wired(
    client: AsyncClient,
) -> None:
    response = await client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "deployment_mode": "full",
        "checks": {
            "document_ingestion": False,
            "rag": False,
            "rca": False,
            "postgres": False,
            "ollama": False,
            "ollama_chat": False,
            "chromadb": False,
        },
    }


async def test_demo_readiness_requires_postgres_but_not_ai_services(
    app: FastAPI,
    client: AsyncClient,
) -> None:
    app.state.container = ServiceContainer(
        deployment_mode="demo",
        database_health=_HealthCheck(healthy=True),
        ollama_health=_HealthCheck(healthy=False),
        ollama_chat_health=_HealthCheck(healthy=False),
        chroma_health=_HealthCheck(healthy=False),
    )
    app.state.settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="test",
        deployment_mode="demo",
        allowed_hosts=["testserver"],
    )

    liveness = await client.get("/health/live")
    readiness = await client.get("/health/ready")

    assert liveness.json()["deployment_mode"] == "demo"
    assert readiness.status_code == 200
    assert readiness.json() == {
        "status": "ready",
        "deployment_mode": "demo",
        "checks": {"postgres": True},
    }


async def test_invalid_request_id_is_replaced_with_uuid(client: AsyncClient) -> None:
    response = await client.get("/health/live", headers={"X-Request-ID": "invalid"})

    assert response.status_code == 200
    assert len(response.headers["x-request-id"]) == 36


async def test_application_errors_use_standard_error_contract(
    app: FastAPI,
    client: AsyncClient,
) -> None:
    @app.get("/test-service-unavailable")
    async def unavailable() -> None:
        raise ServiceUnavailableError("RAG service is not configured")

    response = await client.get("/test-service-unavailable")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert response.json()["error"]["message"] == "RAG service is not configured"
    assert response.json()["request_id"] == response.headers["x-request-id"]


async def test_validation_errors_use_standard_error_contract(
    app: FastAPI,
    client: AsyncClient,
) -> None:
    @app.get("/test-validation")
    async def validation_endpoint(limit: int = Query(gt=0)) -> dict[str, int]:
        return {"limit": limit}

    response = await client.get("/test-validation?limit=0")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert response.json()["request_id"] == response.headers["x-request-id"]
