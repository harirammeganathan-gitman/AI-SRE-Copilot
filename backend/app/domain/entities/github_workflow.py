from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

GITHUB_FAILURE_CONCLUSIONS = frozenset(
    {
        "failure",
        "timed_out",
        "cancelled",
        "action_required",
        "startup_failure",
        "stale",
    }
)


@dataclass(frozen=True, slots=True)
class GitHubWorkflowRun:
    repository: str
    run_id: int
    workflow: str
    branch: str
    commit_sha: str
    status: str
    conclusion: str
    triggered_at: datetime
    incident_id: UUID
    investigation_status: str = "not_requested"
    investigation_report_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class GitHubWorkflowFailure:
    repository: str
    run_id: int
    failure_key: str
    job_id: int | None
    job_name: str
    failed_step: str
    failure_message: str
    log_snippet: str
    incident_id: UUID


@dataclass(frozen=True, slots=True)
class GitHubWorkflowRunRecord:
    run: GitHubWorkflowRun
    incident_number: str
    incident_title: str
    failures: tuple[GitHubWorkflowFailure, ...]


@dataclass(frozen=True, slots=True)
class GitHubIntegrationMetrics:
    imported_runs: int
    linked_incidents: int
    investigation_attempts: int
    successful_investigations: int
    investigation_success_rate: float | None
    review_count: int
    approved_reviews: int
    rejected_reviews: int
    modified_reviews: int


@dataclass(frozen=True, slots=True)
class GitHubFailureInput:
    job_id: int | None
    job_name: str
    failed_step: str
    failure_message: str
    log_snippet: str
