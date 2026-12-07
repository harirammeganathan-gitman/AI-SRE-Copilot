from datetime import UTC, datetime
from uuid import UUID, uuid4

from backend.app.application.dto.corpus import CorpusEntryCommand
from backend.app.application.exceptions import ResourceNotFoundError
from backend.app.domain.entities.real_incident_corpus import (
    RealIncidentCorpusEntry,
    RealIncidentCorpusMetrics,
    RealIncidentCorpusPage,
)
from backend.app.domain.repositories.real_incident_corpus_repository import (
    RealIncidentCorpusRepository,
)

_FIELDS = ("root_cause", "severity", "impact", "consequences")


class DefaultRealIncidentCorpusService:
    def __init__(self, repository: RealIncidentCorpusRepository) -> None:
        self._repository = repository

    async def create(
        self,
        command: CorpusEntryCommand,
    ) -> RealIncidentCorpusEntry:
        return await self._repository.create(self._new_entry(command))

    async def create_many(
        self,
        commands: tuple[CorpusEntryCommand, ...],
    ) -> tuple[RealIncidentCorpusEntry, ...]:
        entries = tuple(self._new_entry(command) for command in commands)
        return await self._repository.create_many(entries)

    async def get(self, corpus_id: UUID) -> RealIncidentCorpusEntry:
        entry = await self._repository.get_by_id(corpus_id)
        if entry is None:
            raise ResourceNotFoundError("Corpus incident was not found")
        return entry

    async def update(
        self,
        corpus_id: UUID,
        command: CorpusEntryCommand,
    ) -> RealIncidentCorpusEntry:
        current = await self._repository.get_by_id(corpus_id)
        if current is None:
            raise ResourceNotFoundError("Corpus incident was not found")
        updated = self._new_entry(
            command,
            corpus_id=corpus_id,
            created_at=current.created_at,
        )
        result = await self._repository.update(updated)
        if result is None:
            raise ResourceNotFoundError("Corpus incident was not found")
        return result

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
        return await self._repository.list_entries(
            search=search,
            severity=severity,
            source_name=source_name,
            linked=linked,
            page=page,
            page_size=page_size,
        )

    async def get_metrics(self) -> RealIncidentCorpusMetrics:
        page_number = 1
        page_size = 500
        total_incidents = 0
        linked_incidents = 0
        evaluated_incidents = 0
        corpus_scores = self._score_totals()
        reviewed_scores = self._score_totals()
        agreement_scores = self._score_totals()

        while True:
            page = await self._repository.list_entries(
                search=None,
                severity=None,
                source_name=None,
                linked=None,
                page=page_number,
                page_size=page_size,
            )
            total_incidents = page.total
            for entry in page.items:
                if entry.report_id is not None:
                    linked_incidents += 1
                generated = entry.generated_rca
                if generated is None:
                    continue
                evaluated_incidents += 1
                expected = self._expected_rca(entry)
                self._add_scores(corpus_scores, generated, expected)
                reviewed = entry.reviewed_rca
                if reviewed is not None:
                    self._add_scores(reviewed_scores, reviewed, expected)
                    self._add_scores(agreement_scores, generated, reviewed)
            if page_number * page_size >= page.total:
                break
            page_number += 1

        return RealIncidentCorpusMetrics(
            total_incidents=total_incidents,
            linked_incidents=linked_incidents,
            evaluated_incidents=evaluated_incidents,
            corpus_accuracy=self._macro_accuracy(corpus_scores),
            root_cause_accuracy=self._field_accuracy(corpus_scores, "root_cause"),
            severity_accuracy=self._field_accuracy(corpus_scores, "severity"),
            impact_accuracy=self._field_accuracy(corpus_scores, "impact"),
            consequence_accuracy=self._field_accuracy(corpus_scores, "consequences"),
            generated_reviewed_agreement_rate=self._macro_accuracy(agreement_scores),
            reviewed_ground_truth_agreement_rate=self._macro_accuracy(reviewed_scores),
        )

    @staticmethod
    def _new_entry(
        command: CorpusEntryCommand,
        *,
        corpus_id: UUID | None = None,
        created_at: datetime | None = None,
    ) -> RealIncidentCorpusEntry:
        now = datetime.now(UTC)
        return RealIncidentCorpusEntry(
            corpus_id=corpus_id or uuid4(),
            external_id=command.external_id.strip(),
            source_name=command.source_name.strip(),
            title=command.title.strip(),
            description=command.description.strip(),
            occurred_at=command.occurred_at,
            service_name=(
                command.service_name.strip() or None
                if command.service_name
                else None
            ),
            expected_root_cause=command.expected_root_cause.strip(),
            expected_severity=command.expected_severity,
            expected_impact=command.expected_impact.strip(),
            expected_consequences=tuple(
                consequence.strip()
                for consequence in command.expected_consequences
                if consequence.strip()
            ),
            source_url=(
                command.source_url.strip() or None
                if command.source_url
                else None
            ),
            report_id=command.report_id,
            review_status=None,
            generated_rca=None,
            reviewed_rca=None,
            created_at=created_at or now,
            updated_at=now,
        )

    @staticmethod
    def _score_totals() -> dict[str, dict[str, int]]:
        return {
            field: {"correct": 0, "evaluated": 0}
            for field in _FIELDS
        }

    @classmethod
    def _add_scores(
        cls,
        scores: dict[str, dict[str, int]],
        actual: dict[str, object],
        expected: dict[str, object],
    ) -> None:
        for field in _FIELDS:
            if field == "consequences":
                matches = cls._same_consequences(
                    actual.get(field),
                    expected.get(field),
                )
            else:
                matches = cls._same_text(
                    actual.get(field),
                    expected.get(field),
                )
            if matches is not None:
                scores[field]["evaluated"] += 1
                scores[field]["correct"] += int(matches)

    @classmethod
    def _macro_accuracy(cls, scores: dict[str, dict[str, int]]) -> float | None:
        values: list[float] = []
        for field in _FIELDS:
            accuracy = cls._field_accuracy(scores, field)
            if accuracy is not None:
                values.append(accuracy)
        return sum(values) / len(values) if values else None

    @staticmethod
    def _field_accuracy(
        scores: dict[str, dict[str, int]],
        field: str,
    ) -> float | None:
        value = scores[field]
        if value["evaluated"] == 0:
            return None
        return value["correct"] / value["evaluated"]

    @staticmethod
    def _same_text(actual: object, expected: object) -> bool | None:
        if not isinstance(actual, str) or not isinstance(expected, str):
            return None
        left = actual.strip().casefold()
        right = expected.strip().casefold()
        if not left or not right:
            return None
        return left == right

    @classmethod
    def _same_consequences(cls, actual: object, expected: object) -> bool | None:
        actual_values = cls._normalize_values(actual)
        expected_values = cls._normalize_values(expected)
        if actual_values is None or expected_values is None:
            return None
        return actual_values == expected_values

    @staticmethod
    def _normalize_values(value: object) -> frozenset[str] | None:
        if not isinstance(value, (list, tuple)):
            return None
        return frozenset(
            item.strip().casefold()
            for item in value
            if isinstance(item, str) and item.strip()
        )

    @staticmethod
    def _expected_rca(entry: RealIncidentCorpusEntry) -> dict[str, object]:
        return {
            "root_cause": entry.expected_root_cause,
            "severity": entry.expected_severity,
            "impact": entry.expected_impact,
            "consequences": entry.expected_consequences,
        }
