import hashlib
import hmac
import json
from collections.abc import Sequence
from dataclasses import replace
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from backend.app.application.container import ServiceContainer
from backend.app.application.services.github_integration import (
    DefaultGitHubIntegrationService,
)
from backend.app.application.services.incidents import DefaultIncidentService
from backend.app.core.config import Settings
from backend.app.domain.entities.github_workflow import (
    GitHubIntegrationMetrics,
    GitHubWorkflowFailure,
    GitHubWorkflowRun,
    GitHubWorkflowRunRecord,
)
from backend.app.domain.value_objects.statuses import IncidentSeverity
from backend.app.main import create_app
from backend.tests.fakes import InMemoryIncidentRepository

pytestmark = pytest.mark.anyio


class _MemoryGitHubRepository:
    def __init__(self) -> None:
        self.runs: dict[tuple[str, int], GitHubWorkflowRun] = {}
        self.failures: dict[tuple[str, int, str], GitHubWorkflowFailure] = {}
        self.investigation_updates: list[tuple[str, int, str, UUID | None]] = []

    async def save_run(self, run: GitHubWorkflowRun) -> GitHubWorkflowRun:
        key = (run.repository, run.run_id)
        existing = self.runs.get(key)
        if existing is not None:
            run = replace(
                run,
                investigation_status=existing.investigation_status,
                investigation_report_id=existing.investigation_report_id,
            )
        self.runs[key] = run
        return run

    async def get_run(self, repository: str, run_id: int) -> GitHubWorkflowRun | None:
        return self.runs.get((repository, run_id))

    async def save_failure(self, failure: GitHubWorkflowFailure) -> None:
        self.failures[(failure.repository, failure.run_id, failure.failure_key)] = failure

    async def list_runs(self, *, limit: int) -> Sequence[GitHubWorkflowRunRecord]:
        records = []
        for run in list(self.runs.values())[:limit]:
            records.append(
                GitHubWorkflowRunRecord(
                    run=run,
                    incident_number=f"INC-GHA-{run.run_id}",
                    incident_title=f"Incident for {run.workflow}",
                    failures=tuple(
                        failure
                        for (repository, run_id, _), failure in self.failures.items()
                        if (repository, run_id) == (run.repository, run.run_id)
                    ),
                )
            )
        return tuple(records)

    async def update_investigation(
        self,
        repository: str,
        run_id: int,
        *,
        status: str,
        report_id: UUID | None,
    ) -> None:
        self.investigation_updates.append((repository, run_id, status, report_id))

    async def get_metrics(self) -> GitHubIntegrationMetrics:
        return GitHubIntegrationMetrics(
            imported_runs=len(self.runs),
            linked_incidents=len(self.runs),
            investigation_attempts=0,
            successful_investigations=0,
            investigation_success_rate=None,
            review_count=0,
            approved_reviews=0,
            rejected_reviews=0,
            modified_reviews=0,
        )


class _MemoryDocumentIngestion:
    def __init__(self) -> None:
        self.documents: list[tuple[str, str, UUID]] = []
        self._contents: set[tuple[str, UUID]] = set()

    async def ingest(
        self,
        content: object,
        *,
        filename: str,
        content_type: str | None,
        command: object,
    ) -> None:
        del content_type
        reader = content
        text = bytearray()
        while True:
            block = await reader.read(4096)
            if not block:
                break
            text.extend(block)
        content_text = text.decode("utf-8")
        key = (content_text, command.incident_id)
        if key not in self._contents:
            self._contents.add(key)
            self.documents.append((filename, content_text, command.incident_id))


def _integration(
    *,
    secret: str | None = None,
    demo_mode: bool = False,
    api_key: str | None = None,
) -> tuple[
    FastAPI,
    _MemoryGitHubRepository,
    _MemoryDocumentIngestion,
    DefaultIncidentService,
]:
    github_repository = _MemoryGitHubRepository()
    document_ingestion = _MemoryDocumentIngestion()
    incidents = DefaultIncidentService(InMemoryIncidentRepository())
    service = DefaultGitHubIntegrationService(
        github_repository,
        incidents,
        None if demo_mode else document_ingestion,
        investigation_enabled=not demo_mode,
    )
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="test",
        deployment_mode="demo" if demo_mode else "full",
        allowed_hosts=["testserver"],
        github_webhook_secret=secret,
        api_key=api_key,
    )
    return (
        create_app(
            settings,
            ServiceContainer(
                deployment_mode="demo" if demo_mode else "full",
                github_integration=service,
            ),
        ),
        github_repository,
        document_ingestion,
        incidents,
    )


def _import_request() -> dict[str, object]:
    return {
        "event_type": "manual",
        "repository": "Acme/Payments",
        "workflow": "CI",
        "branch": "main",
        "commit_sha": "abc123",
        "run_id": 713,
        "status": "completed",
        "conclusion": "failure",
        "triggered_at": "2026-03-01T10:00:00Z",
        "job_id": 10,
        "job_name": "unit-tests",
        "failed_step": "pytest",
        "failure_message": "Tests failed; API token=secret-error",
        "log_snippet": "AssertionError: API token=secret-value",
    }


