from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from backend.app.application.container import ServiceContainer
from backend.app.application.services.real_incident_corpus import (
    DefaultRealIncidentCorpusService,
)
from backend.app.domain.entities.real_incident_corpus import (
    RealIncidentCorpusEntry,
    RealIncidentCorpusPage,
)

pytestmark = pytest.mark.anyio


class _FakeCorpusRepository:
    def __init__(self) -> None:
        self.entries: dict[UUID, RealIncidentCorpusEntry] = {}

    async def create(self, entry: RealIncidentCorpusEntry) -> RealIncidentCorpusEntry:
        self.entries[entry.corpus_id] = entry
        return entry

    async def create_many(
        self,
        entries: tuple[RealIncidentCorpusEntry, ...],
    ) -> tuple[RealIncidentCorpusEntry, ...]:
        for entry in entries:
            self.entries[entry.corpus_id] = entry
        return entries

    async def get_by_id(self, corpus_id: UUID) -> RealIncidentCorpusEntry | None:
        return self.entries.get(corpus_id)

    async def update(
        self,
        entry: RealIncidentCorpusEntry,
    ) -> RealIncidentCorpusEntry | None:
        if entry.corpus_id not in self.entries:
            return None
        self.entries[entry.corpus_id] = entry
        return entry

    async def list_entries(
        self,
        *,
        search: str | None,
        severity: str | None,
        source_name: str | None,
        linked: bool | None,
        page: int,
        page_size: int,
    ) -> RealIncidentCorpusPage:
        entries = tuple(self.entries.values())
        if search:
            entries = tuple(
                item for item in entries if search.casefold() in item.title.casefold()
            )
        if severity:
            entries = tuple(
                item for item in entries if item.expected_severity == severity
            )
        if source_name:
            entries = tuple(
                item
                for item in entries
                if item.source_name.casefold() == source_name.casefold()
            )
        if linked is not None:
            entries = tuple(
                item for item in entries if (item.report_id is not None) is linked
            )
        start = (page - 1) * page_size
        return RealIncidentCorpusPage(
            items=entries[start : start + page_size],
            total=len(entries),
            page=page,
            page_size=page_size,
        )


def _entry_request(external_id: str = "INC-100") -> dict[str, object]:
    return {
        "external_id": external_id,
        "source_name": "postmortem",
        "title": "API outage",
        "description": "Resolver issue",
        "occurred_at": "2026-12-01T10:00:00Z",
        "service_name": "api",
        "expected_root_cause": "DNS resolution failure",
        "expected_severity": "P1",
        "expected_impact": "Requests failed",
        "expected_consequences": ["Customer impact"],
        "source_url": "https://example.test/incident/100",
    }


async def test_corpus_crud_filters_and_batch_import(
    client: AsyncClient,
    app: FastAPI,
) -> None:
    service = DefaultRealIncidentCorpusService(_FakeCorpusRepository())
    app.state.container = ServiceContainer(real_incident_corpus=service)

    created = await client.post("/api/v1/corpus", json=_entry_request())
    assert created.status_code == 201
    corpus_id = created.json()["corpus_id"]

    fetched = await client.get(f"/api/v1/corpus/{corpus_id}")
    assert fetched.status_code == 200
    assert fetched.json()["expected_root_cause"] == "DNS resolution failure"

    updated_payload = _entry_request()
    updated_payload["title"] = "Updated API outage"
    updated = await client.put(
        f"/api/v1/corpus/{corpus_id}",
        json=updated_payload,
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Updated API outage"

    imported = await client.post(
        "/api/v1/corpus/import",
        json={"items": [_entry_request("INC-101"), _entry_request("INC-102")]},
    )
    assert imported.status_code == 201
    assert imported.json()["imported_count"] == 2

    filtered = await client.get(
        "/api/v1/corpus",
        params={"search": "updated", "severity": "P1", "page_size": 10},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["corpus_id"] == corpus_id

    metrics = await client.get("/api/v1/corpus/metrics")
    assert metrics.status_code == 200
    assert metrics.json()["total_incidents"] == 3
    assert metrics.json()["evaluated_incidents"] == 0


@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_corpus_rejects_bad_severity_and_naive_timestamp(
    client: AsyncClient,
    app: FastAPI,
) -> None:
    app.state.container = ServiceContainer(
        real_incident_corpus=DefaultRealIncidentCorpusService(_FakeCorpusRepository())
    )

    bad_severity = await client.post(
        "/api/v1/corpus",
        json={**_entry_request(), "expected_severity": "urgent"},
    )
    naive_timestamp = await client.post(
        "/api/v1/corpus",
        json={**_entry_request(), "occurred_at": "2026-12-01T10:00:00"},
    )

    assert bad_severity.status_code == 422
    assert naive_timestamp.status_code == 422
