from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class CorpusEntryCommand:
    external_id: str
    source_name: str
    title: str
    description: str
    occurred_at: datetime | None
    service_name: str | None
    expected_root_cause: str
    expected_severity: str
    expected_impact: str
    expected_consequences: tuple[str, ...]
    source_url: str | None
    report_id: UUID | None
