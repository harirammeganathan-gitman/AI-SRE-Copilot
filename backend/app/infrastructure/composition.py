from backend.app.application.container import ServiceContainer
from backend.app.application.ports.services import (
    AgenticInvestigationRunner,
    DashboardService,
    DocumentIndexer,
    DocumentIngestionService,
    EvaluationService,
    GitHubActionsLogProvider,
    GitHubIntegrationService,
    GroundTruthEvaluationService,
    HealthCheck,
    IncidentService,
    RagService,
    RcaReportQueryService,
    RcaReviewService,
    RcaService,
    RealIncidentCorpusService,
    ReviewIntelligenceService,
)
from backend.app.application.services.document_ingestion import DefaultDocumentIngestionService
from backend.app.application.services.evaluation import DefaultEvaluationService
from backend.app.application.services.github_integration import (
    DefaultGitHubIntegrationService,
)
from backend.app.application.services.ground_truth_evaluation import (
    DefaultGroundTruthEvaluationService,
)
from backend.app.application.services.incidents import DefaultIncidentService
from backend.app.application.services.rca_review import DefaultRcaReviewService
from backend.app.application.services.real_incident_corpus import (
    DefaultRealIncidentCorpusService,
)
from backend.app.application.services.report_queries import (
    DefaultDashboardService,
    DefaultRcaReportQueryService,
)
from backend.app.application.services.review_intelligence import (
    DefaultReviewIntelligenceService,
)
from backend.app.core.config import Settings
from backend.app.domain.repositories.dashboard_repository import DashboardRepository
from backend.app.domain.repositories.document_repository import DocumentRepository
from backend.app.domain.repositories.evaluation_repository import EvaluationRepository
from backend.app.domain.repositories.github_workflow_repository import (
    GitHubWorkflowRepository,
)
from backend.app.domain.repositories.incident_repository import IncidentRepository
from backend.app.domain.repositories.incident_review_feedback_repository import (
    IncidentReviewFeedbackRepository,
)
from backend.app.domain.repositories.rca_report_repository import RcaReportRepository
from backend.app.domain.repositories.real_incident_corpus_repository import (
    RealIncidentCorpusRepository,
)


def build_container(
    settings: Settings,
    *,
    document_repository: DocumentRepository | None = None,
    incident_repository: IncidentRepository | None = None,
    document_indexer: DocumentIndexer | None = None,
    rag_service: RagService | None = None,
    rca_service: RcaService | None = None,
    agentic_investigation: AgenticInvestigationRunner | None = None,
    rca_report_repository: RcaReportRepository | None = None,
    incident_review_feedback_repository: IncidentReviewFeedbackRepository | None = None,
    dashboard_repository: DashboardRepository | None = None,
    evaluation_repository: EvaluationRepository | None = None,
    real_incident_corpus_repository: RealIncidentCorpusRepository | None = None,
    github_workflow_repository: GitHubWorkflowRepository | None = None,
    github_log_provider: GitHubActionsLogProvider | None = None,
    database_health: HealthCheck | None = None,
    ollama_health: HealthCheck | None = None,
    ollama_chat_health: HealthCheck | None = None,
    chroma_health: HealthCheck | None = None,
) -> ServiceContainer:
    ingestion_service: DocumentIngestionService | None = None
    if document_repository is not None and document_indexer is not None:
        ingestion_service = DefaultDocumentIngestionService(
            document_repository,
            document_indexer,
            max_upload_size_bytes=settings.max_upload_size_bytes,
        )
    rca_report_query: RcaReportQueryService | None = None
    if rca_report_repository is not None:
        rca_report_query = DefaultRcaReportQueryService(rca_report_repository)
    rca_review: RcaReviewService | None = None
    if (
        rca_report_repository is not None
        and incident_review_feedback_repository is not None
    ):
        rca_review = DefaultRcaReviewService(
            rca_report_repository,
            incident_review_feedback_repository,
        )
    dashboard_service: DashboardService | None = None
    if dashboard_repository is not None:
        dashboard_service = DefaultDashboardService(dashboard_repository)
    evaluation_service: EvaluationService | None = None
    if evaluation_repository is not None:
        evaluation_service = DefaultEvaluationService(evaluation_repository)
    review_intelligence_service: ReviewIntelligenceService | None = None
    ground_truth_evaluation_service: GroundTruthEvaluationService | None = None
    if incident_review_feedback_repository is not None:
        review_intelligence_service = DefaultReviewIntelligenceService(
            incident_review_feedback_repository
        )
        ground_truth_evaluation_service = DefaultGroundTruthEvaluationService(
            incident_review_feedback_repository
        )
    incident_service: IncidentService | None = None
    if incident_repository is not None:
        incident_service = DefaultIncidentService(incident_repository)
    real_incident_corpus_service: RealIncidentCorpusService | None = None
    if real_incident_corpus_repository is not None:
        real_incident_corpus_service = DefaultRealIncidentCorpusService(
            real_incident_corpus_repository
        )
    github_integration_service: GitHubIntegrationService | None = None
    if (
        github_workflow_repository is not None
        and incident_service is not None
        and (ingestion_service is not None or settings.deployment_mode == "demo")
    ):
        github_integration_service = DefaultGitHubIntegrationService(
            github_workflow_repository,
            incident_service,
            ingestion_service,
            auto_investigate=(
                settings.github_auto_investigate
                and settings.deployment_mode == "full"
            ),
            investigation_runner=agentic_investigation,
            log_provider=github_log_provider,
            investigation_enabled=settings.deployment_mode == "full",
        )
    return ServiceContainer(
        deployment_mode=settings.deployment_mode,
        document_ingestion=ingestion_service,
        rag=rag_service,
        rca=rca_service,
        agentic_investigation=agentic_investigation,
        rca_report_query=rca_report_query,
        rca_review=rca_review,
        dashboard=dashboard_service,
        evaluation=evaluation_service,
        review_intelligence=review_intelligence_service,
        ground_truth_evaluation=ground_truth_evaluation_service,
        incidents=incident_service,
        real_incident_corpus=real_incident_corpus_service,
        github_integration=github_integration_service,
        database_health=database_health,
        ollama_health=ollama_health,
        ollama_chat_health=ollama_chat_health,
        chroma_health=chroma_health,
    )