async def test_manual_import_creates_p3_incident_and_indexes_redacted_evidence(
    client: AsyncClient,
    app: FastAPI,
) -> None:
    api, repository, documents, incidents = _integration()
    app.state.container = api.state.container
    app.state.settings = api.state.settings

    created = await client.post("/api/v1/integrations/github/import", json=_import_request())
    duplicate = await client.post("/api/v1/integrations/github/import", json=_import_request())
    runs = await client.get("/api/v1/integrations/github/runs")
    github_incidents = await client.get("/api/v1/integrations/github/incidents")
    metrics = await client.get("/api/v1/integrations/github/metrics")

    assert created.status_code == 201
    assert created.json()["created"] is True
    assert created.json()["incident_number"].startswith("INC-GHA-")
    assert duplicate.status_code == 200
    assert duplicate.json()["created"] is False
    assert duplicate.json()["investigation_status"] == "not_requested"
    assert len(repository.runs) == 1
    assert runs.status_code == 200
    assert runs.json()["items"][0]["failures"][0]["failed_step"] == "pytest"
    assert github_incidents.json()["items"][0]["incident_id"] == created.json()["incident_id"]
    assert metrics.json()["imported_runs"] == 1
    assert len(documents.documents) == 1
    assert "token=[REDACTED]" in documents.documents[0][1]
    assert documents.documents[0][2] == UUID(created.json()["incident_id"])
    incident = await incidents.get_by_id(UUID(created.json()["incident_id"]))
    assert incident.severity == IncidentSeverity.P3
    assert repository.failures[("acme/payments", 713, "job-10")].failure_message == (
        "Tests failed; API token=[REDACTED]"
    )


async def test_demo_import_persists_failures_without_indexing_or_investigating(
    client: AsyncClient,
    app: FastAPI,
) -> None:
    api, repository, documents, _ = _integration(demo_mode=True)
    app.state.container = api.state.container
    app.state.settings = api.state.settings

    imported = await client.post(
        "/api/v1/integrations/github/import",
        json={**_import_request(), "auto_investigate": True},
    )
    investigation = await client.post(
        "/api/v1/integrations/github/runs/713/investigate",
        params={"repository": "acme/payments"},
    )

    assert imported.status_code == 201
    assert imported.json()["investigation_status"] == "not_requested"
    assert len(repository.failures) == 1
    assert documents.documents == []
    assert investigation.status_code == 503
    assert (
        investigation.json()["error"]["message"]
        == "GitHub workflow investigation is disabled in demo mode"
    )


async def test_workflow_job_webhook_requires_signature_and_creates_incident(
    client: AsyncClient,
    app: FastAPI,
) -> None:
    api, repository, _, _ = _integration(
        secret="webhook-secret",
        api_key="service-api-key",
    )
    app.state.container = api.state.container
    app.state.settings = api.state.settings
    payload = {
        "action": "completed",
        "repository": {"full_name": "Acme/Payments"},
        "workflow_job": {
            "id": 88,
            "run_id": 912,
            "name": "integration-tests",
            "status": "completed",
            "conclusion": "failure",
            "head_branch": "main",
            "head_sha": "f00baa",
            "started_at": "2026-03-01T10:00:00Z",
            "steps": [
                {"name": "Checkout", "conclusion": "success"},
                {"name": "pytest", "conclusion": "failure"},
            ],
        },
    }
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(
        b"webhook-secret",
        body,
        hashlib.sha256,
    ).hexdigest()

    rejected = await client.post(
        "/api/v1/integrations/github/webhook",
        content=body,
        headers={"X-GitHub-Event": "workflow_job", "X-Hub-Signature-256": "sha256=bad"},
    )
    accepted = await client.post(
        "/api/v1/integrations/github/webhook",
        content=body,
        headers={
            "X-GitHub-Event": "workflow_job",
            "X-Hub-Signature-256": signature,
        },
    )

    assert rejected.status_code == 401
    assert accepted.status_code == 200
    assert accepted.json()["incident_number"].startswith("INC-GHA-")
    run = repository.runs[("acme/payments", 912)]
    assert run.conclusion == "failure"
    assert repository.failures[("acme/payments", 912, "job-88")].failed_step == "pytest"


async def test_manual_import_rejects_successful_conclusion(
    client: AsyncClient,
    app: FastAPI,
) -> None:
    api, _, _, _ = _integration()
    app.state.container = api.state.container

    response = await client.post(
        "/api/v1/integrations/github/import",
        json={**_import_request(), "conclusion": "success"},
    )

    assert response.status_code == 422


async def test_workflow_run_webhook_normalizes_failure_and_ignores_success(
    client: AsyncClient,
    app: FastAPI,
) -> None:
    api, repository, _, _ = _integration(secret="webhook-secret")
    app.state.container = api.state.container
    app.state.settings = api.state.settings
    payload = {
        "action": "completed",
        "repository": {"full_name": "Acme/Payments"},
        "workflow_run": {
            "id": 914,
            "name": "Build and test",
            "status": "completed",
            "conclusion": "failure",
            "head_branch": "release",
            "head_sha": "deadc0de",
            "run_started_at": "2026-03-01T10:00:00Z",
        },
    }
    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(
        b"webhook-secret",
        body,
        hashlib.sha256,
    ).hexdigest()

    failed = await client.post(
        "/api/v1/integrations/github/webhook",
        content=body,
        headers={
            "X-GitHub-Event": "workflow_run",
            "X-Hub-Signature-256": signature,
        },
    )
    success_payload = {
        **payload,
        "workflow_run": {**payload["workflow_run"], "id": 915, "conclusion": "success"},
    }
    success_body = json.dumps(success_payload).encode()
    success_signature = "sha256=" + hmac.new(
        b"webhook-secret",
        success_body,
        hashlib.sha256,
    ).hexdigest()
    ignored = await client.post(
        "/api/v1/integrations/github/webhook",
        content=success_body,
        headers={
            "X-GitHub-Event": "workflow_run",
            "X-Hub-Signature-256": success_signature,
        },
    )

    assert failed.status_code == 200
    assert failed.json()["incident_number"].startswith("INC-GHA-")
    assert ignored.status_code == 200
    assert ignored.json()["ignored"] is True
    assert ("acme/payments", 914) in repository.runs
    assert ("acme/payments", 915) not in repository.runs
