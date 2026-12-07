import hashlib
import logging
import re
from dataclasses import replace
from datetime import UTC
from uuid import UUID

from backend.app.application.dto.document import DocumentIngestCommand
from backend.app.application.dto.github_integration import (
    GitHubWorkflowImportCommand,
    GitHubWorkflowImportResult,
)
from backend.app.application.dto.incident import CreateIncidentCommand
from backend.app.application.dto.rca import GenerateRcaCommand
from backend.app.application.exceptions import (
    ConflictError,
    ResourceNotFoundError,
    ServiceUnavailableError,
)
from backend.app.application.ports.services import (
    AgenticInvestigationRunner,
    DocumentIngestionService,
    GitHubActionsLogProvider,
    IncidentService,
)
from backend.app.domain.entities.github_workflow import (
    GitHubFailureInput,
    GitHubIntegrationMetrics,
    GitHubWorkflowFailure,
    GitHubWorkflowRun,
    GitHubWorkflowRunRecord,
)
from backend.app.domain.repositories.github_workflow_repository import (
    GitHubWorkflowRepository,
)
from backend.app.domain.value_objects.statuses import DocumentType, IncidentSeverity

logger = logging.getLogger(__name__)

_SECRET_PATTERNS = (
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(
        r"(?i)\b(password|token|secret|api[_-]?key)\s*[:=]\s*([^\s,;]+)"
    ),
)
_MAX_STORED_LOG_LENGTH = 20_000


class _MemoryReader:
    def __init__(self, content: bytes) -> None:
        self._content = content
        self._position = 0

    async def read(self, size: int = -1) -> bytes:
        if size < 0:
            size = len(self._content) - self._position
        start = self._position
        self._position = min(len(self._content), start + size)
        return self._content[start : self._position]


