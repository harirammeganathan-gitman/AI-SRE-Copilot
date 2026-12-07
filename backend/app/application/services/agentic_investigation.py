import logging
import re
from typing import Literal

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from backend.app.application.dto.investigation import (
    AgentFinding,
    AgenticInvestigationResult,
    AgenticValidationResult,
)
from backend.app.application.dto.rag import RagSearchResult
from backend.app.application.dto.rca import (
    CanonicalEvidenceCandidate,
    GenerateRcaCommand,
    RcaGeneratedContent,
    RootCauseCandidate,
)
from backend.app.application.exceptions import (
    InvalidQueryError,
    ServiceUnavailableError,
    UpstreamTimeoutError,
)
from backend.app.application.investigation.state import (
    InvestigationHandoff,
    InvestigationState,
)
from backend.app.application.services.rca_generation import DefaultRcaGenerationService
from backend.app.application.services.rca_validator import RcaValidationError
from backend.app.domain.repositories.evaluation_repository import EvaluationRepository
from backend.app.domain.value_objects.evidence import EvidenceReference
from backend.app.domain.value_objects.rca_validation_audit import (
    RcaValidationAttempt,
    RcaValidationFailure,
)

logger = logging.getLogger(__name__)

_SPECIALISTS = (
    ("dns_agent", "DNS Agent"),
    ("storage_agent", "Storage Agent"),
    ("memory_agent", "Memory Agent"),
    ("kubernetes_agent", "Kubernetes Agent"),
    ("security_agent", "Security Agent"),
    ("network_agent", "Network Agent"),
    ("cicd_agent", "CI/CD Agent"),
)
_SPECIALIST_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    "DNS Agent": (
        re.compile(
            r"\bDNS lookup failed\b|\bDNS resolution failed\b|"
            r"\bhostname (?:was )?not resolved\b|\bNXDOMAIN\b|"
            r"\bcould not resolve (?:host|hostname)\b|"
            r"\btemporary failure in name resolution\b",
            re.IGNORECASE,
        ),
    ),
    "Storage Agent": (
        re.compile(
            r"\bno space left on (?:the )?device\b|\bENOSPC\b|"
            r"\bstorage (?:exhaustion|exhausted)\b|\bvolume exhaustion\b|"
            r"\b(?:disk|filesystem|file system|volume)(?: capacity)?\s+"
            r"(?:is\s+)?full\b|"
            r"\b(?:disk|filesystem|file system|volume)\s+"
            r"(?:usage|utilization)\s+(?:is\s+)?"
            r"(?:above|exceeds?|over|at least)\s+\d{1,3}(?:\.\d+)?\s*%|"
            r"\b(?:disk|filesystem|file system|volume)\s+"
            r"(?:usage|utilization)\s+"
            r"(?:(?:8\d|9\d|100)(?:\.\d+)?\s*%|threshold\b|critical\b|high\b)",
            re.IGNORECASE,
        ),
    ),
    "Memory Agent": (
        re.compile(
            r"\bOOMKilled\b|\bOutOfMemoryError\b|"
            r"\b(?:heap exhaustion|heap space|out of memory|"
            r"memory exhaustion|memory limit exceeded)\b",
            re.IGNORECASE,
        ),
    ),
    "Kubernetes Agent": (
        re.compile(
            r"\bCrashLoopBackOff\b|\bImagePullBackOff\b|\bErrImagePull\b|"
            r"\bcontainer exited with code \d+\b|"
            r"\b(?:back-off restarting failed container|failed to start container)\b|"
            r"\b(?:readiness|liveness|startup) probe failed\b|"
            r"\b(?:pod|container)\s+(?:lifecycle|startup|creation)\s+failure\b|"
            r"\bpod (?:is )?(?:pending|failed|evicted|terminated)\b|"
            r"\bfailed to schedule pod\b",
            re.IGNORECASE,
        ),
    ),
    "Security Agent": (
        re.compile(
            r"\b(?:SSL|TLS|x509) certificate expired\b|"
            r"\bcertificate expired\b|\bTLS handshake (?:failure|failed)\b|"
            r"\bcertificate (?:validation|verification) failed\b|"
            r"\bcertificate validation failure\b",
            re.IGNORECASE,
        ),
    ),
    "Network Agent": (
        re.compile(
            r"\bconnection refused\b|\b(?:network )?connection timed out\b|"
            r"\bnetwork timeout\b|\bconnectivity (?:failure|failed|issue)\b|"
            r"\bunable to connect\b|\bconnection reset by peer\b|"
            r"\bnetwork is unreachable\b|\bno route to host\b|"
            r"\b(?:i/o timeout|context deadline exceeded)\b",
            re.IGNORECASE,
        ),
    ),
    "CI/CD Agent": (
        re.compile(
            r"\b(?:tests?|test suite|pytest|unit tests?)\s+(?:have\s+)?failed\b|"
            r"\bfailed\s+(?:tests?|test suite|pytest|unit tests?)\b|"
            r"\b(?:build|compilation|compile)\s+(?:has\s+)?failed\b|"
            r"\bfailed\s+(?:to\s+)?(?:build|compile)\b|"
            r"\bDocker build (?:failed|failure)\b|\bimage build failed\b|"
            r"\b(?:deployment|deploy|rollout)\s+(?:has\s+)?failed\b|"
            r"\bfailed\s+(?:to\s+)?(?:deploy|roll out)\b|"
            r"\bdeployment failure\b|\bworkflow failed\b|"
            r"\bProcess completed with exit code [1-9]\d*\b",
            re.IGNORECASE,
        ),
    ),
}


