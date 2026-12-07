from typing import Annotated

from fastapi import APIRouter, Depends, status

from backend.app.application.dto.rca import GenerateRcaCommand
from backend.app.application.ports.services import (
    AgenticInvestigationRunner,
    IncidentService,
)
from backend.app.interfaces.api.dependencies import (
    get_agentic_investigation_service,
    get_incident_service,
)
from backend.app.interfaces.api.v1.endpoints.rca import _to_response
from backend.app.interfaces.api.v1.schemas.investigation import (
    AgentFindingResponse,
    AgenticInvestigationRequest,
    AgenticInvestigationResponse,
    AgenticValidationResultResponse,
)

router = APIRouter(tags=["agentic investigation"])


@router.post(
    "/investigate-agentic",
    response_model=AgenticInvestigationResponse,
    status_code=status.HTTP_200_OK,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "RAG or Ollama is unavailable"
        },
        status.HTTP_504_GATEWAY_TIMEOUT: {
            "description": "Ollama generation timed out"
        },
    },
)
async def investigate_agentic(
    request: AgenticInvestigationRequest,
    incident_service: Annotated[IncidentService, Depends(get_incident_service)],
    investigation_service: Annotated[
        AgenticInvestigationRunner,
        Depends(get_agentic_investigation_service),
    ],
) -> AgenticInvestigationResponse:
    await incident_service.get_by_id(request.incident_id)
    result = await investigation_service.investigate(
        GenerateRcaCommand(
            incident_id=request.incident_id,
            question=request.question,
        )
    )
    return AgenticInvestigationResponse(
        rca=_to_response(result.report),
        agent_trace=list(result.agent_trace),
        validation_result=AgenticValidationResultResponse(
            passed=result.validation_result.passed,
            degraded=result.validation_result.degraded,
            consistency_score=result.validation_result.consistency_score,
            attempts=result.validation_result.attempts,
            failed_rules=list(result.validation_result.failed_rules),
        ),
        participating_agents=list(result.participating_agents),
        agent_findings=[
            AgentFindingResponse(
                agent=finding.agent,
                finding=finding.finding,
                source_id=finding.source_id,
            )
            for finding in result.agent_findings
        ],
        detected_patterns=list(result.detected_patterns),
        routing_decision=result.routing_decision,
        investigation_summary=result.investigation_summary,
    )
