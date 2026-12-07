import json
from collections.abc import Mapping
from typing import Any
from uuid import UUID

import asyncpg

from backend.app.application.exceptions import ConflictError, ResourceNotFoundError
from backend.app.domain.entities.real_incident_corpus import (
    RealIncidentCorpusEntry,
    RealIncidentCorpusPage,
)

_ENTRY_SELECT = """
    SELECT
        corpus.corpus_id,
        corpus.external_id,
        corpus.source_name,
        corpus.title,
        corpus.description,
        corpus.occurred_at,
        corpus.service_name,
        corpus.expected_root_cause,
        corpus.expected_severity,
        corpus.expected_impact,
        corpus.expected_consequences,
        corpus.source_url,
        corpus.report_id,
        corpus.created_at,
        corpus.updated_at,
        latest_review.review_status,
        CASE
            WHEN latest_review.review_status = 'rejected' THEN NULL
            WHEN latest_review.review_status = 'modified' THEN jsonb_build_object(
                'root_cause', latest_review.modified_rca->>'root_cause',
                'severity', latest_review.modified_rca->>'severity',
                'impact', latest_review.modified_rca->>'impact',
                'consequences', COALESCE((
                    SELECT jsonb_agg(
                        reviewed_claim.claim->>'claim'
                        ORDER BY reviewed_claim.claim->>'claim'
                    )
                    FROM jsonb_array_elements(
                        COALESCE(latest_review.modified_rca->'evidence', '[]'::jsonb)
                    ) AS reviewed_claim(claim)
                    WHERE reviewed_claim.claim->>'category' = 'consequence'
                ), '[]'::jsonb)
            )
                WHEN latest_review.review_status = 'approved'
                    THEN generated.generated_rca
                ELSE NULL
        END AS reviewed_rca,
        generated.generated_rca
    FROM real_incident_corpus AS corpus
    LEFT JOIN rca_reports AS report ON report.report_id = corpus.report_id
    LEFT JOIN LATERAL (
        SELECT review_status, modified_rca
        FROM incident_review_feedback
        WHERE report_id = corpus.report_id
        ORDER BY reviewed_at DESC, id DESC
        LIMIT 1
    ) AS latest_review ON TRUE
    LEFT JOIN LATERAL (
        SELECT jsonb_build_object(
            'root_cause', report.root_cause,
            'severity', report.severity,
            'impact', report.impact,
            'consequences', COALESCE((
                SELECT jsonb_agg(
                    generated_claim.claim->>'claim'
                    ORDER BY generated_claim.claim->>'claim'
                )
                FROM jsonb_array_elements(
                    COALESCE(report.evidence_claims, '[]'::jsonb)
                ) AS generated_claim(claim)
                WHERE generated_claim.claim->>'category' = 'consequence'
            ), '[]'::jsonb)
        ) AS generated_rca
    ) AS generated ON report.report_id IS NOT NULL
"""

_INSERT_SQL = """
    INSERT INTO real_incident_corpus (
        corpus_id, external_id, source_name, title, description, occurred_at,
        service_name, expected_root_cause, expected_severity, expected_impact,
        expected_consequences, source_url, report_id, created_at, updated_at
    )
    VALUES (
        $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11::jsonb, $12, $13, $14, $15
    )
"""


class PostgresRealIncidentCorpusRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def create(
        self,
        entry: RealIncidentCorpusEntry,
    ) -> RealIncidentCorpusEntry:
        created = await self.create_many((entry,))
        return created[0]

    async def create_many(
        self,
        entries: tuple[RealIncidentCorpusEntry, ...],
    ) -> tuple[RealIncidentCorpusEntry, ...]:
        if not entries:
            return ()
        try:
            async with self._pool.acquire() as connection:
                async with connection.transaction():
                    for entry in entries:
                        await connection.execute(
                            _INSERT_SQL,
                            *self._entry_values(entry),
                        )
                    rows = await connection.fetch(
                        f"{_ENTRY_SELECT} WHERE corpus.corpus_id = ANY($1::uuid[])",
                        [entry.corpus_id for entry in entries],
                    )
        except asyncpg.UniqueViolationError as exc:
            constraint = exc.constraint_name
            if constraint == "real_incident_corpus_report_id_unique":
                raise ConflictError(
                    "The RCA report is already linked to a corpus incident",
                    details={"constraint": constraint},
                ) from exc
            raise ConflictError(
                "A corpus incident with this source and external ID already exists",
                details={"constraint": constraint},
            ) from exc
        except asyncpg.ForeignKeyViolationError as exc:
            raise ResourceNotFoundError("The linked RCA report was not found") from exc

        by_id = {row["corpus_id"]: self._to_entry(row) for row in rows}
        return tuple(by_id[entry.corpus_id] for entry in entries)

    async def get_by_id(self, corpus_id: UUID) -> RealIncidentCorpusEntry | None:
        async with self._pool.acquire() as connection:
            row = await connection.fetchrow(
                f"{_ENTRY_SELECT} WHERE corpus.corpus_id = $1",
                corpus_id,
            )
        return self._to_entry(row) if row is not None else None

    async def update(
        self,
        entry: RealIncidentCorpusEntry,
    ) -> RealIncidentCorpusEntry | None:
        try:
            async with self._pool.acquire() as connection:
                async with connection.transaction():
                    row = await connection.fetchrow(
                        """
                        UPDATE real_incident_corpus
                        SET external_id = $2,
                            source_name = $3,
                            title = $4,
                            description = $5,
                            occurred_at = $6,
                            service_name = $7,
                            expected_root_cause = $8,
                            expected_severity = $9,
                            expected_impact = $10,
                            expected_consequences = $11::jsonb,
                            source_url = $12,
                            report_id = $13,
                            updated_at = $14
                        WHERE corpus_id = $1
                        RETURNING corpus_id
                        """,
                        *self._entry_values(entry)[:13],
                        entry.updated_at,
                    )
                    if row is None:
                        return None
                    result = await connection.fetchrow(
                        f"{_ENTRY_SELECT} WHERE corpus.corpus_id = $1",
                        entry.corpus_id,
                    )
        except asyncpg.UniqueViolationError as exc:
            constraint = exc.constraint_name
            if constraint == "real_incident_corpus_report_id_unique":
                raise ConflictError(
                    "The RCA report is already linked to a corpus incident",
                    details={"constraint": constraint},
                ) from exc
            raise ConflictError(
                "A corpus incident with this source and external ID already exists",
                details={"constraint": constraint},
            ) from exc
        except asyncpg.ForeignKeyViolationError as exc:
            raise ResourceNotFoundError("The linked RCA report was not found") from exc
        if result is None:
            raise RuntimeError("Updated corpus incident could not be reloaded")
        return self._to_entry(result)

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
        if page < 1 or page_size < 1:
            raise ValueError("page and page_size must be positive")
        filters = """
            WHERE ($1::text IS NULL OR (
                corpus.external_id ILIKE '%' || $1 || '%'
                OR corpus.source_name ILIKE '%' || $1 || '%'
                OR corpus.title ILIKE '%' || $1 || '%'
                OR corpus.description ILIKE '%' || $1 || '%'
                OR corpus.expected_root_cause ILIKE '%' || $1 || '%'
                OR corpus.expected_impact ILIKE '%' || $1 || '%'
            ))
              AND ($2::text IS NULL OR corpus.expected_severity = $2)
              AND ($3::text IS NULL OR lower(corpus.source_name) = lower($3))
              AND ($4::boolean IS NULL OR (corpus.report_id IS NOT NULL) = $4)
        """
        offset = (page - 1) * page_size
        async with self._pool.acquire() as connection:
            total = await connection.fetchval(
                f"SELECT COUNT(*) FROM real_incident_corpus AS corpus {filters}",
                search,
                severity,
                source_name,
                linked,
            )
            rows = await connection.fetch(
                f"""
                {_ENTRY_SELECT}
                {filters}
                ORDER BY corpus.occurred_at DESC NULLS LAST, corpus.corpus_id DESC
                LIMIT $5 OFFSET $6
                """,
                search,
                severity,
                source_name,
                linked,
                page_size,
                offset,
            )
        return RealIncidentCorpusPage(
            items=tuple(self._to_entry(row) for row in rows),
            total=int(total or 0),
            page=page,
            page_size=page_size,
        )

    @staticmethod
    def _entry_values(entry: RealIncidentCorpusEntry) -> tuple[Any, ...]:
        return (
            entry.corpus_id,
            entry.external_id,
            entry.source_name,
            entry.title,
            entry.description,
            entry.occurred_at,
            entry.service_name,
            entry.expected_root_cause,
            entry.expected_severity,
            entry.expected_impact,
            json.dumps(list(entry.expected_consequences)),
            entry.source_url,
            entry.report_id,
            entry.created_at,
            entry.updated_at,
        )

    @classmethod
    def _to_entry(cls, row: Mapping[str, Any]) -> RealIncidentCorpusEntry:
        consequences = cls._load_json(row["expected_consequences"])
        generated = cls._load_json(row["generated_rca"])
        reviewed = cls._load_json(row["reviewed_rca"])
        return RealIncidentCorpusEntry(
            corpus_id=row["corpus_id"],
            external_id=row["external_id"],
            source_name=row["source_name"],
            title=row["title"],
            description=row["description"],
            occurred_at=row["occurred_at"],
            service_name=row["service_name"],
            expected_root_cause=row["expected_root_cause"],
            expected_severity=row["expected_severity"],
            expected_impact=row["expected_impact"],
            expected_consequences=tuple(consequences),
            source_url=row["source_url"],
            report_id=row["report_id"],
            review_status=row["review_status"],
            generated_rca=generated,
            reviewed_rca=reviewed,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    @staticmethod
    def _load_json(value: Any) -> Any:
        return json.loads(value) if isinstance(value, str) else value
