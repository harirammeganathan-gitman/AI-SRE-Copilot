from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from backend.app.application.dto.corpus import CorpusEntryCommand
from backend.app.application.dto.dashboard import DashboardSummary
from backend.app.application.dto.document import (
    DocumentIndexResult,
    DocumentIngestCommand,
    DocumentIngestionResult,
)
from backend.app.application.dto.evaluation import EvaluationDashboard
from backend.app.application.dto.github_integration import (
    GitHubWorkflowImportCommand,
    GitHubWorkflowImportResult,
)
from backend.app.application.dto.ground_truth_evaluation import (
    EvaluationComparisonPage,
    GroundTruthEvaluationMetrics,
)
from backend.app.application.dto.incident import CreateIncidentCommand
from backend.app.application.dto.investigation import AgenticInvestigationResult
from backend.app.application.dto.rag import RagSearchResult, RetrievalQuery
from backend.app.application.dto.rca import GenerateRcaCommand
from backend.app.application.dto.review import ReviewRcaCommand
from backend.app.application.dto.review_intelligence import (
    EvaluationDatasetPageDto,
    EvaluationDatasetStatsDto,
    ReviewDatasetPageDto,
    ReviewIntelligence,
)
from backend.app.domain.entities.document import DocumentChunk
from backend.app.domain.entities.github_workflow import (
    GitHubFailureInput,
    GitHubIntegrationMetrics,
    GitHubWorkflowRunRecord,
)
from backend.app.domain.entities.incident import Incident
from backend.app.domain.entities.incident_review_feedback import (
    IncidentReviewFeedback,
    ReviewMetrics,
)
from backend.app.domain.entities.rca_report import RcaReport
from backend.app.domain.entities.real_incident_corpus import (
    RealIncidentCorpusEntry,
    RealIncidentCorpusMetrics,
    RealIncidentCorpusPage,
)
from backend.app.domain.value_objects.evidence import EvidenceReference
from backend.app.domain.value_objects.page import Page


class AsyncReadable(Protocol):
    async def read(self, size: int = -1) -> bytes: ...


class DocumentIngestionService(Protocol):
    async def ingest(
        self,
        content: AsyncReadable,
        *,
        filename: str,
        content_type: str | None,
        command: DocumentIngestCommand,
    ) -> DocumentIngestionResult: ...


class DocumentIndexer(Protocol):
    async def index(self, chunks: Sequence[DocumentChunk]) -> DocumentIndexResult: ...


class HealthCheck(Protocol):
    async def is_healthy(self) -> bool: ...


class GitHubActionsLogProvider(Protocol):
    async def fetch_failure_logs(
        self,
        repository: str,
        run_id: int,
    ) -> tuple[GitHubFailureInput, ...]: ...


class DocumentRepositoryHealth(HealthCheck, Protocol):
    pass


class IncidentService(Protocol):
    async def create(self, command: CreateIncidentCommand) -> Incident: ...

    async def get_by_id(self, incident_id: UUID) -> Incident: ...

    async def get_by_number(self, incident_number: str) -> Incident | None: ...

    async def list_incidents(self, *, limit: int) -> Sequence[Incident]: ...


class RagService(Protocol):
    async def search(self, query: RetrievalQuery) -> RagSearchResult: ...

    async def retrieve(self, query: RetrievalQuery) -> Sequence[EvidenceReference]: ...


class RcaService(Protocol):
    async def generate(self, command: GenerateRcaCommand) -> RcaReport: ...


class AgenticInvestigationRunner(Protocol):
    async def investigate(
        self,
        command: GenerateRcaCommand,
    ) -> AgenticInvestigationResult: ...


class RcaReportQueryService(Protocol):
    async def list_reports(
        self,
        *,
        incident_id: UUID | None,
        limit: int,
        cursor: str | None,
    ) -> Page[RcaReport]: ...

    async def get_report(self, report_id: UUID) -> RcaReport: ...


class RcaReviewService(Protocol):
    async def review(self, command: ReviewRcaCommand) -> IncidentReviewFeedback: ...

    async def list_history(
        self,
        report_id: UUID,
        *,
        limit: int,
    ) -> tuple[IncidentReviewFeedback, ...]: ...

    async def get_metrics(self) -> ReviewMetrics: ...


class DashboardService(Protocol):
    async def get_summary(self) -> DashboardSummary: ...


class EvaluationService(Protocol):
    async def get_dashboard(self) -> EvaluationDashboard: ...


class ReviewIntelligenceService(Protocol):
    async def get_intelligence(self) -> ReviewIntelligence: ...

    async def get_dataset(
        self,
        *,
        limit: int,
        cursor: str | None,
    ) -> ReviewDatasetPageDto: ...

    async def get_evaluation_dataset(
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
    ) -> EvaluationDatasetPageDto: ...

    async def get_dataset_stats(self) -> EvaluationDatasetStatsDto: ...


class GroundTruthEvaluationService(Protocol):
    async def get_metrics(self) -> GroundTruthEvaluationMetrics: ...

    async def get_comparisons(
        self,
        *,
        limit: int,
        cursor: str | None,
    ) -> EvaluationComparisonPage: ...


class RealIncidentCorpusService(Protocol):
    async def create(
        self,
        command: CorpusEntryCommand,
    ) -> RealIncidentCorpusEntry: ...

    async def create_many(
        self,
        commands: tuple[CorpusEntryCommand, ...],
    ) -> tuple[RealIncidentCorpusEntry, ...]: ...

    async def get(self, corpus_id: UUID) -> RealIncidentCorpusEntry: ...

    async def update(
        self,
        corpus_id: UUID,
        command: CorpusEntryCommand,
    ) -> RealIncidentCorpusEntry: ...

    async def list_entries(
        self,
        *,
        search: str | None,
        severity: str | None,
        source_name: str | None,
        linked: bool | None,
        page: int,
        page_size: int,
    ) -> RealIncidentCorpusPage: ...

    async def get_metrics(self) -> RealIncidentCorpusMetrics: ...


class GitHubIntegrationService(Protocol):
    async def import_workflow(
        self,
        command: GitHubWorkflowImportCommand,
    ) -> GitHubWorkflowImportResult: ...

    async def investigate_run(
        self,
        repository: str,
        run_id: int,
    ) -> GitHubWorkflowImportResult: ...

    async def list_runs(self, *, limit: int) -> Sequence[GitHubWorkflowRunRecord]: ...

    async def get_metrics(self) -> GitHubIntegrationMetrics: ...
