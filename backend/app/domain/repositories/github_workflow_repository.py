from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from backend.app.domain.entities.github_workflow import (
    GitHubIntegrationMetrics,
    GitHubWorkflowFailure,
    GitHubWorkflowRun,
    GitHubWorkflowRunRecord,
)


class GitHubWorkflowRepository(Protocol):
    async def save_run(self, run: GitHubWorkflowRun) -> GitHubWorkflowRun: ...

    async def get_run(
        self,
        repository: str,
        run_id: int,
    ) -> GitHubWorkflowRun | None: ...

    async def save_failure(self, failure: GitHubWorkflowFailure) -> None: ...

    async def list_runs(self, *, limit: int) -> Sequence[GitHubWorkflowRunRecord]: ...

    async def update_investigation(
        self,
        repository: str,
        run_id: int,
        *,
        status: str,
        report_id: UUID | None,
    ) -> None: ...

    async def get_metrics(self) -> GitHubIntegrationMetrics: ...
