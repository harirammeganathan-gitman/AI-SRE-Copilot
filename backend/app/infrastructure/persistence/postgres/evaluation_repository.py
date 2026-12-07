import json
from datetime import datetime
from uuid import UUID

import asyncpg

from backend.app.domain.repositories.evaluation_repository import EvaluationSnapshot

_SPECIALIST_AGENTS = (
    "DNS Agent",
    "Storage Agent",
    "Memory Agent",
    "Kubernetes Agent",
    "Security Agent",
    "Network Agent",
    "CI/CD Agent",
    "CI/CD Agent",
)


class PostgresEvaluationRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def record_investigation(
        self,
        *,
        report_id: UUID,
        incident_id: UUID,
        participating_agents: tuple[str, ...],
        agent_trace: tuple[str, ...],
        routing_decision: str,
        created_at: datetime,
    ) -> None:
        async with self._pool.acquire() as connection:
            await connection.execute(
                """
                INSERT INTO agentic_investigation_traces (
                    report_id, incident_id, participating_agents, agent_trace,
                    routing_decision, created_at
                )
                VALUES ($1, $2, $3::jsonb, $4::jsonb, $5, $6)
                ON CONFLICT (report_id) DO UPDATE SET
                    participating_agents = EXCLUDED.participating_agents,
                    agent_trace = EXCLUDED.agent_trace,
                    routing_decision = EXCLUDED.routing_decision,
                    created_at = EXCLUDED.created_at
                """,
                report_id,
                incident_id,
                json.dumps(list(participating_agents)),
                json.dumps(list(agent_trace)),
                routing_decision,
                created_at,
            )

    async def get_snapshot(self) -> EvaluationSnapshot:
        async with self._pool.acquire() as connection:
            report_row = await connection.fetchrow(
                """
                SELECT
                    COUNT(*)::integer AS total_reports,
                    COUNT(*) FILTER (
                        WHERE status = 'completed' AND NOT degraded
                    )::integer AS validated_reports,
                    COUNT(*) FILTER (WHERE degraded)::integer AS degraded_reports
                FROM rca_reports
                """
            )
            confidence_rows = await connection.fetch(
                """
                SELECT
                    CASE
                        WHEN confidence IS NULL THEN 'Unknown'
                        WHEN confidence < 0.20 THEN '0.00-0.19'
                        WHEN confidence < 0.40 THEN '0.20-0.39'
                        WHEN confidence < 0.60 THEN '0.40-0.59'
                        WHEN confidence < 0.80 THEN '0.60-0.79'
                        ELSE '0.80-1.00'
                    END AS label,
                    COUNT(*)::integer AS count
                FROM rca_reports
                GROUP BY label
                """
            )
            severity_rows = await connection.fetch(
                """
                SELECT severity AS label, COUNT(*)::integer AS count
                FROM rca_reports
                GROUP BY severity
                """
            )
            root_cause_rows = await connection.fetch(
                """
                SELECT COALESCE(NULLIF(BTRIM(root_cause), ''), 'Unknown') AS label,
                       COUNT(*)::integer AS count
                FROM rca_reports
                GROUP BY label
                ORDER BY count DESC, label
                LIMIT 10
                """
            )
            review_row = await connection.fetchrow(
                """
                SELECT
                    COUNT(*)::integer AS total_reviews,
                    COUNT(*) FILTER (WHERE approved)::integer AS approved_reviews,
                    COUNT(*) FILTER (WHERE rejected)::integer AS rejected_reviews,
                    COUNT(*) FILTER (WHERE modified)::integer AS modified_reviews
                FROM incident_review_feedback
                """
            )
            investigation_row = await connection.fetchrow(
                """
                SELECT
                    COUNT(*)::integer AS total_investigations,
                    COUNT(*) FILTER (
                        WHERE (
                            SELECT COUNT(*)
                            FROM jsonb_array_elements_text(
                                investigation.participating_agents
                            ) AS selected(agent)
                            WHERE selected.agent = ANY($1::text[])
                        ) > 1
                    )::integer AS multi_agent_investigations
                FROM agentic_investigation_traces AS investigation
                    """,
                list(_SPECIALIST_AGENTS),
            )
            agent_rows = await connection.fetch(
                """
                SELECT agent, COUNT(*)::integer AS count
                FROM agentic_investigation_traces AS investigation
                CROSS JOIN LATERAL jsonb_array_elements_text(
                    investigation.participating_agents
                ) AS selected(agent)
                GROUP BY agent
                ORDER BY count DESC, agent
                """
            )
            agent_routing_rows = await connection.fetch(
                """
                SELECT selected.agent, COUNT(*)::integer AS count
                FROM agentic_investigation_traces AS investigation
                CROSS JOIN LATERAL jsonb_array_elements_text(
                    investigation.participating_agents
                ) AS selected(agent)
                WHERE selected.agent = ANY($1::text[])
                GROUP BY selected.agent
                ORDER BY count DESC, selected.agent
                """,
                list(_SPECIALIST_AGENTS),
            )
            audit_row = await connection.fetchrow(
                """
                SELECT COUNT(*)::integer AS validation_failures
                FROM rca_validation_audit
                """
            )
            retry_row = await connection.fetchrow(
                """
                SELECT
                    COALESCE(SUM(GREATEST(max_attempt - 1, 0)), 0)::integer
                        AS total_retries,
                    COUNT(*) FILTER (WHERE max_attempt > 1)::integer AS reports_retried
                FROM (
                    SELECT report_id, MAX(attempt_number)::integer AS max_attempt
                    FROM rca_validation_audit
                    GROUP BY report_id
                ) AS attempts
                """
            )
            rejection_rows = await connection.fetch(
                """
                SELECT failed_rule AS label, COUNT(*)::integer AS count
                FROM rca_validation_audit
                GROUP BY failed_rule
                ORDER BY count DESC, failed_rule
                LIMIT 5
                """
            )

        if any(
            row is None
            for row in (report_row, review_row, investigation_row, audit_row, retry_row)
        ):
            raise RuntimeError("Evaluation metrics query returned no aggregate row")
        return EvaluationSnapshot(
            total_reports=report_row["total_reports"],
            validated_reports=report_row["validated_reports"],
            degraded_reports=report_row["degraded_reports"],
            confidence_distribution=tuple(
                (row["label"], row["count"]) for row in confidence_rows
            ),
            severity_distribution=tuple(
                (row["label"], row["count"]) for row in severity_rows
            ),
            root_cause_categories=tuple(
                (row["label"], row["count"]) for row in root_cause_rows
            ),
            total_reviews=review_row["total_reviews"],
            approved_reviews=review_row["approved_reviews"],
            rejected_reviews=review_row["rejected_reviews"],
            modified_reviews=review_row["modified_reviews"],
            total_investigations=investigation_row["total_investigations"],
            multi_agent_investigations=investigation_row[
                "multi_agent_investigations"
            ],
            agent_frequencies=tuple(
                (row["agent"], row["count"]) for row in agent_rows
            ),
            agent_routing_frequencies=tuple(
                (row["agent"], row["count"]) for row in agent_routing_rows
            ),
            validation_failures=audit_row["validation_failures"],
            common_rejection_rules=tuple(
                (row["label"], row["count"]) for row in rejection_rows
            ),
            total_retries=retry_row["total_retries"],
            reports_retried=retry_row["reports_retried"],
        )
