import operator
from typing import Annotated, Literal, TypedDict
from uuid import UUID

from backend.app.application.dto.investigation import AgentFinding
from backend.app.application.dto.rag import RagSearchResult
from backend.app.application.dto.rca import (
    CanonicalEvidenceCandidate,
    RcaGeneratedContent,
    RcaGeneratedEvidence,
    RootCauseCandidate,
)
from backend.app.domain.entities.rca_report import RcaReport
from backend.app.domain.value_objects.evidence import EvidenceReference
from backend.app.domain.value_objects.rca_validation_audit import (
    RcaValidationAttempt,
    RcaValidationSupport,
)

InvestigationStage = Literal[
    "start",
    "retrieved",
    "analyzed",
    "rejected",
    "specialist_completed",
    "generated",
    "validated",
    "finalized",
]
InvestigationHandoff = Literal[
    "retrieve",
    "generate",
    "validate",
    "fallback",
    "finalize",
    "dns_agent",
    "storage_agent",
    "memory_agent",
    "kubernetes_agent",
    "security_agent",
    "network_agent",
    "cicd_agent",
]


class InvestigationState(TypedDict, total=False):
    incident_id: UUID
    question: str
    retrieved_chunks: list[EvidenceReference]
    detected_patterns: list[str]
    evidence: list[RcaGeneratedEvidence]
    root_cause: str | None
    impact: str | None
    consequence: str | None
    severity: Literal["P1", "P2", "P3", "P4", "unknown"]
    recommendations: list[str]
    preventive_actions: list[str]
    validation_result: bool | None
    agent_trace: Annotated[list[str], operator.add]
    participating_agents: list[str]
    agent_findings: Annotated[list[AgentFinding], operator.add]
    routing_decision: str
    investigation_summary: str

    stage: InvestigationStage
    handoff_target: InvestigationHandoff
    specialist_index: int
    retrieval: RagSearchResult | None
    root_cause_candidates: tuple[RootCauseCandidate, ...]
    canonical_candidates: tuple[CanonicalEvidenceCandidate, ...]
    draft: RcaGeneratedContent | None
    raw_response: str | None
    validation_error: str | None
    validation_support: tuple[RcaValidationSupport, ...]
    validation_audit: list[RcaValidationAttempt]
    attempt: int
    degraded: bool
    report: RcaReport | None