class DefaultGitHubIntegrationService:
    def __init__(
        self,
        repository: GitHubWorkflowRepository,
        incident_service: IncidentService,
        document_ingestion: DocumentIngestionService | None,
        *,
        auto_investigate: bool = False,
        investigation_runner: AgenticInvestigationRunner | None = None,
        log_provider: GitHubActionsLogProvider | None = None,
        investigation_enabled: bool = True,
    ) -> None:
        self._repository = repository
        self._incident_service = incident_service
        self._document_ingestion = document_ingestion
        self._auto_investigate = auto_investigate
        self._investigation_runner = investigation_runner
        self._log_provider = log_provider
        self._investigation_enabled = investigation_enabled

    async def import_workflow(
        self,
        command: GitHubWorkflowImportCommand,
    ) -> GitHubWorkflowImportResult:
        if command.triggered_at.utcoffset() is None:
            raise ValueError("GitHub workflow timestamps must include a timezone")
        existing_run = await self._repository.get_run(command.repository, command.run_id)
        repository_tag = hashlib.sha256(command.repository.encode("utf-8")).hexdigest()[
            :8
        ].upper()
        incident_number = f"INC-GHA-{repository_tag}-{command.run_id}"
        if existing_run is not None:
            incident = await self._incident_service.get_by_id(existing_run.incident_id)
            created = False
            if (
                command.workflow.startswith("workflow-run-")
                and not existing_run.workflow.startswith("workflow-run-")
            ):
                command = replace(command, workflow=existing_run.workflow)
        else:
            existing_incident = await self._incident_service.get_by_number(incident_number)
            created = existing_incident is None
            if existing_incident is not None:
                incident = existing_incident
            else:
                try:
                    incident = await self._incident_service.create(
                        CreateIncidentCommand(
                            incident_number=incident_number,
                            title=(
                                f"[GitHub Actions] {command.repository} - "
                                f"{command.workflow} failed (run {command.run_id})"
                            )[:300],
                            severity=IncidentSeverity.P3,
                            detected_at=command.triggered_at.astimezone(UTC),
                            service_name=command.repository,
                            environment=command.branch[:100] or None,
                        )
                    )
                except ConflictError:
                    conflict_incident = await self._incident_service.get_by_number(
                        incident_number
                    )
                    if conflict_incident is None:
                        raise
                    incident = conflict_incident

        run = await self._repository.save_run(
            GitHubWorkflowRun(
                repository=command.repository,
                run_id=command.run_id,
                workflow=command.workflow,
                branch=command.branch,
                commit_sha=command.commit_sha,
                status=command.status,
                conclusion=command.conclusion,
                triggered_at=command.triggered_at.astimezone(UTC),
                incident_id=incident.incident_id,
                investigation_status=(
                    existing_run.investigation_status
                    if existing_run is not None
                    else "not_requested"
                ),
                investigation_report_id=(
                    existing_run.investigation_report_id
                    if existing_run is not None
                    else None
                ),
            )
        )

        failures = command.failures
        if command.event_type != "manual" and self._log_provider is not None:
            fetched_failures = await self._log_provider.fetch_failure_logs(
                command.repository,
                command.run_id,
            )
            if fetched_failures:
                failures = fetched_failures
        failures = failures or (
            GitHubFailureInput(
                job_id=None,
                job_name=command.workflow,
                failed_step="Workflow run",
                failure_message=(
                    f"GitHub Actions workflow concluded with {command.conclusion}."
                ),
                log_snippet="",
            ),
        )
        for index, failure_input in enumerate(failures):
            failure = self._build_failure(
                command,
                failure_input,
                incident.incident_id,
                index,
            )
            await self._repository.save_failure(failure)
            await self._ingest_failure_evidence(command, failure)

        should_investigate = (
            self._auto_investigate
            if command.auto_investigate is None
            else command.auto_investigate
        )
        if should_investigate and run.investigation_status != "succeeded":
            if self._investigation_enabled:
                run = await self._run_investigation(run)
            else:
                logger.info(
                    "github_workflow_investigation_skipped",
                    extra={
                        "event_fields": {
                            "repository": run.repository,
                            "run_id": run.run_id,
                            "reason": "demo_mode",
                        }
                    },
                )

        return self._result(run, incident.incident_number, created)

    async def investigate_run(
        self,
        repository: str,
        run_id: int,
    ) -> GitHubWorkflowImportResult:
        run = await self._repository.get_run(repository, run_id)
        if run is None:
            raise ResourceNotFoundError("GitHub workflow run was not found")
        if not self._investigation_enabled:
            raise ServiceUnavailableError(
                "GitHub workflow investigation is disabled in demo mode"
            )
        incident = await self._incident_service.get_by_id(run.incident_id)
        if run.investigation_status == "succeeded":
            return self._result(run, incident.incident_number, False)
        run = await self._run_investigation(run)
        return self._result(run, incident.incident_number, False)

    async def list_runs(self, *, limit: int) -> tuple[GitHubWorkflowRunRecord, ...]:
        if not 1 <= limit <= 200:
            raise ValueError("limit must be between 1 and 200")
        return tuple(await self._repository.list_runs(limit=limit))

    async def get_metrics(self) -> GitHubIntegrationMetrics:
        return await self._repository.get_metrics()

    async def _run_investigation(self, run: GitHubWorkflowRun) -> GitHubWorkflowRun:
        if not self._investigation_enabled:
            raise ServiceUnavailableError(
                "GitHub workflow investigation is disabled in demo mode"
            )
        if self._investigation_runner is None:
            raise ServiceUnavailableError(
                "Agentic investigation service is not configured"
            )
        await self._repository.update_investigation(
            run.repository,
            run.run_id,
            status="running",
            report_id=None,
        )
        question = (
            f"Investigate the failed GitHub Actions workflow {run.workflow} "
            f"for {run.repository}, branch {run.branch}, commit {run.commit_sha}, "
            f"run {run.run_id}. Identify whether this is a test, build, Docker, "
            "or deployment failure using the indexed workflow evidence."
        )
        try:
            result = await self._investigation_runner.investigate(
                GenerateRcaCommand(incident_id=run.incident_id, question=question)
            )
        except Exception:
            await self._repository.update_investigation(
                run.repository,
                run.run_id,
                status="failed",
                report_id=None,
            )
            logger.exception(
                "github_workflow_investigation_failed",
                extra={
                    "event_fields": {
                        "repository": run.repository,
                        "run_id": run.run_id,
                    }
                },
            )
            raise
        await self._repository.update_investigation(
            run.repository,
            run.run_id,
            status="succeeded",
            report_id=result.report.report_id,
        )
        return GitHubWorkflowRun(
            repository=run.repository,
            run_id=run.run_id,
            workflow=run.workflow,
            branch=run.branch,
            commit_sha=run.commit_sha,
            status=run.status,
            conclusion=run.conclusion,
            triggered_at=run.triggered_at,
            incident_id=run.incident_id,
            investigation_status="succeeded",
            investigation_report_id=result.report.report_id,
        )

    async def _ingest_failure_evidence(
        self,
        command: GitHubWorkflowImportCommand,
        failure: GitHubWorkflowFailure,
    ) -> None:
        if self._document_ingestion is None:
            logger.info(
                "github_failure_evidence_indexing_skipped",
                extra={
                    "event_fields": {
                        "repository": command.repository,
                        "run_id": command.run_id,
                        "failure_key": failure.failure_key,
                        "reason": "document_ingestion_unavailable",
                    }
                },
            )
            return
        content = "\n".join(
            (
                f"GitHub Actions {command.event_type} failure",
                f"Repository: {command.repository}",
                f"Workflow: {command.workflow}",
                f"Run ID: {command.run_id}",
                f"Branch: {command.branch}",
                f"Commit: {command.commit_sha}",
                f"Status: {command.status}",
                f"Conclusion: {command.conclusion}",
                f"Job: {failure.job_name}",
                f"Failed step: {failure.failed_step}",
                f"Failure message: {failure.failure_message}",
                "Relevant log snippet:",
                failure.log_snippet or "No raw job log was supplied with this event.",
            )
        )
        await self._document_ingestion.ingest(
            _MemoryReader(content.encode("utf-8")),
            filename=f"github-actions-{command.run_id}-{failure.failure_key}.log",
            content_type="text/plain",
            command=DocumentIngestCommand(
                document_type=DocumentType.LOG,
                title=f"GitHub Actions {command.workflow} run {command.run_id}",
                incident_id=failure.incident_id,
                metadata={
                    "source_type": "github_actions",
                    "repository": command.repository,
                    "workflow": command.workflow,
                    "branch": command.branch,
                    "commit_sha": command.commit_sha,
                    "run_id": command.run_id,
                    "job_name": failure.job_name,
                    "failed_step": failure.failed_step,
                },
            ),
        )

    @staticmethod
    def _build_failure(
        command: GitHubWorkflowImportCommand,
        source: GitHubFailureInput,
        incident_id: UUID,
        index: int,
    ) -> GitHubWorkflowFailure:
        failure_key = (
            f"job-{source.job_id}"
            if source.job_id is not None
            else f"{command.event_type}-{index}"
        )
        return GitHubWorkflowFailure(
            repository=command.repository,
            run_id=command.run_id,
            failure_key=failure_key,
            job_id=source.job_id,
            job_name=_redact_secrets(source.job_name)[:300],
            failed_step=_redact_secrets(source.failed_step)[:300],
            failure_message=_redact_secrets(source.failure_message)[:4000],
            log_snippet=_redact_secrets(source.log_snippet)[:_MAX_STORED_LOG_LENGTH],
            incident_id=incident_id,
        )

    @staticmethod
    def _result(
        run: GitHubWorkflowRun,
        incident_number: str,
        created: bool,
    ) -> GitHubWorkflowImportResult:
        return GitHubWorkflowImportResult(
            repository=run.repository,
            run_id=run.run_id,
            incident_id=str(run.incident_id),
            incident_number=incident_number,
            created=created,
            investigation_status=run.investigation_status,
            investigation_report_id=(
                str(run.investigation_report_id)
                if run.investigation_report_id is not None
                else None
            ),
        )


def _redact_secrets(value: str) -> str:
    redacted = _SECRET_PATTERNS[0].sub("[REDACTED_GITHUB_TOKEN]", value)
    redacted = _SECRET_PATTERNS[1].sub("[REDACTED_GITHUB_TOKEN]", redacted)
    return _SECRET_PATTERNS[2].sub(r"\1=[REDACTED]", redacted)
