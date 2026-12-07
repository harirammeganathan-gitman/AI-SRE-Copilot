import hashlib
import hmac
import json
from dataclasses import asdict
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status

from backend.app.application.dto.github_integration import (
    GitHubWorkflowImportCommand,
)
from backend.app.application.exceptions import ServiceUnavailableError
from backend.app.application.ports.services import GitHubIntegrationService
from backend.app.domain.entities.github_workflow import (
    GITHUB_FAILURE_CONCLUSIONS,
    GitHubFailureInput,
)
from backend.app.interfaces.api.dependencies import get_github_integration_service
from backend.app.interfaces.api.v1.schemas.github_integration import (
    GitHubIntegrationMetricsResponse,
    GitHubWorkflowImportRequest,
    GitHubWorkflowImportResponse,
    GitHubWorkflowRunListResponse,
    to_metrics_response,
    to_run_response,
)

router = APIRouter(prefix="/integrations/github", tags=["github actions integration"])


@router.post(
    "/import",
    response_model=GitHubWorkflowImportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def import_workflow_failure(
    response: Response,
    request: GitHubWorkflowImportRequest,
    service: Annotated[
        GitHubIntegrationService,
        Depends(get_github_integration_service),
    ],
) -> GitHubWorkflowImportResponse:
    result = await service.import_workflow(_to_command(request))
    if not result.created:
        response.status_code = status.HTTP_200_OK
    return GitHubWorkflowImportResponse.model_validate(asdict(result))


@router.post(
    "/webhook",
    response_model=GitHubWorkflowImportResponse | dict[str, Any],
    status_code=status.HTTP_200_OK,
    responses={401: {"description": "Invalid GitHub webhook signature"}},
)
async def receive_github_webhook(
    request: Request,
    service: Annotated[
        GitHubIntegrationService,
        Depends(get_github_integration_service),
    ],
    event_name: Annotated[str, Header(alias="X-GitHub-Event")],
    signature: Annotated[str | None, Header(alias="X-Hub-Signature-256")] = None,
) -> GitHubWorkflowImportResponse | dict[str, Any]:
    settings = request.app.state.settings
    secret = settings.github_webhook_secret
    if secret is None:
        raise ServiceUnavailableError("GitHub webhook secret is not configured")
    body = await request.body()
    expected_signature = "sha256=" + hmac.new(
        secret.get_secret_value().encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()
    if signature is None or not hmac.compare_digest(signature, expected_signature):
        raise HTTPException(status_code=401, detail="Invalid webhook signature")

    if event_name not in {"workflow_run", "workflow_job"}:
        return {"accepted": True, "ignored": True, "reason": "Unsupported event"}
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Invalid webhook JSON") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Webhook payload must be an object")

    if event_name == "workflow_run":
        normalized = _normalize_webhook("workflow_run", payload)
    else:
        normalized = _normalize_webhook("workflow_job", payload)
    if normalized is None:
        return {"accepted": True, "ignored": True, "reason": "Event is not a failure"}
    result = await service.import_workflow(_to_command(normalized))
    return GitHubWorkflowImportResponse.model_validate(asdict(result))


@router.get("/runs", response_model=GitHubWorkflowRunListResponse)
async def list_github_runs(
    service: Annotated[
        GitHubIntegrationService,
        Depends(get_github_integration_service),
    ],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> GitHubWorkflowRunListResponse:
    records = await service.list_runs(limit=limit)
    return GitHubWorkflowRunListResponse(
        items=[to_run_response(record) for record in records]
    )


@router.get("/incidents", response_model=GitHubWorkflowRunListResponse)
async def list_github_incidents(
    service: Annotated[
        GitHubIntegrationService,
        Depends(get_github_integration_service),
    ],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> GitHubWorkflowRunListResponse:
    records = await service.list_runs(limit=limit)
    return GitHubWorkflowRunListResponse(
        items=[to_run_response(record) for record in records]
    )


@router.get("/metrics", response_model=GitHubIntegrationMetricsResponse)
async def get_github_metrics(
    service: Annotated[
        GitHubIntegrationService,
        Depends(get_github_integration_service),
    ],
) -> GitHubIntegrationMetricsResponse:
    return to_metrics_response(await service.get_metrics())


@router.post(
    "/runs/{run_id}/investigate",
    response_model=GitHubWorkflowImportResponse,
)
async def investigate_github_run(
    run_id: int,
    service: Annotated[
        GitHubIntegrationService,
        Depends(get_github_integration_service),
    ],
    repository: Annotated[str, Query(min_length=3, max_length=200)],
) -> GitHubWorkflowImportResponse:
    result = await service.investigate_run(repository.lower(), run_id)
    return GitHubWorkflowImportResponse.model_validate(asdict(result))


def _to_command(
    request: GitHubWorkflowImportRequest,
) -> GitHubWorkflowImportCommand:
    failures: tuple[GitHubFailureInput, ...] = ()
    if any((request.job_name, request.failed_step, request.failure_message, request.log_snippet)):
        failures = (
            GitHubFailureInput(
                job_id=request.job_id,
                job_name=request.job_name or request.workflow,
                failed_step=request.failed_step or "Workflow run",
                failure_message=request.failure_message or request.conclusion,
                log_snippet=request.log_snippet,
            ),
        )
    return GitHubWorkflowImportCommand(
        event_type=request.event_type,
        repository=request.repository,
        workflow=request.workflow,
        branch=request.branch,
        commit_sha=request.commit_sha,
        run_id=request.run_id,
        status=request.status,
        conclusion=request.conclusion,
        triggered_at=request.triggered_at,
        failures=failures,
        auto_investigate=request.auto_investigate,
    )


def _normalize_webhook(
    event_name: Literal["workflow_run", "workflow_job"],
    payload: dict[str, Any],
) -> GitHubWorkflowImportRequest | None:
    repository_data = payload.get("repository")
    repository = (
        repository_data.get("full_name")
        if isinstance(repository_data, dict)
        else None
    )
    if not isinstance(repository, str):
        raise HTTPException(status_code=400, detail="Webhook repository is missing")

    if event_name == "workflow_run":
        run = payload.get("workflow_run")
        if not isinstance(run, dict):
            raise HTTPException(status_code=400, detail="workflow_run is missing")
        if payload.get("action") != "completed" or not run.get("conclusion"):
            return None
        if run.get("conclusion") not in GITHUB_FAILURE_CONCLUSIONS:
            return None
        workflow = run.get("name") or f"workflow-{run.get('workflow_id', 'unknown')}"
        job_id = None
        job_name = str(workflow)
        failed_step = "Workflow run"
        failure_message = str(run.get("conclusion"))
        triggered_at = run.get("run_started_at") or run.get("created_at")
        branch = run.get("head_branch") or ""
        commit_sha = run.get("head_sha") or ""
        run_id = run.get("id")
        status_value = run.get("status") or "completed"
        conclusion = str(run.get("conclusion") or "failure")
    else:
        job = payload.get("workflow_job")
        if not isinstance(job, dict):
            raise HTTPException(status_code=400, detail="workflow_job is missing")
        if payload.get("action") != "completed" or job.get("conclusion") == "success":
            return None
        if job.get("conclusion") not in GITHUB_FAILURE_CONCLUSIONS:
            return None
        steps = job.get("steps")
        failed_steps = [
            step.get("name")
            for step in steps
            if isinstance(step, dict) and step.get("conclusion") == "failure"
        ] if isinstance(steps, list) else []
        job_id = job.get("id")
        job_name = str(job.get("name") or "GitHub Actions job")
        failed_step = str(failed_steps[-1]) if failed_steps else "Workflow job"
        failure_message = str(job.get("conclusion") or "failure")
        triggered_at = job.get("started_at") or job.get("created_at")
        branch = job.get("head_branch") or ""
        commit_sha = job.get("head_sha") or ""
        run_id = job.get("run_id")
        status_value = job.get("status") or "completed"
        conclusion = str(job.get("conclusion") or "failure")
        workflow = str(
            job.get("workflow_name")
            or payload.get("workflow_name")
            or f"workflow-run-{run_id}"
        )

    if not isinstance(triggered_at, str) or not isinstance(run_id, int):
        raise HTTPException(status_code=400, detail="Webhook run metadata is incomplete")
    try:
        occurred_at = datetime.fromisoformat(triggered_at.replace("Z", "+00:00"))
        return GitHubWorkflowImportRequest(
            event_type=event_name,
            repository=repository,
            workflow=str(workflow),
            branch=str(branch),
            commit_sha=str(commit_sha),
            run_id=run_id,
            status=str(status_value),
            conclusion=conclusion,
            triggered_at=occurred_at,
            job_id=job_id,
            job_name=job_name,
            failed_step=failed_step,
            failure_message=failure_message,
        )
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail="Webhook run metadata is invalid") from exc
