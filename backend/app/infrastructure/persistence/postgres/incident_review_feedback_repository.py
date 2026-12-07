import base64
import json
from collections.abc import Mapping
from datetime import datetime
from typing import Any, cast
from uuid import UUID

import asyncpg

from backend.app.domain.entities.ground_truth_evaluation import (
    GroundTruthEvaluationPage,
    GroundTruthEvaluationRecord,
)
from backend.app.domain.entities.incident_review_feedback import (
    IncidentReviewFeedback,
    ReviewMetrics,
    ReviewStatus,
)
from backend.app.domain.entities.review_intelligence import (
    EvaluationDatasetPage,
    ReviewChangeCounts,
    ReviewDatasetPage,
    ReviewDatasetRecord,
)

_REVIEW_COLUMNS = """
    id, incident_id, report_id, review_status, approved, rejected, modified,
    review_notes, reviewed_at, modified_rca
"""

_GROUND_TRUTH_RECORDS_CTE = """
    WITH source_records AS (
        SELECT
            feedback.id AS review_id,
            feedback.reviewed_at,
            feedback.review_status,
            feedback.modified_rca,
            jsonb_build_object(
                'root_cause', report.root_cause,
                'impact', report.impact,
                'resolution', report.resolution,
                'severity', report.severity,
                'confidence_score', report.confidence,
                'consequences', COALESCE((
                    SELECT jsonb_agg(
                        generated_claim.claim->>'claim'
                        ORDER BY generated_claim.claim->>'claim'
                    )
                    FROM jsonb_array_elements(
                        COALESCE(report.evidence_claims, '[]'::jsonb)
                    ) AS generated_claim(claim)
                    WHERE generated_claim.claim->>'category' = 'consequence'
                ), '[]'::jsonb),
                'recommendations', report.recommendations,
                'preventive_actions', report.preventive_actions,
                'limitations', report.limitations,
                'evidence', report.evidence_claims
            ) AS generated_rca
        FROM incident_review_feedback AS feedback
        JOIN rca_reports AS report USING (report_id)
    ),
    evaluation_records AS (
        SELECT
            review_id,
            reviewed_at,
            review_status,
            generated_rca,
            CASE review_status
                WHEN 'approved' THEN generated_rca
                WHEN 'modified' THEN modified_rca
                ELSE NULL
            END AS reviewed_rca
        FROM source_records
    )
    SELECT review_id, reviewed_at, review_status,
        generated_rca, reviewed_rca
    FROM evaluation_records
"""


class PostgresIncidentReviewFeedbackRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def create(
        self,
        feedback: IncidentReviewFeedback,
    ) -> IncidentReviewFeedback:
        async with self._pool.acquire() as connection:
            row = await connection.fetchrow(
                f"""
                INSERT INTO incident_review_feedback (
                    id, incident_id, report_id, review_status, approved, rejected,
                    modified, review_notes, reviewed_at, modified_rca
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::jsonb)
                RETURNING {_REVIEW_COLUMNS}
                """,
                feedback.id,
                feedback.incident_id,
                feedback.report_id,
                feedback.review_status,
                feedback.approved,
                feedback.rejected,
                feedback.modified,
                feedback.review_notes,
                feedback.reviewed_at,
                (
                    json.dumps(feedback.modified_rca)
                    if feedback.modified_rca is not None
                    else None
                ),
            )
        if row is None:
            raise RuntimeError("Review feedback insert completed without a record")
        return self._to_feedback(row)

    async def list_by_report(
        self,
        report_id: UUID,
        *,
        limit: int,
    ) -> tuple[IncidentReviewFeedback, ...]:
        if not 1 <= limit <= 100:
            raise ValueError("Review history limit must be between 1 and 100")
        async with self._pool.acquire() as connection:
            rows = await connection.fetch(
                f"""
                SELECT {_REVIEW_COLUMNS}
                FROM incident_review_feedback
                WHERE report_id = $1
                ORDER BY reviewed_at DESC, id DESC
                LIMIT $2
                """,
                report_id,
                limit,
            )
        return tuple(self._to_feedback(row) for row in rows)

    async def get_metrics(self) -> ReviewMetrics:
        async with self._pool.acquire() as connection:
            row = await connection.fetchrow(
                """
                SELECT
                    COUNT(*)::integer AS total_reviews,
                    COUNT(*) FILTER (WHERE approved)::integer AS approved_count,
                    COUNT(*) FILTER (WHERE rejected)::integer AS rejected_count,
                    COUNT(*) FILTER (WHERE modified)::integer AS modified_count
                FROM incident_review_feedback
                """
            )
        if row is None:
            raise RuntimeError("Review metrics query returned no result")
        return ReviewMetrics(
            total_reviews=row["total_reviews"],
            approved_count=row["approved_count"],
            rejected_count=row["rejected_count"],
            modified_count=row["modified_count"],
        )

    async def get_review_intelligence(self) -> ReviewChangeCounts:
        async with self._pool.acquire() as connection:
            change_row = await connection.fetchrow(
                """
                WITH reviewed AS (
                    SELECT
                        feedback.review_status,
                        feedback.reviewed_at,
                        report.root_cause AS generated_root_cause,
                        report.severity AS generated_severity,
                        report.impact AS generated_impact,
                        report.recommendations AS generated_recommendations,
                        report.evidence_claims AS generated_evidence,
                        feedback.modified_rca AS reviewed_rca,
                        (
                            SELECT COALESCE(
                                jsonb_agg(
                                    generated_claim.claim->>'claim'
                                    ORDER BY generated_claim.claim->>'claim'
                                ),
                                '[]'::jsonb
                            )
                            FROM jsonb_array_elements(
                                COALESCE(report.evidence_claims, '[]'::jsonb)
                            ) AS generated_claim(claim)
                            WHERE generated_claim.claim->>'category' = 'consequence'
                        ) AS generated_consequences,
                        (
                            SELECT COALESCE(
                                jsonb_agg(
                                    reviewed_claim.claim->>'claim'
                                    ORDER BY reviewed_claim.claim->>'claim'
                                ),
                                '[]'::jsonb
                            )
                            FROM jsonb_array_elements(
                                COALESCE(feedback.modified_rca->'evidence', '[]'::jsonb)
                            ) AS reviewed_claim(claim)
                            WHERE reviewed_claim.claim->>'category' = 'consequence'
                        ) AS reviewed_consequences
                    FROM incident_review_feedback AS feedback
                    JOIN rca_reports AS report USING (report_id)
                ),
                compared AS (
                    SELECT *,
                        lower(btrim(generated_root_cause))
                            IS DISTINCT FROM lower(btrim(reviewed_rca->>'root_cause'))
                            AS root_cause_changed,
                        lower(btrim(generated_impact))
                            IS DISTINCT FROM lower(btrim(reviewed_rca->>'impact'))
                            AS impact_changed,
                        generated_consequences IS DISTINCT FROM COALESCE(
                            reviewed_rca->'consequences',
                            reviewed_consequences
                        ) AS consequence_changed,
                        generated_severity
                            IS DISTINCT FROM reviewed_rca->>'severity'
                            AS severity_changed,
                        COALESCE(generated_recommendations, '[]'::jsonb)
                            IS DISTINCT FROM
                                COALESCE(reviewed_rca->'recommendations', '[]'::jsonb)
                            AS recommendations_changed
                    FROM reviewed
                    WHERE review_status = 'modified'
                )
                SELECT
                    COUNT(*)::integer AS modified_reviews,
                    COUNT(*) FILTER (WHERE root_cause_changed)::integer
                        AS root_cause_changes,
                    COUNT(*) FILTER (WHERE impact_changed)::integer
                        AS impact_changes,
                    COUNT(*) FILTER (WHERE consequence_changed)::integer
                        AS consequence_changes,
                    COUNT(*) FILTER (WHERE severity_changed)::integer
                        AS severity_changes,
                    COUNT(*) FILTER (WHERE recommendations_changed)::integer
                        AS recommendation_changes,
                    COUNT(*) FILTER (
                        WHERE root_cause_changed OR impact_changed
                            OR consequence_changed OR severity_changed
                            OR recommendations_changed
                    )::integer AS corrected_reviews
                FROM compared
                """
            )
            rejected_rows = await connection.fetch(
                """
                SELECT COALESCE(claim->>'category', 'uncategorized') AS label,
                    COUNT(DISTINCT feedback.id)::integer AS count
                FROM incident_review_feedback AS feedback
                JOIN rca_reports AS report USING (report_id)
                CROSS JOIN LATERAL jsonb_array_elements(
                    COALESCE(report.evidence_claims, '[]'::jsonb)
                ) AS rejected_claim(claim)
                WHERE feedback.review_status = 'rejected'
                  AND claim->>'category' IS NOT NULL
                GROUP BY label
                ORDER BY count DESC, label
                LIMIT 10
                """
            )
            modified_root_rows = await connection.fetch(
                """
                SELECT COALESCE(
                    NULLIF(BTRIM(feedback.modified_rca->>'root_cause'), ''),
                    'Unknown'
                ) AS label, COUNT(*)::integer AS count
                FROM incident_review_feedback AS feedback
                JOIN rca_reports AS report USING (report_id)
                WHERE feedback.review_status = 'modified'
                  AND lower(btrim(report.root_cause))
                      IS DISTINCT FROM
                          lower(btrim(feedback.modified_rca->>'root_cause'))
                GROUP BY label
                ORDER BY count DESC, label
                LIMIT 10
                """
            )
            modified_severity_rows = await connection.fetch(
                """
                SELECT report.severity || ' → ' ||
                    COALESCE(feedback.modified_rca->>'severity', 'unknown')
                    AS label, COUNT(*)::integer AS count
                FROM incident_review_feedback AS feedback
                JOIN rca_reports AS report USING (report_id)
                WHERE feedback.review_status = 'modified'
                  AND report.severity
                      IS DISTINCT FROM feedback.modified_rca->>'severity'
                GROUP BY label
                ORDER BY count DESC, label
                LIMIT 10
                """
            )
            trend_rows = await connection.fetch(
                """
                SELECT date_trunc('week', reviewed_at)::date::text AS week,
                    COUNT(*) FILTER (WHERE review_status = 'approved')::integer
                        AS approvals,
                    COUNT(*) FILTER (WHERE review_status = 'modified')::integer
                        AS modifications,
                    COUNT(*) FILTER (WHERE review_status = 'rejected')::integer
                        AS rejections
                FROM incident_review_feedback
                GROUP BY date_trunc('week', reviewed_at)
                ORDER BY date_trunc('week', reviewed_at)
                """
            )

        if change_row is None:
            raise RuntimeError("Review change analysis returned no aggregate row")
        return ReviewChangeCounts(
            modified_reviews=change_row["modified_reviews"],
            root_cause_changes=change_row["root_cause_changes"],
            impact_changes=change_row["impact_changes"],
            consequence_changes=change_row["consequence_changes"],
            severity_changes=change_row["severity_changes"],
            recommendation_changes=change_row["recommendation_changes"],
            corrected_reviews=change_row["corrected_reviews"],
            approvals_by_week=tuple(
                (row["week"], row["approvals"]) for row in trend_rows
            ),
            modifications_by_week=tuple(
                (row["week"], row["modifications"]) for row in trend_rows
            ),
            most_modified_root_causes=tuple(
                (row["label"], row["count"]) for row in modified_root_rows
            ),
            most_rejected_rca_categories=tuple(
                (row["label"], row["count"]) for row in rejected_rows
            ),
            most_modified_severity_levels=tuple(
                (row["label"], row["count"]) for row in modified_severity_rows
            ),
        )

    async def list_feedback_dataset(
        self,
        *,
        limit: int,
        cursor: str | None,
    ) -> ReviewDatasetPage:
        if not 1 <= limit <= 1000:
            raise ValueError("Dataset page limit must be between 1 and 1000")
        cursor_timestamp: datetime | None = None
        cursor_id: UUID | None = None
        if cursor is not None:
            cursor_timestamp, cursor_id = self._decode_dataset_cursor(cursor)
        async with self._pool.acquire() as connection:
            rows = await connection.fetch(
                """
                SELECT
                    feedback.id,
                    feedback.reviewed_at,
                    feedback.review_status,
                    feedback.modified_rca,
                    jsonb_build_object(
                        'report_id', report.report_id,
                        'root_cause', report.root_cause,
                        'impact', report.impact,
                        'resolution', report.resolution,
                        'severity', report.severity,
                        'confidence_score', report.confidence,
                        'consequences', COALESCE((
                            SELECT jsonb_agg(
                                generated_claim.claim->>'claim'
                                ORDER BY generated_claim.claim->>'claim'
                            )
                            FROM jsonb_array_elements(
                                COALESCE(report.evidence_claims, '[]'::jsonb)
                            ) AS generated_claim(claim)
                            WHERE generated_claim.claim->>'category' = 'consequence'
                        ), '[]'::jsonb),
                        'recommendations', report.recommendations,
                        'preventive_actions', report.preventive_actions,
                        'limitations', report.limitations,
                        'evidence', report.evidence_claims,
                        'degraded', report.degraded,
                        'generated_at', report.generated_at
                    ) AS generated_rca
                FROM incident_review_feedback AS feedback
                JOIN rca_reports AS report USING (report_id)
                WHERE ($1::timestamptz IS NULL
                    OR (feedback.reviewed_at, feedback.id) < ($1, $2))
                ORDER BY feedback.reviewed_at DESC, feedback.id DESC
                LIMIT $3
                """,
                cursor_timestamp,
                cursor_id,
                limit + 1,
            )
        has_more = len(rows) > limit
        selected = rows[:limit]
        records = [self._dataset_record(row) for row in selected]
        next_cursor = None
        if has_more and selected:
            last_row = selected[-1]
            next_cursor = self._encode_dataset_cursor(
                last_row["reviewed_at"],
                last_row["id"],
            )
        return ReviewDatasetPage(items=tuple(records), next_cursor=next_cursor)

    async def list_evaluation_dataset(
        self,
        *,
        search: str | None,
        approval_status: str | None,
        severity: str | None,
        category: str | None,
        sort_by: str,
        sort_order: str,
        page: int,
        page_size: int,
    ) -> EvaluationDatasetPage:
        if page < 1:
            raise ValueError("Dataset page must be at least 1")
        if not 1 <= page_size <= 100:
            raise ValueError("Dataset page size must be between 1 and 100")
        sort_columns = {
            "reviewed_at": "feedback.reviewed_at",
            "severity": "report.severity",
            "root_cause": "report.root_cause",
            "confidence_score": "report.confidence",
            "approval_status": "feedback.review_status",
        }
        if sort_by not in sort_columns:
            raise ValueError("Unsupported dataset sort field")
        if sort_order not in {"asc", "desc"}:
            raise ValueError("Dataset sort order must be asc or desc")
        if approval_status not in {None, "approved", "rejected", "modified"}:
            raise ValueError("Unsupported review status filter")
        if severity not in {None, "P1", "P2", "P3", "P4", "unknown"}:
            raise ValueError("Unsupported severity filter")
        order = sort_order.upper()
        sort_column = sort_columns[sort_by]
        offset = (page - 1) * page_size
        where_clause = """
            WHERE ($1::text IS NULL OR position(
                    lower($1) IN lower(concat_ws(
                        ' ', report.root_cause, report.impact, report.resolution,
                        report.severity, report.recommendations::text,
                        report.preventive_actions::text,
                        report.evidence_claims::text,
                        feedback.modified_rca::text
                    ))
                ) > 0)
              AND ($2::text IS NULL OR feedback.review_status = $2)
              AND ($3::text IS NULL OR report.severity = $3)
              AND ($4::text IS NULL OR EXISTS (
                    SELECT 1
                    FROM jsonb_array_elements(
                        COALESCE(report.evidence_claims, '[]'::jsonb)
                    ) AS dataset_claim(claim)
                    WHERE dataset_claim.claim->>'category' = $4
                ))
        """
        async with self._pool.acquire() as connection:
            count_row = await connection.fetchrow(
                f"""
                SELECT COUNT(*)::integer AS total
                FROM incident_review_feedback AS feedback
                JOIN rca_reports AS report USING (report_id)
                {where_clause}
                """,
                search.strip() if search and search.strip() else None,
                approval_status,
                severity,
                category.strip() if category and category.strip() else None,
            )
            if count_row is None:
                raise RuntimeError("Evaluation dataset count query returned no result")
            rows = await connection.fetch(
                f"""
                SELECT
                    feedback.id,
                    feedback.reviewed_at,
                    feedback.review_status,
                    feedback.modified_rca,
                    jsonb_build_object(
                        'root_cause', report.root_cause,
                        'impact', report.impact,
                        'resolution', report.resolution,
                        'severity', report.severity,
                        'confidence_score', report.confidence,
                        'consequences', COALESCE((
                            SELECT jsonb_agg(
                                generated_claim.claim->>'claim'
                                ORDER BY generated_claim.claim->>'claim'
                            )
                            FROM jsonb_array_elements(
                                COALESCE(report.evidence_claims, '[]'::jsonb)
                            ) AS generated_claim(claim)
                            WHERE generated_claim.claim->>'category' = 'consequence'
                        ), '[]'::jsonb),
                        'recommendations', report.recommendations,
                        'preventive_actions', report.preventive_actions,
                        'limitations', report.limitations,
                        'evidence', report.evidence_claims
                    ) AS generated_rca
                FROM incident_review_feedback AS feedback
                JOIN rca_reports AS report USING (report_id)
                {where_clause}
                ORDER BY {sort_column} {order} NULLS LAST, feedback.id DESC
                LIMIT $5 OFFSET $6
                """,
                search.strip() if search and search.strip() else None,
                approval_status,
                severity,
                category.strip() if category and category.strip() else None,
                page_size,
                offset,
            )
        return EvaluationDatasetPage(
            items=tuple(self._dataset_record(row) for row in rows),
            total_samples=count_row["total"],
            page=page,
            page_size=page_size,
        )

    async def list_ground_truth_evaluation_comparisons(
        self,
        *,
        limit: int,
        cursor: str | None,
    ) -> GroundTruthEvaluationPage:
        if not 1 <= limit <= 1000:
            raise ValueError("Evaluation comparison limit must be between 1 and 1000")
        cursor_timestamp: datetime | None = None
        cursor_id: UUID | None = None
        if cursor is not None:
            cursor_timestamp, cursor_id = self._decode_dataset_cursor(cursor)
        async with self._pool.acquire() as connection:
            rows = await connection.fetch(
                f"""
                {_GROUND_TRUTH_RECORDS_CTE}
                WHERE ($1::timestamptz IS NULL
                    OR (reviewed_at, review_id) < ($1, $2))
                ORDER BY reviewed_at DESC, review_id DESC
                LIMIT $3
                """,
                cursor_timestamp,
                cursor_id,
                limit + 1,
            )
        has_more = len(rows) > limit
        selected = rows[:limit]
        next_cursor = None
        if has_more and selected:
            last_row = selected[-1]
            next_cursor = self._encode_dataset_cursor(
                last_row["reviewed_at"],
                last_row["review_id"],
            )
        return GroundTruthEvaluationPage(
            items=tuple(self._ground_truth_record(row) for row in selected),
            next_cursor=next_cursor,
        )

    @classmethod
    def _dataset_record(cls, row: Mapping[str, Any]) -> ReviewDatasetRecord:
        generated_rca = cls._load_json(row["generated_rca"])
        reviewed_rca = cls._load_json(row["modified_rca"]) or generated_rca
        return ReviewDatasetRecord(
            review_id=row["id"],
            reviewed_at=row["reviewed_at"],
            generated_rca=cls._dataset_rca(generated_rca),
            reviewed_rca=cls._dataset_rca(reviewed_rca),
            approval_status=row["review_status"],
        )

    @classmethod
    def _ground_truth_record(
        cls,
        row: Mapping[str, Any],
    ) -> GroundTruthEvaluationRecord:
        generated_rca = cls._dataset_rca(cls._load_json(row["generated_rca"]))
        reviewed_value = cls._load_json(row["reviewed_rca"])
        reviewed_rca = (
            cls._dataset_rca(reviewed_value)
            if isinstance(reviewed_value, dict)
            else None
        )
        return GroundTruthEvaluationRecord(
            review_id=row["review_id"],
            reviewed_at=row["reviewed_at"],
            approval_status=row["review_status"],
            generated_rca=generated_rca,
            reviewed_rca=reviewed_rca,
        )

    @staticmethod
    def _dataset_rca(value: Any) -> dict[str, Any]:
        fields = (
            "root_cause",
            "impact",
            "resolution",
            "severity",
            "confidence_score",
            "consequences",
            "recommendations",
            "preventive_actions",
            "limitations",
            "evidence",
        )
        snapshot = {field: value.get(field) for field in fields}
        evidence = snapshot["evidence"]
        if isinstance(evidence, list):
            snapshot["evidence"] = [
                {
                    key: claim[key]
                    for key in ("category", "claim")
                    if key in claim
                }
                for claim in evidence
                if isinstance(claim, dict)
            ]
        return snapshot

    @staticmethod
    def _load_json(value: Any) -> Any:
        return json.loads(value) if isinstance(value, str) else value

    @staticmethod
    def _to_feedback(row: Mapping[str, Any]) -> IncidentReviewFeedback:
        modified_rca = row["modified_rca"]
        if isinstance(modified_rca, str):
            modified_rca = json.loads(modified_rca)
        return IncidentReviewFeedback(
            id=row["id"],
            incident_id=row["incident_id"],
            report_id=row["report_id"],
            review_status=cast(ReviewStatus, row["review_status"]),
            approved=row["approved"],
            rejected=row["rejected"],
            modified=row["modified"],
            review_notes=row["review_notes"],
            reviewed_at=row["reviewed_at"],
            modified_rca=modified_rca,
        )

    @staticmethod
    def _encode_dataset_cursor(reviewed_at: datetime, review_id: UUID) -> str:
        value = f"{reviewed_at.isoformat()}|{review_id}".encode()
        return base64.urlsafe_b64encode(value).decode().rstrip("=")

    @staticmethod
    def _decode_dataset_cursor(cursor: str) -> tuple[datetime, UUID]:
        try:
            padded = cursor + "=" * (-len(cursor) % 4)
            timestamp, review_id = base64.urlsafe_b64decode(padded).decode().split("|", 1)
            reviewed_at = datetime.fromisoformat(timestamp)
            if reviewed_at.utcoffset() is None:
                raise ValueError("Dataset cursor timestamp must include a timezone")
            return reviewed_at, UUID(review_id)
        except (ValueError, UnicodeDecodeError) as exc:
            raise ValueError("Invalid review dataset cursor") from exc
