import json
from uuid import uuid4

import pytest

from backend.app.application.dto.rag import RagSearchResult, RetrievalQuery
from backend.app.application.dto.rca import GenerateRcaCommand
from backend.app.application.services.agentic_investigation import (
    AgenticInvestigationService,
)
from backend.app.application.services.rca_generation import DefaultRcaGenerationService
from backend.app.domain.value_objects.evidence import EvidenceReference


class FakeRagService:
    def __init__(self, source: EvidenceReference | None) -> None:
        self.source = source
        self.queries: list[RetrievalQuery] = []

    async def search(self, query: RetrievalQuery) -> RagSearchResult:
        self.queries.append(query)
        sources = (self.source,) if self.source is not None else ()
        return RagSearchResult(
            query=query.query,
            context=(
                f"[Source 1: {self.source.source_file}]\n{self.source.excerpt}"
                if self.source is not None
                else ""
            ),
            sources=sources,
        )

    async def retrieve(self, query: RetrievalQuery) -> tuple[EvidenceReference, ...]:
        return (await self.search(query)).sources


class FakeChatGenerator:
    model_name = "llama3.1"

    def __init__(self, responses: list[str | Exception]) -> None:
        self.responses = responses
        self.prompts: list[str] = []

    async def generate_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: dict[str, object],
    ) -> str:
        assert "Use only the supplied retrieved evidence" in system_prompt
        assert response_schema
        self.prompts.append(user_prompt)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def _source(excerpt: str) -> EvidenceReference:
    return EvidenceReference(
        evidence_id=uuid4(),
        document_id=uuid4(),
        chunk_id=str(uuid4()),
        title="incident.log",
        source_uri=None,
        excerpt=excerpt,
        source_file="incident.log",
        start_line=1,
        end_line=3,
    )


def _response(
    source_id: str,
    *,
    root_cause: str,
    impact: str,
    consequence: str | None,
    symptom: str,
) -> str:
    evidence = [
        {
            "category": "root_cause",
            "claim": root_cause,
            "source_ids": [source_id],
        },
        {
            "category": "symptom",
            "claim": symptom,
            "source_ids": [source_id],
        },
        {
            "category": "impact",
            "claim": impact,
            "source_ids": [source_id],
        },
        {
            "category": "severity",
            "claim": "Severity P2.",
            "source_ids": [source_id],
        },
    ]
    if consequence is not None:
        evidence.append(
            {
                "category": "consequence",
                "claim": consequence,
                "source_ids": [source_id],
            }
        )
    return json.dumps(
        {
            "severity": "P2",
            "root_cause": root_cause,
            "evidence": evidence,
            "impact": impact,
            "recommendations": ["Inspect the affected component and verify its health."],
            "preventive_actions": [
                "Monitor the failure signal and alert before service impact."
            ],
            "confidence_score": 0.82,
            "limitations": [],
        }
    )


