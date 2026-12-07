import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import SecretStr

from backend.app.core.config import Settings

pytestmark = pytest.mark.anyio


def _settings() -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="test",
        allowed_hosts=["testserver"],
        api_key=SecretStr("service-api-key"),
    )


async def test_application_routes_require_a_valid_bearer_api_key(
    app: FastAPI,
    client: AsyncClient,
) -> None:
    app.state.settings = _settings()

    missing_key = await client.get("/api/v1/incidents")
    wrong_key = await client.get(
        "/api/v1/incidents",
        headers={"Authorization": "Bearer incorrect-key"},
    )
    valid_key = await client.get(
        "/api/v1/incidents",
        headers={"Authorization": "Bearer service-api-key"},
    )

    assert missing_key.status_code == 401
    assert missing_key.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"
    assert missing_key.headers["www-authenticate"] == "Bearer"
    assert missing_key.json()["request_id"] == missing_key.headers["x-request-id"]
    assert wrong_key.status_code == 401
    assert valid_key.status_code == 503
    assert valid_key.json()["error"]["code"] == "SERVICE_UNAVAILABLE"


async def test_health_checks_remain_available_without_api_key(
    app: FastAPI,
    client: AsyncClient,
) -> None:
    app.state.settings = _settings()

    liveness = await client.get("/health/live")
    readiness = await client.get("/health/ready")

    assert liveness.status_code == 200
    assert readiness.status_code == 503
    assert readiness.json()["status"] == "not_ready"
