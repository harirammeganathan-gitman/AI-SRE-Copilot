from dataclasses import dataclass
from datetime import datetime

from backend.app.domain.entities.github_workflow import GitHubFailureInput


@dataclass(frozen=True, slots=True)
class GitHubWorkflowImportCommand:
    event_type: str
    repository: str
    workflow: str
    branch: str
    commit_sha: str
    run_id: int
    status: str
    conclusion: str
    triggered_at: datetime
    failures: tuple[GitHubFailureInput, ...]
    auto_investigate: bool | None = None


@dataclass(frozen=True, slots=True)
class GitHubWorkflowImportResult:
    repository: str
    run_id: int
    incident_id: str
    incident_number: str
    created: bool
    investigation_status: str
    investigation_report_id: str | None
