from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID, uuid4

import asyncpg

from backend.app.domain.entities.github_workflow import (
    GitHubIntegrationMetrics,
    GitHubWorkflowFailure,
    GitHubWorkflowRun,
    GitHubWorkflowRunRecord,
)


class PostgresGitHubWorkflowRepository:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._pool = pool

    async def save_run(self, run: GitHubWorkflowRun) -> GitHubWorkflowRun:
        async with self._pool.acquire() as connection:
            row = await connection.fetchrow(
                """
                INSERT INTO github_workflow_runs (
                    repository, run_id, workflow, branch, commit_sha, status,
                    conclusion, triggered_at, incident_id, investigation_status,
                    investigation_report_id
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                ON CONFLICT (repository, run_id) DO UPDATE SET
                    workflow = EXCLUDED.workflow,
                    branch = EXCLUDED.branch,
                    commit_sha = EXCLUDED.commit_sha,
                    status = EXCLUDED.status,
                    conclusion = EXCLUDED.conclusion,
                    triggered_at = EXCLUDED.triggered_at,
                    updated_at = now()
                RETURNING repository, run_id, workflow, branch, commit_sha, status,
                    conclusion, triggered_at, incident_id, investigation_status,
                    investigation_report_id
                """,
                run.repository,
                run.run_id,
                run.workflow,
                run.branch,
                run.commit_sha,
                run.status,
                run.conclusion,
                run.triggered_at,
                run.incident_id,
                run.investigation_status,
                run.investigation_report_id,
            )
        if row is None:
            raise RuntimeError("GitHub workflow run was not returned after persistence")
        return self._to_run(row)

    async def get_run(
        self,
        repository: str,
        run_id: int,
    ) -> GitHubWorkflowRun | None:
        async with self._pool.acquire() as connection:
            row = await connection.fetchrow(
                """
                SELECT repository, run_id, workflow, branch, commit_sha, status,
                    conclusion, triggered_at, incident_id, investigation_status,
                    investigation_report_id
                FROM github_workflow_runs
                WHERE repository = $1 AND run_id = $2
                """,
                repository,
                run_id,
            )
        return self._to_run(row) if row is not None else None

    async def save_failure(self, failure: GitHubWorkflowFailure) -> None:
        async with self._pool.acquire() as connection:
            await connection.execute(
                """
                INSERT INTO github_workflow_failures (
                    failure_id, repository, run_id, failure_key, job_id, job_name,
                    failed_step, failure_message, log_snippet, incident_id
                )
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                ON CONFLICT (repository, run_id, failure_key) DO UPDATE SET
                    job_id = EXCLUDED.job_id,
                    job_name = EXCLUDED.job_name,
                    failed_step = EXCLUDED.failed_step,
                    failure_message = EXCLUDED.failure_message,
                    log_snippet = EXCLUDED.log_snippet
                """,
                uuid4(),
                failure.repository,
                failure.run_id,
                failure.failure_key,
                failure.job_id,
                failure.job_name,
                failure.failed_step,
                failure.failure_message,
                failure.log_snippet,
                failure.incident_id,
            )

    async def list_runs(self, *, limit: int) -> Sequence[GitHubWorkflowRunRecord]:
        if not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200")
        async with self._pool.acquire() as connection:
            run_rows = await connection.fetch(
                """
                SELECT
                    run.repository, run.run_id, run.workflow, run.branch,
                    run.commit_sha, run.status, run.conclusion, run.triggered_at,
                    run.incident_id, run.investigation_status,
                    run.investigation_report_id, incident.incident_number,
                    incident.title AS incident_title
                FROM github_workflow_runs AS run
                JOIN incidents AS incident USING (incident_id)
                ORDER BY run.triggered_at DESC, run.run_id DESC
                LIMIT $1
                """,
                limit,
            )
            failures_by_run: dict[tuple[str, int], list[GitHubWorkflowFailure]] = {}
            if run_rows:
                failure_rows = await connection.fetch(
                    """
                    SELECT failure_id, repository, run_id, failure_key, job_id,
                        job_name, failed_step, failure_message, log_snippet,
                        incident_id
                    FROM github_workflow_failures
                    WHERE (repository, run_id) IN (
                        SELECT * FROM unnest($1::text[], $2::bigint[])
                    )
                    ORDER BY created_at, failure_key
                    """,
                    [row["repository"] for row in run_rows],
                    [row["run_id"] for row in run_rows],
                )
                for failure_row in failure_rows:
                    key = (failure_row["repository"], failure_row["run_id"])
                    failures_by_run.setdefault(key, []).append(
                        self._to_failure(failure_row)
                    )

        return tuple(
            GitHubWorkflowRunRecord(
                run=self._to_run(row),
                incident_number=row["incident_number"],
                incident_title=row["incident_title"],
                failures=tuple(
                    failures_by_run.get((row["repository"], row["run_id"]), ())
                ),
            )
            for row in run_rows
        )

    async def update_investigation(
        self,
        repository: str,
        run_id: int,
        *,
        status: str,
        report_id: UUID | None,
    ) -> None:
        async with self._pool.acquire() as connection:
            result = await connection.execute(
                """
                UPDATE github_workflow_runs
                SET investigation_status = $3,
                    investigation_report_id = $4,
                    updated_at = now()
                WHERE repository = $1 AND run_id = $2
                """,
                repository,
                run_id,
                status,
                report_id,
            )
        if result == "UPDATE 0":
            raise RuntimeError("Cannot update investigation for an unknown GitHub run")

    async def get_metrics(self) -> GitHubIntegrationMetrics:
        async with self._pool.acquire() as connection:
            row = await connection.fetchrow(
                """
                WITH runs AS (
                    SELECT repository, run_id, incident_id, investigation_status
                    FROM github_workflow_runs
                ),
                reviews AS (
                    SELECT review.approved, review.rejected, review.modified
                    FROM incident_review_feedback AS review
                    JOIN runs ON runs.incident_id = review.incident_id
                )
                SELECT
                    (SELECT COUNT(*)::integer FROM runs) AS imported_runs,
                    (SELECT COUNT(DISTINCT incident_id)::integer FROM runs)
                        AS linked_incidents,
                    (SELECT COUNT(*)::integer FROM runs
                        WHERE investigation_status IN ('running', 'succeeded', 'failed'))
                        AS investigation_attempts,
                    (SELECT COUNT(*)::integer FROM runs
                        WHERE investigation_status = 'succeeded')
                        AS successful_investigations,
                    (SELECT COUNT(*)::integer FROM reviews) AS review_count,
                    (SELECT COUNT(*)::integer FROM reviews WHERE approved)
                        AS approved_reviews,
                    (SELECT COUNT(*)::integer FROM reviews WHERE rejected)
                        AS rejected_reviews,
                    (SELECT COUNT(*)::integer FROM reviews WHERE modified)
                        AS modified_reviews
                """
            )
        if row is None:
            raise RuntimeError("GitHub integration metrics query returned no result")
        attempts = row["investigation_attempts"]
        success_rate = (
            row["successful_investigations"] / attempts if attempts else None
        )
        return GitHubIntegrationMetrics(
            imported_runs=row["imported_runs"],
            linked_incidents=row["linked_incidents"],
            investigation_attempts=attempts,
            successful_investigations=row["successful_investigations"],
            investigation_success_rate=success_rate,
            review_count=row["review_count"],
            approved_reviews=row["approved_reviews"],
            rejected_reviews=row["rejected_reviews"],
            modified_reviews=row["modified_reviews"],
        )

    @staticmethod
    def _to_run(row: Mapping[str, Any]) -> GitHubWorkflowRun:
        return GitHubWorkflowRun(
            repository=row["repository"],
            run_id=row["run_id"],
            workflow=row["workflow"],
            branch=row["branch"],
            commit_sha=row["commit_sha"],
            status=row["status"],
            conclusion=row["conclusion"],
            triggered_at=row["triggered_at"],
            incident_id=row["incident_id"],
            investigation_status=row["investigation_status"],
            investigation_report_id=row["investigation_report_id"],
        )

    @staticmethod
    def _to_failure(row: Mapping[str, Any]) -> GitHubWorkflowFailure:
        return GitHubWorkflowFailure(
            repository=row["repository"],
            run_id=row["run_id"],
            failure_key=row["failure_key"],
            job_id=row["job_id"],
            job_name=row["job_name"],
            failed_step=row["failed_step"],
            failure_message=row["failure_message"],
            log_snippet=row["log_snippet"],
            incident_id=row["incident_id"],
        )
