from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.application.container import ServiceContainer
from backend.app.application.dto.review import ReviewRcaCommand
from backend.app.core.config import Settings
from backend.app.domain.entities.incident_review_feedback import (
    IncidentReviewFeedback,
    ReviewMetrics,
)
from backend.app.main import create_app

pytestmark = pytest.mark.anyio


class FakeRcaReviewService:
    def __init__(self) -> None:
        self.commands: list[ReviewRcaCommand] = []
        self.feedback: list[IncidentReviewFeedback] = []
        self.report_id = uuid4()
        self.incident_id = uuid4()

    async def review(self, command: ReviewRcaCommand) -> IncidentReviewFeedback:
        self.commands.append(command)
        flags = {
            "approved": (True, False, False),
            "rejected": (False, True, False),
            "modified": (False, False, True),
        }[command.review_status]
        feedback = IncidentReviewFeedback(
            id=uuid4(),
            incident_id=self.incident_id,
            report_id=command.report_id,
            review_status=command.review_status,
            approved=flags[0],
            rejected=flags[1],
            modified=flags[2],
            review_notes=command.review_notes,
            reviewed_at=datetime.now(UTC),
            modified_rca=command.optional_modified_rca,
        )
        self.feedback.append(feedback)
        return feedback

    async def list_history(
        self,
        report_id: UUID,
        *,
        limit: int,
    ) -> tuple[IncidentReviewFeedback, ...]:
        return tuple(
            item for item in self.feedback if item.report_id == report_id
        )[:limit]

    async def get_metrics(self) -> ReviewMetrics:
        return ReviewMetrics(4, 2, 1, 1)


async def test_review_endpoint_records_modify_action_and_history() -> None:
    review_service = FakeRcaReviewService()
    app = create_app(
        Settings(allowed_hosts=["testserver"]),
        ServiceContainer(rca_review=review_service),
    )
    report_id = uuid4()

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        response = await client.post(
            "/api/v1/review-rca",
            json={
                "report_id": str(report_id),
                "review_status": "modified",
                "review_notes": "Update the root cause wording.",
                "optional_modified_rca": {
                    "root_cause": "Reviewer-modified root cause",
                    "severity": "P2",
                    "consequences": ["Customer requests remained queued."],
                },
            },
        )
        history = await client.get(
            f"/api/v1/review-rca/history/{report_id}",
        )
        metrics = await client.get("/api/v1/review-rca/metrics")

    assert response.status_code == 201
    result = response.json()
    assert result["review_status"] == "modified"
    assert result["modified"] is True
    assert result["modified_rca"]["root_cause"] == "Reviewer-modified root cause"
    assert result["review_notes"] == "Update the root cause wording."
    assert review_service.commands[0].optional_modified_rca == {
        "root_cause": "Reviewer-modified root cause",
        "severity": "P2",
        "consequences": ["Customer requests remained queued."],
    }

    assert history.status_code == 200
    assert history.json()["report_id"] == str(report_id)
    assert len(history.json()["reviews"]) == 1

    assert metrics.status_code == 200
    assert metrics.json() == {
        "total_reviews": 4,
        "approved_count": 2,
        "rejected_count": 1,
        "modified_count": 1,
        "approval_rate": 0.5,
        "rejection_rate": 0.25,
        "modification_rate": 0.25,
    }


async def test_review_request_rejects_missing_or_misplaced_modified_content() -> None:
    app = create_app(
        Settings(allowed_hosts=["testserver"]),
        ServiceContainer(rca_review=FakeRcaReviewService()),
    )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as client:
        missing_modified = await client.post(
            "/api/v1/review-rca",
            json={
                "report_id": str(uuid4()),
                "review_status": "modified",
                "review_notes": "",
            },
        )
        unexpected_modified = await client.post(
            "/api/v1/review-rca",
            json={
                "report_id": str(uuid4()),
                "review_status": "approved",
                "review_notes": "",
                "optional_modified_rca": {"root_cause": "Unexpected"},
            },
        )

    assert missing_modified.status_code == 422
    assert unexpected_modified.status_code == 422
