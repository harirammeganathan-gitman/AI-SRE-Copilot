import hmac

from fastapi import Request

from backend.app.application.container import ServiceContainer
from backend.app.application.exceptions import (
    AuthenticationRequiredError,
    ServiceUnavailableError,
)
from backend.app.application.ports.services import (
    AgenticInvestigationRunner,
    DashboardService,
    DocumentIngestionService,
    EvaluationService,
    GitHubIntegrationService,
    GroundTruthEvaluationService,
    IncidentService,
    RagService,
    RcaReportQueryService,
    RcaReviewService,
    RcaService,
    RealIncidentCorpusService,
    ReviewIntelligenceService,
)
from backend.app.core.config import Settings

_API_KEY_EXEMPT_PATHS = {"/health/live", "/health/ready"}


def require_api_key(request: Request) -> None:
    settings = request.app.state.settings
    if not isinstance(settings, Settings):
        raise RuntimeError("Application settings are not configured")

    webhook_path = f"{settings.api_v1_prefix}/integrations/github/webhook"
    if (
        request.url.path in _API_KEY_EXEMPT_PATHS
        or request.url.path == webhook_path
        or settings.api_key is None
    ):
        return

    authorization = request.headers.get("Authorization", "")
    scheme, separator, supplied_key = authorization.partition(" ")
    if (
        scheme.lower() != "bearer"
        or not separator
        or not hmac.compare_digest(
            supplied_key.encode("utf-8"),
            settings.api_key.get_secret_value().encode("utf-8"),
        )
    ):
        raise AuthenticationRequiredError("A valid API key is required")


def get_container(request: Request) -> ServiceContainer:
    container = getattr(request.app.state, "container", None)
    if not isinstance(container, ServiceContainer):
        raise RuntimeError("Application service container is not configured")
    return container


def get_document_ingestion_service(request: Request) -> DocumentIngestionService:
    container = get_container(request)
    if container.document_ingestion is None:
        raise ServiceUnavailableError("Document ingestion service is not configured")
    return container.document_ingestion


def get_incident_service(request: Request) -> IncidentService:
    container = get_container(request)
    if container.incidents is None:
        raise ServiceUnavailableError("Incident service is not configured")
    return container.incidents


def get_rag_service(request: Request) -> RagService:
    container = get_container(request)
    if container.rag is None:
        raise ServiceUnavailableError("RAG service is not configured")
    return container.rag


def get_rca_service(request: Request) -> RcaService:
    container = get_container(request)
    if container.rca is None:
        raise ServiceUnavailableError("RCA service is not configured")
    return container.rca


def get_agentic_investigation_service(
    request: Request,
) -> AgenticInvestigationRunner:
    container = get_container(request)
    if container.agentic_investigation is None:
        raise ServiceUnavailableError("Agentic investigation service is not configured")
    return container.agentic_investigation


def get_rca_report_query_service(request: Request) -> RcaReportQueryService:
    container = get_container(request)
    if container.rca_report_query is None:
        raise ServiceUnavailableError("RCA report query service is not configured")
    return container.rca_report_query


def get_rca_review_service(request: Request) -> RcaReviewService:
    container = get_container(request)
    if container.rca_review is None:
        raise ServiceUnavailableError("RCA review service is not configured")
    return container.rca_review


def get_dashboard_service(request: Request) -> DashboardService:
    container = get_container(request)
    if container.dashboard is None:
        raise ServiceUnavailableError("Dashboard service is not configured")
    return container.dashboard


def get_evaluation_service(request: Request) -> EvaluationService:
    container = get_container(request)
    if container.evaluation is None:
        raise ServiceUnavailableError("Evaluation service is not configured")
    return container.evaluation


def get_review_intelligence_service(request: Request) -> ReviewIntelligenceService:
    container = get_container(request)
    if container.review_intelligence is None:
        raise ServiceUnavailableError("Review intelligence service is not configured")
    return container.review_intelligence


def get_ground_truth_evaluation_service(
    request: Request,
) -> GroundTruthEvaluationService:
    container = get_container(request)
    if container.ground_truth_evaluation is None:
        raise ServiceUnavailableError("Ground-truth evaluation service is not configured")
    return container.ground_truth_evaluation


def get_real_incident_corpus_service(
    request: Request,
) -> RealIncidentCorpusService:
    container = get_container(request)
    if container.real_incident_corpus is None:
        raise ServiceUnavailableError("Real incident corpus service is not configured")
    return container.real_incident_corpus


def get_github_integration_service(request: Request) -> GitHubIntegrationService:
    container = get_container(request)
    if container.github_integration is None:
        raise ServiceUnavailableError("GitHub integration service is not configured")
    return container.github_integration
