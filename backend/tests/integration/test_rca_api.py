import json
from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from backend.app.application.container import ServiceContainer
from backend.app.application.dto.rag import RagSearchResult, RetrievalQuery
from backend.app.application.services.incidents import DefaultIncidentService
from backend.app.application.services.rca_generation import DefaultRcaGenerationService
from backend.app.core.config import Settings
from backend.app.domain.entities.incident import Incident
from backend.app.domain.entities.rca_report import RcaReport
from backend.app.domain.value_objects.evidence import EvidenceReference
from backend.app.domain.value_objects.page import Page
from backend.app.domain.value_objects.statuses import IncidentSeverity, IncidentStatus
from backend.app.infrastructure.clients.ollama.chat_client import OllamaChatClient
from backend.app.main import create_app
from backend.tests.fakes import InMemoryIncidentRepository

pytestmark = pytest.mark.anyio


class FakeRagService:
    def __init__(self, source: EvidenceReference) -> None:
        self.source = source

    async def search(self, query: RetrievalQuery) -> RagSearchResult:
        assert query.incident_id is not None
        return RagSearchResult(
            query=query.query,
            context=f"[Source 1: {self.source.source_file}, lines 4-6]\n{self.source.excerpt}",
            sources=(self.source,),
        )

    async def retrieve(self, query: RetrievalQuery) -> Sequence[EvidenceReference]:
        return (await self.search(query)).sources


