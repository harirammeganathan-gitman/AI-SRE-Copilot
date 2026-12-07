from uuid import UUID

from pydantic import Field, model_validator

from backend.app.interfaces.api.schemas.common import ApiSchema
from backend.app.interfaces.api.v1.schemas.rca import RcaReportResponse


class AgenticInvestigationRequest(ApiSchema):
    incident_id: UUID
    question: str = Field(min_length=3, max_length=4000)

    @model_validator(mode="after")
    def validate_question(self) -> "AgenticInvestigationRequest":
        if not self.question.strip():
            raise ValueError("question must not be empty")
        return self


class AgenticValidationResultResponse(ApiSchema):
    passed: bool
    degraded: bool
    consistency_score: int = Field(ge=0, le=100)
    attempts: int = Field(ge=0)
    failed_rules: list[str]


class AgentFindingResponse(ApiSchema):
    agent: str
    finding: str
    source_id: str


class AgenticInvestigationResponse(ApiSchema):
    rca: RcaReportResponse
    agent_trace: list[str]
    validation_result: AgenticValidationResultResponse
    participating_agents: list[str]
    agent_findings: list[AgentFindingResponse]
    detected_patterns: list[str]
    routing_decision: str
    investigation_summary: str