class AgenticInvestigationService:
    def __init__(
        self,
        rca_generation_service: DefaultRcaGenerationService,
        *,
        max_attempts: int,
        evaluation_repository: EvaluationRepository | None = None,
    ) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be positive")
        self._rca_generation_service = rca_generation_service
        self._max_attempts = max_attempts
        self._evaluation_repository = evaluation_repository
        graph = StateGraph(InvestigationState)
        graph.add_node("supervisor", self._supervisor)
        graph.add_node("retriever", self._retrieve)
        graph.add_node("rca_agent", self._generate_rca)
        graph.add_node("validator", self._validate)
        graph.add_node("finalize", self._finalize)
        specialist_nodes = {
            "dns_agent": self._dns_agent,
            "storage_agent": self._storage_agent,
            "memory_agent": self._memory_agent,
            "kubernetes_agent": self._kubernetes_agent,
            "security_agent": self._security_agent,
            "network_agent": self._network_agent,
            "cicd_agent": self._cicd_agent,
        }
        for node_name, node_function in specialist_nodes.items():
            graph.add_node(node_name, node_function)
        graph.add_edge(START, "supervisor")
        graph.add_conditional_edges(
            "supervisor",
            self._next_handoff,
            {
                "retrieve": "retriever",
                "generate": "rca_agent",
                "validate": "validator",
                "fallback": "rca_agent",
                "finalize": "finalize",
                **{name: name for name, _ in _SPECIALISTS},
            },
        )
        for graph_node_name in ("retriever", "rca_agent", "validator", *specialist_nodes):
            graph.add_edge(graph_node_name, "supervisor")
        graph.add_edge("finalize", END)
        self._graph = graph.compile()

    async def investigate(
        self,
        command: GenerateRcaCommand,
    ) -> AgenticInvestigationResult:
        question = (command.question or "").strip()
        if not question:
            raise InvalidQueryError("RCA question must not be empty")

        initial_state: InvestigationState = {
            "incident_id": command.incident_id,
            "question": question,
            "retrieved_chunks": [],
            "detected_patterns": [],
            "participating_agents": [],
            "agent_findings": [],
            "routing_decision": "",
            "investigation_summary": "",
            "evidence": [],
            "root_cause": None,
            "impact": None,
            "consequence": None,
            "severity": "unknown",
            "recommendations": [],
            "preventive_actions": [],
            "validation_result": None,
            "agent_trace": [],
            "stage": "start",
            "handoff_target": "retrieve",
            "specialist_index": 0,
            "retrieval": None,
            "root_cause_candidates": (),
            "canonical_candidates": (),
            "draft": None,
            "raw_response": None,
            "validation_error": None,
            "validation_support": (),
            "validation_audit": [],
            "attempt": 0,
            "degraded": False,
            "report": None,
        }
        final_state = await self._graph.ainvoke(
            initial_state,
            config={"recursion_limit": self._max_attempts * 5 + 12},
        )
        report = final_state.get("report")
        if report is None:
            raise RuntimeError("Agentic investigation completed without an RCA report")

        failed_rules = tuple(
            f"{failure.category}:{failure.rule}"
            for attempt in report.validation_audit
            for failure in attempt.failed_rules
        )
        validation_result = AgenticValidationResult(
            passed=final_state.get("validation_result") is True,
            degraded=report.degraded,
            consistency_score=report.consistency_score,
            attempts=len(report.validation_audit),
            failed_rules=failed_rules,
        )
        result = AgenticInvestigationResult(
            report=report,
            agent_trace=tuple(final_state["agent_trace"]),
            validation_result=validation_result,
            participating_agents=tuple(final_state["participating_agents"]),
            agent_findings=tuple(final_state["agent_findings"]),
            detected_patterns=tuple(final_state["detected_patterns"]),
            routing_decision=final_state["routing_decision"],
            investigation_summary=final_state["investigation_summary"],
        )
        if self._evaluation_repository is not None:
            await self._evaluation_repository.record_investigation(
                report_id=result.report.report_id,
                incident_id=result.report.incident_id,
                participating_agents=result.participating_agents,
                agent_trace=result.agent_trace,
                routing_decision=result.routing_decision,
                created_at=result.report.generated_at,
            )
        return result

    def _supervisor(self, state: InvestigationState) -> dict[str, object]:
        stage = state["stage"]
        if stage == "start":
            initial_handoff: InvestigationHandoff = "retrieve"
            return {
                "handoff_target": initial_handoff,
                "agent_trace": ["Supervisor started"],
            }
        elif stage == "retrieved":
            return self._plan_routing(state)
        elif stage == "specialist_completed":
            selected = [
                node
                for node, agent in _SPECIALISTS
                if agent in state["participating_agents"]
            ]
            index = state["specialist_index"]
            handoff = (
                selected[index] if index < len(selected) else "generate"
            )
        elif stage == "analyzed":
            handoff = "generate"
            # Kept for state compatibility with previously captured graph state.
        elif stage == "generated":
            handoff = "validate"
        elif stage == "rejected":
            if state["attempt"] < self._max_attempts:
                handoff = "generate"
            else:
                handoff = "fallback"
        elif stage == "validated":
            handoff = "finalize"
        else:
            raise RuntimeError(f"Supervisor received unexpected investigation stage: {stage}")
        return {"handoff_target": handoff}

    @staticmethod
    def _next_handoff(state: InvestigationState) -> InvestigationHandoff:
        return state["handoff_target"]

    async def _retrieve(self, state: InvestigationState) -> dict[str, object]:
        command = GenerateRcaCommand(
            incident_id=state["incident_id"],
            question=state["question"],
        )
        retrieval = await self._rca_generation_service.retrieve_for_investigation(command)
        count = len(retrieval.sources)
        unit = "chunk" if count == 1 else "chunks"
        return {
            "retrieval": retrieval,
            "retrieved_chunks": list(retrieval.sources),
            "stage": "retrieved",
            "agent_trace": [f"Retriever found {count} {unit}"],
        }

    def _plan_routing(self, state: InvestigationState) -> dict[str, object]:
        retrieval = self._require_retrieval(state)
        root_candidates, canonical_candidates = (
            self._rca_generation_service.classify_retrieval(retrieval)
        )
        patterns = self._detected_patterns(root_candidates, canonical_candidates)
        findings_by_agent = {
            agent: self._find_agent_findings(agent, retrieval.sources)
            for _, agent in _SPECIALISTS
        }
        selected = [
            (node, agent)
            for node, agent in _SPECIALISTS
            if findings_by_agent[agent]
        ]
        specialist_names = [agent for _, agent in selected]
        routing_decision = (
            "Selected specialists: " + ", ".join(specialist_names) + "."
            if specialist_names
            else "No listed specialist patterns matched; proceeding to RCA."
        )
        if patterns:
            routing_decision += " Detected patterns: " + ", ".join(patterns) + "."
        trace = (
            "Supervisor selected: " + ", ".join(specialist_names)
            if specialist_names
            else "Supervisor selected no specialist agents"
        )
        impact = next(
            (
                item.canonical_claim
                for item in canonical_candidates
                if item.category == "impact"
            ),
            None,
        )
        consequence = next(
            (
                item.canonical_claim
                for item in canonical_candidates
                if item.category == "consequence"
            ),
            None,
        )
        return {
            "root_cause_candidates": root_candidates,
            "canonical_candidates": canonical_candidates,
            "detected_patterns": patterns,
            "root_cause": root_candidates[0].root_cause if root_candidates else None,
            "impact": impact,
            "consequence": consequence,
            "stage": "analyzed",
            "participating_agents": [
                "Supervisor Agent",
                "Retriever Agent",
                *specialist_names,
                "RCA Agent",
                "Validator Agent",
            ],
            "routing_decision": routing_decision,
            "handoff_target": selected[0][0] if selected else "generate",
            "specialist_index": 0,
            "agent_trace": [trace],
        }

    def _dns_agent(self, state: InvestigationState) -> dict[str, object]:
        return self._run_specialist(state, "DNS Agent")

    def _storage_agent(self, state: InvestigationState) -> dict[str, object]:
        return self._run_specialist(state, "Storage Agent")

    def _memory_agent(self, state: InvestigationState) -> dict[str, object]:
        return self._run_specialist(state, "Memory Agent")

    def _kubernetes_agent(self, state: InvestigationState) -> dict[str, object]:
        return self._run_specialist(state, "Kubernetes Agent")

    def _security_agent(self, state: InvestigationState) -> dict[str, object]:
        return self._run_specialist(state, "Security Agent")

    def _network_agent(self, state: InvestigationState) -> dict[str, object]:
        return self._run_specialist(state, "Network Agent")

    def _cicd_agent(self, state: InvestigationState) -> dict[str, object]:
        return self._run_specialist(state, "CI/CD Agent")

    def _run_specialist(
        self,
        state: InvestigationState,
        agent: str,
    ) -> dict[str, object]:
        retrieval = self._require_retrieval(state)
        findings = self._find_agent_findings(agent, retrieval.sources)
        if not findings:
            raise RuntimeError(f"{agent} was routed without matching retrieved evidence")
        rendered_findings = ", ".join(
            f"{finding.finding} [{finding.source_id}]" for finding in findings
        )
        return {
            "agent_findings": findings,
            "stage": "specialist_completed",
            "specialist_index": state["specialist_index"] + 1,
            "agent_trace": [f"{agent} completed: {rendered_findings}"],
        }

    @staticmethod
    def _find_agent_findings(
        agent: str,
        sources: tuple[EvidenceReference, ...],
    ) -> list[AgentFinding]:
        findings: list[AgentFinding] = []
        seen: set[tuple[str, str]] = set()
        for source in sources:
            for pattern in _SPECIALIST_PATTERNS[agent]:
                for match in pattern.finditer(source.excerpt):
                    key = (source.chunk_id, match.group(0).casefold())
                    if key in seen:
                        continue
                    seen.add(key)
                    findings.append(
                        AgentFinding(
                            agent=agent,
                            finding=f"Matched retrieved evidence: {match.group(0)}",
                            source_id=source.chunk_id,
                        )
                    )
        return findings

    async def _generate_rca(self, state: InvestigationState) -> dict[str, object]:
        retrieval = self._require_retrieval(state)
        root_candidates = state["root_cause_candidates"]
        canonical_candidates = state["canonical_candidates"]

        if state["handoff_target"] == "fallback":
            draft = self._rca_generation_service.build_degraded_content(retrieval)
            return self._draft_update(
                draft,
                raw_response=None,
                stage="generated",
                degraded=True,
                agent_trace=["RCA Agent prepared the existing degraded fallback"],
            )

        if not retrieval.sources:
            draft = self._rca_generation_service.build_without_evidence()
            return self._draft_update(
                draft,
                raw_response=None,
                stage="generated",
                degraded=False,
                agent_trace=["RCA Agent prepared the conservative no-evidence result"],
            )

        attempt = state["attempt"] + 1
        raw_response: str | None = None
        validation_error = state["validation_error"]
        try:
            raw_response = await self._rca_generation_service.request_rca_draft(
                state["question"],
                retrieval,
                root_candidates,
                canonical_candidates,
                correction=(
                    self._rca_generation_service.validation_correction(
                        validation_error
                    )
                    if validation_error
                    else None
                ),
            )
            draft = self._rca_generation_service.parse_and_enrich_draft(
                raw_response,
                retrieval,
                root_candidates,
                incident_id=state["incident_id"],
            )
        except (
            RcaValidationError,
            ServiceUnavailableError,
            TimeoutError,
            UpstreamTimeoutError,
            ValidationError,
        ) as exc:
            return self._record_generation_failure(
                state,
                exc,
                attempt=attempt,
                raw_response=raw_response,
            )

        return self._draft_update(
            draft,
            raw_response=raw_response,
            stage="generated",
            degraded=False,
            attempt=attempt,
            agent_trace=["RCA Agent generated a draft"],
        )

    def _validate(self, state: InvestigationState) -> dict[str, object]:
        retrieval = self._require_retrieval(state)
        draft = state["draft"]
        if draft is None:
            raise RuntimeError("Validator Agent received no RCA draft")
        attempt = max(state["attempt"], 1)
        try:
            support = self._rca_generation_service.validate_draft(
                draft,
                retrieval,
                root_cause_candidates=state["root_cause_candidates"],
                require_completeness=not state["degraded"],
            )
        except RcaValidationError as exc:
            if state["degraded"]:
                raise
            audit_attempt = RcaValidationAttempt(
                attempt=attempt,
                generated_rca=state["raw_response"],
                failed_rules=(
                    RcaValidationFailure(
                        category=exc.category,
                        rule=exc.rule,
                        reason=str(exc),
                    ),
                ),
                rejection_reason=str(exc),
                support_details=exc.support_details,
            )
            return {
                "stage": "rejected",
                "validation_result": False,
                "validation_error": str(exc),
                "validation_audit": [*state["validation_audit"], audit_attempt],
                "agent_trace": [f"Validator rejected attempt {attempt}: {exc.rule}"],
            }

        if state["degraded"] or not retrieval.sources:
            return {
                "stage": "validated",
                "validation_result": True,
                "validation_error": None,
                "validation_support": support,
                "agent_trace": [
                    "Validator accepted the existing degraded fallback"
                    if state["degraded"]
                    else "Validator passed the conservative no-evidence result"
                ],
            }

        validated_draft = self._rca_generation_service.finalize_validated_draft(draft)
        audit_attempt = RcaValidationAttempt(
            attempt=attempt,
            generated_rca=state["raw_response"],
            failed_rules=(),
            rejection_reason="",
            support_details=support,
        )
        return {
            "stage": "validated",
            "draft": validated_draft,
            "validation_result": True,
            "validation_error": None,
            "validation_support": support,
            "validation_audit": [*state["validation_audit"], audit_attempt],
            "agent_trace": ["Validator passed"],
        }

    async def _finalize(self, state: InvestigationState) -> dict[str, object]:
        if state["validation_result"] is not True:
            raise RuntimeError("Cannot finalize an investigation that did not pass validation")
        retrieval = self._require_retrieval(state)
        draft = state["draft"]
        if draft is None:
            raise RuntimeError("Cannot finalize an investigation without RCA content")
        command = GenerateRcaCommand(
            incident_id=state["incident_id"],
            question=state["question"],
        )
        report = await self._rca_generation_service.finalize_report(
            command,
            retrieval,
            state["root_cause_candidates"],
            draft,
            tuple(state["validation_audit"]),
            degraded=state["degraded"],
        )
        logger.info(
            "agentic_investigation_finalized",
            extra={
                "event_fields": {
                    "incident_id": str(report.incident_id),
                    "report_id": str(report.report_id),
                    "trace_length": len(state["agent_trace"]) + 1,
                    "degraded": report.degraded,
                }
            },
        )
        selected_specialists = ", ".join(
            agent
            for _, agent in _SPECIALISTS
            if agent in state["participating_agents"]
        ) or "none"
        return {
            "report": report,
            "stage": "finalized",
            "investigation_summary": (
                f"RCA root cause: "
                f"{report.root_cause or 'not established from retrieved evidence'}. "
                f"Selected specialists: {selected_specialists}."
            ),
            "agent_trace": ["Supervisor finalized the investigation"],
        }

    def _record_generation_failure(
        self,
        state: InvestigationState,
        error: Exception,
        *,
        attempt: int,
        raw_response: str | None,
    ) -> dict[str, object]:
        failures: tuple[RcaValidationFailure, ...]
        if isinstance(error, RcaValidationError):
            failures = (
                RcaValidationFailure(
                    category=error.category,
                    rule=error.rule,
                    reason=str(error),
                ),
            )
        elif isinstance(error, ValidationError):
            failures = tuple(
                RcaValidationFailure(
                    category="schema_validation",
                    rule=f"schema.{'.'.join(str(part) for part in item['loc'])}",
                    reason=item["msg"],
                )
                for item in error.errors(include_input=False)
            )
        else:
            failures = (
                RcaValidationFailure(
                    category="generation_failure",
                    rule="generation.retryable_failure",
                    reason=str(error),
                ),
            )
        audit_attempt = RcaValidationAttempt(
            attempt=attempt,
            generated_rca=raw_response,
            failed_rules=failures,
            rejection_reason=str(error),
            support_details=(
                error.support_details if isinstance(error, RcaValidationError) else ()
            ),
        )
        logger.warning(
            "agentic_investigation_attempt_failed",
            extra={
                "event_fields": {
                    "incident_id": str(state["incident_id"]),
                    "attempt": attempt,
                    "error_type": type(error).__name__,
                    "failed_rules": [item.rule for item in failures],
                }
            },
        )
        return {
            "stage": "rejected",
            "attempt": attempt,
            "validation_result": False,
            "validation_error": str(error),
            "validation_audit": [*state["validation_audit"], audit_attempt],
            "agent_trace": [f"RCA Agent attempt {attempt} failed; handoff to Supervisor"],
        }

    @staticmethod
    def _draft_update(
        draft: RcaGeneratedContent,
        *,
        raw_response: str | None,
        stage: Literal["generated"],
        degraded: bool,
        agent_trace: list[str],
        attempt: int | None = None,
    ) -> dict[str, object]:
        consequence = next(
            (item.claim for item in draft.evidence if item.category == "consequence"),
            None,
        )
        update: dict[str, object] = {
            "draft": draft,
            "raw_response": raw_response,
            "evidence": list(draft.evidence),
            "root_cause": draft.root_cause,
            "impact": draft.impact,
            "consequence": consequence,
            "severity": draft.severity,
            "recommendations": list(draft.recommendations),
            "preventive_actions": list(draft.preventive_actions),
            "stage": stage,
            "degraded": degraded,
            "validation_result": None,
            "validation_error": None,
            "agent_trace": agent_trace,
        }
        if attempt is not None:
            update["attempt"] = attempt
        return update

    @staticmethod
    def _detected_patterns(
        root_candidates: tuple[RootCauseCandidate, ...],
        canonical_candidates: tuple[CanonicalEvidenceCandidate, ...],
    ) -> list[str]:
        patterns = [candidate.root_cause for candidate in root_candidates]
        patterns.extend(
            f"{candidate.category}: {candidate.canonical_claim}"
            for candidate in canonical_candidates
        )
        return list(dict.fromkeys(patterns))

    @staticmethod
    def _require_retrieval(state: InvestigationState) -> RagSearchResult:
        retrieval = state.get("retrieval")
        if retrieval is None:
            raise RuntimeError("Investigation stage requires retrieved evidence")
        return retrieval