@pytest.mark.parametrize(
    (
        "excerpt",
        "root_cause",
        "impact",
        "impact_claim",
        "consequence",
        "generated_severity",
        "include_severity_evidence",
    ),
    [
        (
            "DNS lookup failed. Hostname not resolved. Database connection failed. "
            "Requests failed. Severity P2.",
            "DNS Resolution Failure",
            "Database connection failed",
            "Database connection failed",
            "Service unavailable",
            "P2",
            True,
        ),
        (
            "No space left on device. Failed to write transaction log. "
            "Requests failed. Severity P2.",
            "Disk Capacity Exhaustion",
            "Database unavailable",
            "Database unavailable",
            None,
            "P2",
            True,
        ),
        (
            "Image not found in registry. ImagePullBackOff. Requests failed. Severity P2.",
            "Container Image Unavailable in Registry",
            "Deployment unavailable",
            "Deployment unavailable",
            "Deployment blocked",
            "P2",
            True,
        ),
        (
            "CrashLoopBackOff. Requests failed. Severity P2.",
            "Container Crash Loop",
            "Application unavailable",
            "Application unavailable",
            "Service disruption",
            "P2",
            True,
        ),
        (
            "OOMKilled. Requests failed. Severity P2.",
            "Memory Exhaustion",
            "Service degradation",
            "Service degradation",
            "Pod restart",
            "P2",
            True,
        ),
        (
            "DNS lookup failed. Database connection failed.",
            "DNS Resolution Failure",
            "Database connection failed",
            "Database connection failed",
            None,
            "unknown",
            False,
        ),
        (
            "No space left on device. Failed to write transaction log.",
            "Disk Capacity Exhaustion",
            "Database unavailable",
            "Database unavailable",
            None,
            "unknown",
            False,
        ),
        (
            "Image not found in registry. Image pull failure.",
            "Container Image Unavailable in Registry",
            "Deployment unavailable",
            "Deployment unavailable",
            None,
            "unknown",
            False,
        ),
        (
            "ERROR SSL certificate expired. ERROR TLS handshake failed. "
            "ERROR Client connection rejected.",
            "Expired SSL Certificate",
            "Secure connections unavailable",
            "Secure connections unavailable",
            "Client connection rejected",
            "unknown",
            False,
        ),
        (
            "CPU Usage 95%. Request timeout. High response latency.",
            "CPU Resource Saturation",
            "Service degradation",
            "High response latency",
            "User experience degradation",
            "unknown",
            False,
        ),
        (
            "CrashLoopBackOff. Container exited with code 1. "
            "Missing environment variable.",
            "Container Crash Loop",
            "Application unavailable",
            "Container exited with code 1",
            "Repeated container restart",
            "unknown",
            False,
        ),
    ],
)
async def test_rca_endpoint_validates_classifier_backed_canonical_outcomes(
    excerpt: str,
    root_cause: str,
    impact: str,
    impact_claim: str,
    consequence: str | None,
    generated_severity: str,
    include_severity_evidence: bool,
) -> None:
    incident_id = uuid4()
    source = EvidenceReference(
        evidence_id=uuid4(),
        document_id=uuid4(),
        chunk_id=str(uuid4()),
        title="payments.log",
        source_uri=None,
        excerpt=excerpt,
        source_file="payments.log",
        start_line=4,
        end_line=6,
    )
    generated_evidence: list[dict[str, object]] = [
        {
            "category": "root_cause",
            "claim": {
                "Expired SSL Certificate": "SSL certificate expired",
                "CPU Resource Saturation": "CPU Usage 95%",
                "Container Crash Loop": "CrashLoopBackOff",
            }.get(root_cause, root_cause),
            "source_ids": [source.chunk_id],
        },
        {
            "category": "impact",
            "claim": impact_claim,
            "source_ids": [source.chunk_id],
        },
    ]
    if root_cause == "Expired SSL Certificate":
        generated_evidence.append(
            {
                "category": "symptom",
                "claim": "TLS handshake failed",
                "source_ids": [source.chunk_id],
            }
        )
    if consequence is not None:
        generated_evidence.append(
            {
                "category": "consequence",
                "claim": consequence,
                "source_ids": [source.chunk_id],
            }
        )
    if include_severity_evidence:
        generated_evidence.append(
            {
                "category": "severity",
                "claim": "Severity P2.",
                "source_ids": [source.chunk_id],
            }
        )
    chat_requests: list[dict[str, object]] = []

    def handle_request(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "llama3.1:latest"}]})
        payload = json.loads(request.content)
        chat_requests.append(payload)
        return httpx.Response(
            200,
            json={
                "model": "llama3.1:latest",
                "message": {
                    "role": "assistant",
                    "content": json.dumps(
                        {
                            "severity": generated_severity,
                            "root_cause": root_cause,
                            "evidence": generated_evidence,
                            "impact": impact,
                            "recommendations": ["Review pool saturation."],
                            "preventive_actions": ["Alert on pool exhaustion."],
                            "confidence_score": 0.82,
                            "limitations": [],
                        }
                    ),
                },
                "done": True,
            },
        )

    async with httpx.AsyncClient(
        base_url="http://ollama",
        transport=httpx.MockTransport(handle_request),
    ) as http_client:
        chat_client = OllamaChatClient(http_client, "llama3.1")
        rag_service = FakeRagService(source)
        rca_service = DefaultRcaGenerationService(
            rag_service,
            chat_client,
            timeout_seconds=2,
            max_attempts=1,
            retry_backoff_seconds=0,
        )
        settings = Settings(
            _env_file=None,  # type: ignore[call-arg]
            environment="test",
            allowed_hosts=["testserver"],
        )
        incident_repository = InMemoryIncidentRepository()
        await incident_repository.create(
            Incident(
                incident_id=incident_id,
                incident_number="INC-1001",
                title="Database failure",
                severity=IncidentSeverity.P2,
                status=IncidentStatus.OPEN,
                detected_at=datetime.now(UTC),
            )
        )
        app: FastAPI = create_app(
            settings,
            ServiceContainer(
                incidents=DefaultIncidentService(incident_repository),
                rag=rag_service,
                rca=rca_service,
                ollama_chat_health=chat_client,
            ),
        )
        assert await chat_client.is_healthy() is True
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as api_client:
            response = await api_client.post(
                f"/api/v1/incidents/{incident_id}/rca",
                json={"question": "Why did production fail?"},
            )

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {
        "incident_id",
        "severity",
        "root_cause",
        "evidence",
        "impact",
        "recommendations",
        "preventive_actions",
        "confidence_score",
        "limitations",
        "sources",
        "consistency_score",
        "degraded",
        "validation_audit",
    }
    assert body["incident_id"] == str(incident_id)
    assert body["severity"] == "P2"
    assert body["root_cause"] == root_cause
    assert body["impact"] == impact
    assert body["evidence"][0]["category"] == "root_cause"
    assert body["evidence"][0]["source_ids"] == [source.chunk_id]
    assert body["sources"][0]["chunk_id"] == source.chunk_id
    assert body["sources"][0]["start_line"] == 4
    assert body["consistency_score"] == 100
    assert body["degraded"] is False
    assert len(body["validation_audit"]) == 1
    support_types = {
        detail["support_type"]
        for detail in body["validation_audit"][0]["support_details"]
    }
    if generated_evidence[0]["claim"] == root_cause:
        assert "canonical_root_cause" in support_types
    else:
        assert any(
            detail["category"] == "root_cause"
            and detail["support_type"] == "exact_quote"
            for detail in body["validation_audit"][0]["support_details"]
        )
    expected_actions = {
        "Expired SSL Certificate": (
            "Check the expired SSL certificate and renew it with the approved issuer.",
            "Monitor certificate expiration and alert before renewal is due.",
        ),
        "CPU Resource Saturation": (
            "Inspect CPU-intensive workloads and investigate their hot paths.",
            "Monitor CPU utilization and throttling by workload.",
        ),
        "Container Crash Loop": (
            "Inspect previous container logs, exit codes, and termination reasons.",
            "Alert on repeated restarts and CrashLoopBackOff status.",
        ),
    }.get(root_cause)
    if expected_actions is not None:
        assert body["recommendations"][0] == expected_actions[0]
        assert body["preventive_actions"][0] == expected_actions[1]
    if root_cause == "Expired SSL Certificate":
        assert any(
            evidence["category"] == "symptom"
            and evidence["claim"] == "TLS handshake failed"
            for evidence in body["evidence"]
        )
    if consequence is not None and consequence not in excerpt:
        assert "canonical_consequence" in support_types
    if impact not in excerpt:
        assert "canonical_impact" in support_types
    for detail in body["validation_audit"][0]["support_details"]:
        if detail["support_type"].startswith("canonical_"):
            assert detail["source_id"] == source.chunk_id
            assert detail["source_quote"] in source.excerpt
            assert detail["validated_claim"]
    assert len(chat_requests) == 1
    assert isinstance(chat_requests[0]["format"], dict)
    assert chat_requests[0]["stream"] is False


