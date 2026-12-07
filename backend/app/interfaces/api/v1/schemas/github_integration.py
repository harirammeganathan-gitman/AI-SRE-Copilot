from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from backend.app.domain.entities.github_workflow import (
    GITHUB_FAILURE_CONCLUSIONS,
    GitHubIntegrationMetrics,
    GitHubWorkflowRunRecord,
)
from backend.app.interfaces.api.schemas.common import ApiSchema


class GitHubWorkflowImportRequest(ApiSchema):
    event_type: Literal["manual", "workflow_run", "workflow_job"] = "manual"
    repository: str = Field(pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", max_length=200)
    workflow: str = Field(min_length=1, max_length=300)
    branch: str = Field(default="", max_length=300)
    commit_sha: str = Field(default="", max_length=100)
    run_id: int = Field(ge=1)
    status: str = Field(default="completed", max_length=50)
    conclusion: str = Field(default="failure", max_length=50)
    triggered_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    job_id: int | None = Field(default=None, ge=1)
    job_name: str = Field(default="", max_length=300)
    failed_step: str = Field(default="", max_length=300)
    failure_message: str = Field(default="", max_length=4000)
    log_snippet: str = Field(default="", max_length=20_000)
    auto_investigate: bool | None = None

    @field_validator("repository")
    @classmethod
    def normalize_repository(cls, value: str) -> str:
        return value.strip().lower()

    @model_validator(mode="after")
    def validate_triggered_at(self) -> "GitHubWorkflowImportRequest":
        if self.triggered_at.utcoffset() is None:
            raise ValueError("triggered_at must include a timezone")
        if self.conclusion not in GITHUB_FAILURE_CONCLUSIONS:
            raise ValueError("conclusion must represent a failed workflow run")
        return self


class GitHubWorkflowImportResponse(ApiSchema):
    repository: str
    run_id: int
    incident_id: UUID
    incident_number: str
    created: bool
    investigation_status: str
    investigation_report_id: UUID | None


class GitHubWorkflowFailureResponse(ApiSchema):
    job_id: int | None
    job_name: str
    failed_step: str
    failure_message: str
    log_snippet: str


class GitHubWorkflowRunResponse(ApiSchema):
    repository: str
    workflow: str
    branch: str
    commit_sha: str
    run_id: int
    status: str
    conclusion: str
    triggered_at: datetime
    incident_id: UUID
    incident_number: str
    incident_title: str
    investigation_status: str
    investigation_report_id: UUID | None
    failures: list[GitHubWorkflowFailureResponse]


class GitHubWorkflowRunListResponse(ApiSchema):
    items: list[GitHubWorkflowRunResponse]


class GitHubIntegrationMetricsResponse(ApiSchema):
    imported_runs: int
    linked_incidents: int
    investigation_attempts: int
    successful_investigations: int
    investigation_success_rate: float | None
    review_count: int
    approved_reviews: int
    rejected_reviews: int
    modified_reviews: int
    approval_rate: float | None
    rejection_rate: float | None
    modification_rate: float | None


def to_run_response(record: GitHubWorkflowRunRecord) -> GitHubWorkflowRunResponse:
    run = record.run
    return GitHubWorkflowRunResponse(
        repository=run.repository,
        workflow=run.workflow,
        branch=run.branch,
        commit_sha=run.commit_sha,
        run_id=run.run_id,
        status=run.status,
        conclusion=run.conclusion,
        triggered_at=run.triggered_at,
        incident_id=run.incident_id,
        incident_number=record.incident_number,
        incident_title=record.incident_title,
        investigation_status=run.investigation_status,
        investigation_report_id=run.investigation_report_id,
        failures=[
            GitHubWorkflowFailureResponse(
                job_id=failure.job_id,
                job_name=failure.job_name,
                failed_step=failure.failed_step,
                failure_message=failure.failure_message,
                log_snippet=failure.log_snippet,
            )
            for failure in record.failures
        ],
    )


def to_metrics_response(
    metrics: GitHubIntegrationMetrics,
) -> GitHubIntegrationMetricsResponse:
    total = metrics.review_count
    return GitHubIntegrationMetricsResponse(
        imported_runs=metrics.imported_runs,
        linked_incidents=metrics.linked_incidents,
        investigation_attempts=metrics.investigation_attempts,
        successful_investigations=metrics.successful_investigations,
        investigation_success_rate=metrics.investigation_success_rate,
        review_count=total,
        approved_reviews=metrics.approved_reviews,
        rejected_reviews=metrics.rejected_reviews,
        modified_reviews=metrics.modified_reviews,
        approval_rate=metrics.approved_reviews / total if total else None,
        rejection_rate=metrics.rejected_reviews / total if total else None,
        modification_rate=metrics.modified_reviews / total if total else None,
    )
