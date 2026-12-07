from typing import cast

import asyncpg
import pytest
from pydantic import SecretStr

from backend.app.core.config import Settings
from backend.app.infrastructure import runtime

pytestmark = pytest.mark.anyio


class _Pool:
    def __init__(self) -> None:
        self.closed = False

    async def close(self) -> None:
        self.closed = True


async def test_demo_runtime_keeps_database_services_without_ai_clients(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pool = _Pool()
    pool_options: list[dict[str, object]] = []

    async def create_pool(**kwargs: object) -> asyncpg.Pool:
        pool_options.append(kwargs)
        return cast(asyncpg.Pool, pool)

    def unexpected_ai_client(*_: object, **__: object) -> None:
        pytest.fail("AI infrastructure must not be initialized in demo mode")

    monkeypatch.setattr(runtime.asyncpg, "create_pool", create_pool)
    monkeypatch.setattr(runtime.httpx, "AsyncClient", unexpected_ai_client)
    monkeypatch.setattr(runtime.chromadb, "HttpClient", unexpected_ai_client)
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        deployment_mode="demo",
        database_url=SecretStr("postgresql://localhost:5432/ai_sre_copilot"),
        chroma_url="http://chroma.internal",
        ollama_base_url="http://ollama.internal",
    )

    resources = await runtime.build_runtime_resources(settings)
    try:
        assert pool_options and pool_options[0]["max_size"] == 10
        assert resources.container.deployment_mode == "demo"
        assert resources.container.database_health is not None
        assert resources.container.incidents is not None
        assert resources.container.real_incident_corpus is not None
        assert resources.container.github_integration is not None
        assert resources.container.document_ingestion is None
        assert resources.container.rag is None
        assert resources.container.rca is None
    finally:
        await resources.close()

    assert pool.closed