@pytest.mark.parametrize(
    ("excerpt", "root_cause", "impact", "consequence", "symptom"),
    [
        (
            "DNS lookup failed. Hostname not resolved. Database connection failed. "
            "Requests failed. Severity P2.",
            "DNS Resolution Failure",
            "Database connection failed",
            "Requests failed.",
            "DNS lookup failed.",
        ),
        (
            "No space left on device. Failed to write transaction log. "
            "Requests failed. Severity P2.",
            "Disk Capacity Exhaustion",
            "Database unavailable",
            None,
            "No space left on device.",
        ),
        (
            "Image not found in registry. ImagePullBackOff. Requests failed. Severity P2.",
            "Container Image Unavailable in Registry",
            "Deployment unavailable",
            "Deployment blocked",
            "ImagePullBackOff.",
        ),
    ],
)
@pytest.mark.anyio
async def test_agentic_graph_runs_rca_pipeline_and_traces_handoffs(
    excerpt: str,
    root_cause: str,
    impact: str,
    consequence: str | None,
    symptom: str,
) -> None:
    source = _source(excerpt)
    rag = FakeRagService(source)
    chat = FakeChatGenerator(
        [
            _response(
                source.chunk_id,
                root_cause=root_cause,
                impact=impact,
                consequence=consequence,
                symptom=symptom,
            )
        ]
    )
    rca_generation = DefaultRcaGenerationService(
        rag,
        chat,
        timeout_seconds=1,
        max_attempts=2,
        retry_backoff_seconds=0,
    )
    service = AgenticInvestigationService(rca_generation, max_attempts=2)
    incident_id = uuid4()

    result = await service.investigate(
        GenerateRcaCommand(incident_id=incident_id, question="Why did the incident occur?")
    )

    assert result.report.incident_id == incident_id
    assert result.report.root_cause == root_cause
    assert result.validation_result.passed is True
    assert result.validation_result.degraded is False
    assert result.validation_result.attempts == 1
    assert len(rag.queries) == 1
    assert len(chat.prompts) == 1
    assert result.agent_trace[0] == "Supervisor started"
    assert result.agent_trace[1] == "Retriever found 1 chunk"
    assert result.agent_trace[2].startswith("Supervisor selected: ")
    assert result.agent_trace[3].startswith(
        ("DNS Agent completed:", "Storage Agent completed:", "Kubernetes Agent completed:")
    )
    assert result.agent_trace[4] == "RCA Agent generated a draft"
    assert result.agent_trace[5] == "Validator passed"
    assert result.agent_trace[6] == "Supervisor finalized the investigation"


@pytest.mark.anyio
async def test_agentic_graph_retries_validator_rejection_with_supervisor_handoff() -> None:
    source = _source(
        "DNS lookup failed. Hostname not resolved. Database connection failed. "
        "Requests failed. Severity P2."
    )
    invalid_response = _response(
        source.chunk_id,
        root_cause="Memory exhaustion",
        impact="Database connection failed",
        consequence="Requests failed.",
        symptom="DNS lookup failed.",
    )
    valid_response = _response(
        source.chunk_id,
        root_cause="DNS Resolution Failure",
        impact="Database connection failed",
        consequence="Requests failed.",
        symptom="DNS lookup failed.",
    )
    rag = FakeRagService(source)
    chat = FakeChatGenerator([invalid_response, valid_response])
    rca_generation = DefaultRcaGenerationService(
        rag,
        chat,
        timeout_seconds=1,
        max_attempts=2,
        retry_backoff_seconds=0,
    )
    service = AgenticInvestigationService(rca_generation, max_attempts=2)

    result = await service.investigate(
        GenerateRcaCommand(incident_id=uuid4(), question="Why did DNS fail?")
    )

    assert result.report.degraded is False
    assert result.report.root_cause == "DNS Resolution Failure"
    assert "DNS Agent" in result.participating_agents
    assert result.validation_result.passed is True
    assert result.validation_result.attempts == 2
    assert [attempt.attempt for attempt in result.report.validation_audit] == [1, 2]
    assert "Validator rejected attempt 1" in result.agent_trace[5]
    assert result.agent_trace[7] == "Validator passed"
    assert "previous response failed" in chat.prompts[1]


@pytest.mark.anyio
async def test_agentic_graph_uses_existing_degraded_fallback_after_retry_limit() -> None:
    source = _source(
        "DNS lookup failed. Hostname not resolved. Database connection failed. "
        "Requests failed. Severity P2."
    )
    invalid_response = _response(
        source.chunk_id,
        root_cause="Memory exhaustion",
        impact="Database connection failed",
        consequence="Requests failed.",
        symptom="DNS lookup failed.",
    )
    rag = FakeRagService(source)
    chat = FakeChatGenerator([invalid_response])
    rca_generation = DefaultRcaGenerationService(
        rag,
        chat,
        timeout_seconds=1,
        max_attempts=1,
        retry_backoff_seconds=0,
    )
    service = AgenticInvestigationService(rca_generation, max_attempts=1)

    result = await service.investigate(
        GenerateRcaCommand(incident_id=uuid4(), question="Why did DNS fail?")
    )

    assert result.report.degraded is True
    assert result.validation_result.passed is True
    assert result.validation_result.attempts == 1
    assert result.report.root_cause
    assert result.agent_trace[-2] == "Validator accepted the existing degraded fallback"


