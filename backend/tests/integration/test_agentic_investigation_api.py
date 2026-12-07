from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.application.container import ServiceContainer
from backend.app.application.dto.incident import CreateIncidentCommand
from backend.app.application.dto.investigation import (
    AgentFinding,
    AgenticInvestigationResult,
    AgenticValidationResult,
)
from backend.app.application.dto.rca import GenerateRcaCommand
from backend.app.core.config import Settings
from backend.app.domain.entities.incident import Incident
from backend.app.domain.entities.rca_report import RcaReport
from backend.app.domain.value_objects.statuses import (
    IncidentSeverity,
    IncidentStatus,
    RcaReportStatus,
)
from backend.app.main import create_app

pytestmark = pytest.mark.anyio


class FakeIncidentService:
    def __init__(self) -> None:
        self.requested_ids: list[UUID] = []

    async def get_by_id(self, incident_id: UUID) -> Incident:
        self.requested_ids.append(incident_id)
        return Incident(
            incident_id=incident_id,
            incident_number="INC-AGENTIC-1",
            title="Agentic investigation test",
            severity=IncidentSeverity.P2,
            status=IncidentStatus.OPEN,
            detected_at=datetime.now(UTC),
        )

    async def create(self, command: CreateIncidentCommand) -> Incident:
        raise NotImplementedError

    async def list_incidents(self, *, limit: int) -> Sequence[Incident]:
        return ()


class FakeAgenticInvestigationService:
    def __init__(self) -> None:
        self.commands: list[GenerateRcaCommand] = []

    async def investigate(
        self,
        command: GenerateRcaCommand,
    ) -> AgenticInvestigationResult:
        self.commands.append(command)
        return AgenticInvestigationResult(
            report=RcaReport(
                report_id=uuid4(),
                incident_id=command.incident_id,
                status=RcaReportStatus.COMPLETED,
                version=1,
                generated_at=datetime.now(UTC),
                root_cause="DNS Resolution Failure",
                impact="Application requests failed",
                confidence=0.82,
                severity="P2",
                recommendations=("Check DNS configuration.",),
                consistency_score=90,
            ),
            agent_trace=(
                "Supervisor started",
                "Retriever found 1 chunk",
                "Supervisor selected: DNS Agent",
                "DNS Agent completed: Matched retrieved evidence: DNS lookup failed [chunk-1]",
                "RCA Agent generated a draft",
                "Validator passed",
                "Supervisor finalized the investigation",
            ),
            validation_result=AgenticValidationResult(
                passed=True,
                degraded=False,
                consistency_score=90,
                attempts=1,
                failed_rules=(),
            ),
            participating_agents=(
                "Supervisor Agent",
                "Retriever Agent",
                "DNS Agent",
                "RCA Agent",
                "Validator Agent",
            ),
            agent_findings=(
                AgentFinding(
                    agent="DNS Agent",
                    finding="Matched retrieved evidence: DNS lookup failed",
                    source_id="chunk-1",
                ),
            ),
            detected_patterns=("DNS Resolution Failure",),
            routing_decision="Selected specialists: DNS Agent.",
            investigation_summary=(
                "Investigation finalized with root cause: DNS Resolution Failure."
            ),
        )


async def test_agentic_investigation_endpoint_returns_rca_trace_and_validation() -> None:
    incidents = FakeIncidentService()
    investigation = FakeAgenticInvestigationService()
    app = create_app(
        Settings(allowed_hosts=["testserver"]),
        ServiceContainer(
            incidents=incidents,
            agentic_investigation=investigation,
        ),
    )
    incident_id = uuid4()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/v1/investigate-agentic",
            json={
                "incident_id": str(incident_id),
                "question": "Why did DNS resolution fail?",
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["rca"]["incident_id"] == str(incident_id)
    assert body["rca"]["root_cause"] == "DNS Resolution Failure"
    assert body["agent_trace"][0] == "Supervisor started"
    assert body["agent_trace"][-1] == "Supervisor finalized the investigation"
    assert body["validation_result"] == {
        "passed": True,
        "degraded": False,
        "consistency_score": 90,
        "attempts": 1,
        "failed_rules": [],
    }
    assert body["participating_agents"] == [
        "Supervisor Agent",
        "Retriever Agent",
        "DNS Agent",
        "RCA Agent",
        "Validator Agent",
    ]
    assert body["agent_findings"] == [
        {
            "agent": "DNS Agent",
            "finding": "Matched retrieved evidence: DNS lookup failed",
            "source_id": "chunk-1",
        }
    ]
    assert body["detected_patterns"] == ["DNS Resolution Failure"]
    assert body["routing_decision"] == "Selected specialists: DNS Agent."
    assert body["investigation_summary"].startswith("Investigation finalized")
    assert incidents.requested_ids == [incident_id]
    assert investigation.commands == [
        GenerateRcaCommand(
            incident_id=incident_id,
            question="Why did DNS resolution fail?",
        )
    ]
