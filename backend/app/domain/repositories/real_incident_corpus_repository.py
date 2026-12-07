from typing import Protocol
from uuid import UUID

from backend.app.domain.entities.real_incident_corpus import (
    RealIncidentCorpusEntry,
    RealIncidentCorpusPage,
)


class RealIncidentCorpusRepository(Protocol):
    async def create(
        self,
        entry: RealIncidentCorpusEntry,
    ) -> RealIncidentCorpusEntry: ...

    async def create_many(
        self,
        entries: tuple[RealIncidentCorpusEntry, ...],
    ) -> tuple[RealIncidentCorpusEntry, ...]: ...

    async def get_by_id(
        self,
        corpus_id: UUID,
    ) -> RealIncidentCorpusEntry | None: ...

    async def update(
        self,
        entry: RealIncidentCorpusEntry,
    ) -> RealIncidentCorpusEntry | None: ...

    async def list_entries(
        self,
        *,
        search: str | None,
        severity: str | None,
        source_name: str | None,
        linked: bool | None,
        page: int,
        page_size: int,
    ) -> RealIncidentCorpusPage: ...
