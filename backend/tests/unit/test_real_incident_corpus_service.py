from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest

from backend.app.application.exceptions import ResourceNotFoundError
from backend.app.application.services.real_incident_corpus import (
    DefaultRealIncidentCorpusService,
)
from backend.app.domain.entities.real_incident_corpus import (
    RealIncidentCorpusEntry,
    RealIncidentCorpusPage,
)

pytestmark = pytest.mark.anyio


class _FakeCorpusRepository:
    def __init__(self, entries: tuple[RealIncidentCorpusEntry, ...]) -> None:
        self.entries = {entry.corpus_id: entry for entry in entries}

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

    async def get_by_id(
        self,
        corpus_id: UUID,
    ) -> RealIncidentCorpusEntry | None:
        return self.entries.get(corpus_id)

    async def update(
        self,
        entry: RealIncidentCorpusEntry,
    ) -> RealIncidentCorpusEntry:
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
        all_entries = tuple(self.entries.values())
        start = (page - 1) * page_size
        return RealIncidentCorpusPage(
            items=all_entries[start : start + page_size],
            total=len(all_entries),
            page=page,
            page_size=page_size,
        )


def _entry(
    *,
    expected_root_cause: str = "DNS resolution failure",
    generated_rca: dict[str, Any] | None = None,
    reviewed_rca: dict[str, Any] | None = None,
    report_id: UUID | None = None,
) -> RealIncidentCorpusEntry:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    return RealIncidentCorpusEntry(
        corpus_id=uuid4(),
        external_id="INC-1",
        source_name="test",
        title="DNS outage",
        description="",
        occurred_at=now,
        service_name="api",
        expected_root_cause=expected_root_cause,
        expected_severity="P1",
        expected_impact="Requests failed",
        expected_consequences=("customer impact",),
        source_url=None,
        report_id=report_id,
        review_status="modified" if reviewed_rca is not None else None,
        generated_rca=generated_rca,
        reviewed_rca=reviewed_rca,
        created_at=now,
        updated_at=now,
    )


@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_corpus_metrics_compare_generated_reviewed_and_expected_fields() -> None:
    generated = {
        "root_cause": " DNS resolution failure ",
        "severity": "P1",
        "impact": "Requests failed",
        "consequences": ["Customer impact"],
    }
    reviewed = {
        "root_cause": "Resolver configuration error",
        "severity": "P1",
        "impact": "Requests failed",
        "consequences": ["customer impact"],
    }
    entry = _entry(
        generated_rca=generated,
        reviewed_rca=reviewed,
        report_id=uuid4(),
    )
    service = DefaultRealIncidentCorpusService(_FakeCorpusRepository((entry,)))

    metrics = await service.get_metrics()

    assert metrics.total_incidents == 1
    assert metrics.linked_incidents == 1
    assert metrics.evaluated_incidents == 1
    assert metrics.root_cause_accuracy == 1.0
    assert metrics.severity_accuracy == 1.0
    assert metrics.impact_accuracy == 1.0
    assert metrics.consequence_accuracy == 1.0
    assert metrics.corpus_accuracy == 1.0
    assert metrics.generated_reviewed_agreement_rate == 0.75
    assert metrics.reviewed_ground_truth_agreement_rate == 0.75


@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_corpus_metrics_exclude_unavailable_scores() -> None:
    service = DefaultRealIncidentCorpusService(
        _FakeCorpusRepository((_entry(),))
    )

    metrics = await service.get_metrics()

    assert metrics.total_incidents == 1
    assert metrics.evaluated_incidents == 0
    assert metrics.corpus_accuracy is None
    assert metrics.generated_reviewed_agreement_rate is None
    assert metrics.reviewed_ground_truth_agreement_rate is None


@pytest.mark.parametrize("anyio_backend", ["asyncio"])
async def test_missing_corpus_entry_is_reported() -> None:
    service = DefaultRealIncidentCorpusService(_FakeCorpusRepository(()))

    with pytest.raises(ResourceNotFoundError, match="Corpus incident"):
        await service.get(uuid4())