@pytest.mark.anyio
async def test_agentic_graph_returns_conservative_result_without_retrieved_evidence() -> None:
    rag = FakeRagService(None)
    chat = FakeChatGenerator([])
    rca_generation = DefaultRcaGenerationService(
        rag,
        chat,
        timeout_seconds=1,
        max_attempts=1,
        retry_backoff_seconds=0,
    )
    service = AgenticInvestigationService(rca_generation, max_attempts=1)

    result = await service.investigate(
        GenerateRcaCommand(incident_id=uuid4(), question="Why did the incident occur?")
    )

    assert result.report.degraded is False
    assert result.report.evidence == ()
    assert result.validation_result.passed is True
    assert result.validation_result.attempts == 0
    assert chat.prompts == []
    assert result.agent_trace[1] == "Retriever found 0 chunks"
    assert result.agent_trace[-2] == "Validator passed the conservative no-evidence result"
    assert result.agent_findings == ()
    assert result.participating_agents == (
        "Supervisor Agent",
        "Retriever Agent",
        "RCA Agent",
        "Validator Agent",
    )


@pytest.mark.anyio
async def test_agentic_graph_falls_back_after_generation_timeout() -> None:
    source = _source(
        "DNS lookup failed. Hostname not resolved. Database connection failed. "
        "Requests failed. Severity P2."
    )
    rag = FakeRagService(source)
    chat = FakeChatGenerator([TimeoutError("model timed out")])
    rca_generation = DefaultRcaGenerationService(
        rag,
        chat,
        timeout_seconds=1,
        max_attempts=1,
        retry_backoff_seconds=0,
    )
    service = AgenticInvestigationService(rca_generation, max_attempts=1)

    result = await service.investigate(
        GenerateRcaCommand(incident_id=uuid4(), question="Why did DNS fail?")
    )

    assert result.report.degraded is True
    assert result.validation_result.passed is True
    assert result.report.validation_audit[0].failed_rules[0].rule == (
        "generation.retryable_failure"
    )
    assert any("RCA Agent attempt 1 failed" in item for item in result.agent_trace)


@pytest.mark.parametrize(
    ("excerpt", "root_cause", "specialist"),
    [
        (
            "DNS lookup failed. Service unavailable. Requests failed.",
            "DNS Resolution Failure",
            "DNS Agent",
        ),
        (
            "Disk usage exceeds 90%. No space left on device. "
            "Service unavailable. Requests failed.",
            "Disk Capacity Exhaustion",
            "Storage Agent",
        ),
        (
            "OOMKilled. Service unavailable. Requests failed.",
            "Memory Exhaustion",
            "Memory Agent",
        ),
        (
            "CrashLoopBackOff. Service unavailable. Requests failed.",
            "Container Crash Loop",
            "Kubernetes Agent",
        ),
        (
            "SSL certificate expired. Service unavailable. Requests failed.",
            "Expired SSL Certificate",
            "Security Agent",
        ),
        (
            "Connection refused. Service unavailable. Requests failed.",
            "Connection refused",
            "Network Agent",
        ),
        (
            "pytest test suite failed during the build.",
            "CI test suite failure",
            "CI/CD Agent",
        ),
        (
            "Docker build failed while creating the production image.",
            "Docker image build failure",
            "CI/CD Agent",
        ),
        (
            "Deployment failed during rollout.",
            "Deployment failure",
            "CI/CD Agent",
        ),
    ],
)
@pytest.mark.anyio
async def test_supervisor_routes_to_matching_specialist_agent(
    excerpt: str,
    root_cause: str,
    specialist: str,
) -> None:
    source = _source(excerpt)
    rag = FakeRagService(source)
    chat = FakeChatGenerator(
        [
            _response(
                source.chunk_id,
                root_cause=root_cause,
                impact="Service unavailable",
                consequence="Requests failed.",
                symptom=excerpt.split(".")[0] + ".",
            )
        ]
    )
    service = AgenticInvestigationService(
        DefaultRcaGenerationService(
            rag,
            chat,
            timeout_seconds=1,
            max_attempts=1,
            retry_backoff_seconds=0,
        ),
        max_attempts=1,
    )

    result = await service.investigate(
        GenerateRcaCommand(incident_id=uuid4(), question="Investigate the incident")
    )

    assert specialist in result.participating_agents
    assert result.agent_findings
    assert all(finding.agent == specialist for finding in result.agent_findings)
    assert all(finding.source_id == source.chunk_id for finding in result.agent_findings)
    assert specialist in result.routing_decision
    assert any(step.startswith(f"{specialist} completed:") for step in result.agent_trace)
    assert result.validation_result.passed is True