async def test_rca_endpoint_persists_degraded_report_after_retry_exhaustion() -> None:
    incident_id = uuid4()
    source = EvidenceReference(
        evidence_id=uuid4(),
        document_id=uuid4(),
        chunk_id=str(uuid4()),
        title="payments.log",
        source_uri=None,
        excerpt=(
            "Connection pool exhausted. Database connection timed out. "
            "Service unavailable. Requests failed. Severity P2."
        ),
        source_file="payments.log",
        start_line=4,
        end_line=7,
    )
    invalid_output = json.dumps(
        {
            "severity": "P2",
            "root_cause": "The connection pool was exhausted.",
            "evidence": [
                {
                    "category": "root_cause",
                    "claim": "Connection pool exhausted.",
                    "source_ids": [source.chunk_id],
                },
                {
                    "category": "symptom",
                    "claim": "Database connection timed out.",
                    "source_ids": [source.chunk_id],
                },
                {
                    "category": "impact",
                    "claim": "Service unavailable.",
                    "source_ids": [source.chunk_id],
                },
                {
                    "category": "severity",
                    "claim": "Severity P2.",
                    "source_ids": [source.chunk_id],
                },
            ],
            "impact": "The service was unavailable.",
            "recommendations": [],
            "preventive_actions": [],
            "confidence_score": 0.82,
            "limitations": ["Unable to determine root cause from the evidence."],
        }
    )

    class StaticChatGenerator:
        model_name = "test-model"

        async def generate_json(
            self,
            *,
            system_prompt: str,
            user_prompt: str,
            response_schema: dict[str, object],
        ) -> str:
            del system_prompt, user_prompt, response_schema
            return invalid_output

    class SaveSpy:
        def __init__(self) -> None:
            self.saved: list[RcaReport] = []

        async def save(self, report: RcaReport) -> RcaReport:
            self.saved.append(report)
            return report

        async def get_by_id(self, report_id: UUID) -> RcaReport | None:
            del report_id
            return None

        async def list_reports(
            self,
            *,
            incident_id: UUID | None,
            limit: int,
            cursor: str | None,
        ) -> Page[RcaReport]:
            del incident_id, limit, cursor
            return Page(items=())

        async def list_by_incident(
            self,
            incident_id: UUID,
            *,
            limit: int,
            cursor: str | None,
        ) -> Page[RcaReport]:
            del incident_id, limit, cursor
            return Page(items=())

    repository = SaveSpy()
    rca_service = DefaultRcaGenerationService(
        FakeRagService(source),
        StaticChatGenerator(),
        timeout_seconds=2,
        max_attempts=1,
        retry_backoff_seconds=0,
        report_repository=repository,
    )
    incident_repository = InMemoryIncidentRepository()
    await incident_repository.create(
        Incident(
            incident_id=incident_id,
            incident_number="INC-1002",
            title="Database failure",
            severity=IncidentSeverity.P2,
            status=IncidentStatus.OPEN,
            detected_at=datetime.now(UTC),
        )
    )
    app: FastAPI = create_app(
        Settings(_env_file=None, environment="test", allowed_hosts=["testserver"]),  # type: ignore[call-arg]
        ServiceContainer(
            incidents=DefaultIncidentService(incident_repository),
            rag=FakeRagService(source),
            rca=rca_service,
        ),
    )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as api_client:
        response = await api_client.post(
            f"/api/v1/incidents/{incident_id}/rca",
            json={"question": "Why did production fail?"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["degraded"] is True
    assert body["consistency_score"] >= 90
    assert any("deterministic fallback" in item for item in body["limitations"])
    assert len(repository.saved) == 1