@pytest.mark.anyio
async def test_supervisor_routes_to_multiple_specialists_in_deterministic_order() -> None:
    class RecordingEvaluationRepository:
        def __init__(self) -> None:
            self.records: list[dict[str, object]] = []

        async def record_investigation(self, **record: object) -> None:
            self.records.append(record)

    source = _source(
        "DNS lookup failed. CrashLoopBackOff. Service unavailable. Requests failed."
    )
    chat = FakeChatGenerator(
        [
            _response(
                source.chunk_id,
                root_cause="DNS Resolution Failure",
                impact="Service unavailable",
                consequence="Requests failed.",
                symptom="DNS lookup failed.",
            )
        ]
    )
    evaluation_repository = RecordingEvaluationRepository()
    service = AgenticInvestigationService(
        DefaultRcaGenerationService(
            FakeRagService(source),
            chat,
            timeout_seconds=1,
            max_attempts=1,
            retry_backoff_seconds=0,
        ),
        max_attempts=1,
        evaluation_repository=evaluation_repository,
    )

    result = await service.investigate(
        GenerateRcaCommand(incident_id=uuid4(), question="Investigate the incident")
    )

    assert result.participating_agents == (
        "Supervisor Agent",
        "Retriever Agent",
        "DNS Agent",
        "Kubernetes Agent",
        "RCA Agent",
        "Validator Agent",
    )
    assert [finding.agent for finding in result.agent_findings] == [
        "DNS Agent",
        "Kubernetes Agent",
    ]
    completed_agents = [
        step.split(" completed:", 1)[0]
        for step in result.agent_trace
        if " completed:" in step
    ]
    assert completed_agents == [
        "DNS Agent",
        "Kubernetes Agent",
    ]
    assert result.validation_result.passed is True
    assert evaluation_repository.records[0]["report_id"] == result.report.report_id
    assert evaluation_repository.records[0]["participating_agents"] == (
        result.participating_agents
    )


@pytest.mark.anyio
async def test_supervisor_routes_cicd_agent_alongside_network_agent() -> None:
    source = _source(
        "Connection timed out. pytest tests failed. Service unavailable. "
        "Requests failed."
    )
    chat = FakeChatGenerator(
        [
            _response(
                source.chunk_id,
                root_cause="Test suite failure",
                impact="Service unavailable",
                consequence="Requests failed.",
                symptom="Connection timed out.",
            )
        ]
    )
    service = AgenticInvestigationService(
        DefaultRcaGenerationService(
            FakeRagService(source),
            chat,
            timeout_seconds=1,
            max_attempts=1,
            retry_backoff_seconds=0,
        ),
        max_attempts=1,
    )

    result = await service.investigate(
        GenerateRcaCommand(incident_id=uuid4(), question="Investigate the failed workflow")
    )

    assert result.participating_agents == (
        "Supervisor Agent",
        "Retriever Agent",
        "Network Agent",
        "CI/CD Agent",
        "RCA Agent",
        "Validator Agent",
    )
    assert [finding.agent for finding in result.agent_findings] == [
        "Network Agent",
        "CI/CD Agent",
    ]
