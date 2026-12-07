from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest

from backend.app.domain.entities.incident_review_feedback import (
    IncidentReviewFeedback,
    ReviewMetrics,
)
from backend.app.infrastructure.persistence.postgres.incident_review_feedback_repository import (
    PostgresIncidentReviewFeedbackRepository,
)


class _Connection:
    def __init__(self, row: dict[str, Any]) -> None:
        self.row = row
        self.queries: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, query: str, *args: Any) -> dict[str, Any]:
        self.queries.append((query, args))
        return self.row

    async def fetch(self, query: str, *args: Any) -> list[dict[str, Any]]:
        self.queries.append((query, args))
        return [self.row]


class _AcquireContext:
    def __init__(self, connection: _Connection) -> None:
        self.connection = connection

    async def __aenter__(self) -> _Connection:
        return self.connection

    async def __aexit__(self, *_: object) -> None:
        return None


class _Pool:
    def __init__(self, connection: _Connection) -> None:
        self.connection = connection

    def acquire(self) -> _AcquireContext:
        return _AcquireContext(self.connection)


class _EvaluationDatasetConnection:
    def __init__(self) -> None:
        self.queries: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, query: str, *args: Any) -> dict[str, int]:
        self.queries.append((query, args))
        return {"total": 3}

    async def fetch(self, query: str, *args: Any) -> list[dict[str, Any]]:
        self.queries.append((query, args))
        return [
            {
                "id": uuid4(),
                "reviewed_at": datetime(2026, 12, 1, tzinfo=UTC),
                "review_status": "modified",
                "modified_rca": {"root_cause": "Corrected cause"},
                "generated_rca": {
                    "report_id": "not-exported",
                    "root_cause": "Generated cause",
                    "evidence": [
                        {
                            "category": "root_cause",
                            "claim": "No space left",
                            "source_ids": ["not-exported"],
                        }
                    ],
                },
            }
        ]


class _EvaluationDatasetAcquireContext:
    def __init__(self, connection: _EvaluationDatasetConnection) -> None:
        self.connection = connection

    async def __aenter__(self) -> _EvaluationDatasetConnection:
        return self.connection

    async def __aexit__(self, *_: object) -> None:
        return None


class _EvaluationDatasetPool:
    def __init__(self, connection: _EvaluationDatasetConnection) -> None:
        self.connection = connection

    def acquire(self) -> _EvaluationDatasetAcquireContext:
        return _EvaluationDatasetAcquireContext(self.connection)


class _GroundTruthConnection:
    def __init__(self) -> None:
        self.queries: list[tuple[str, tuple[Any, ...]]] = []
        self.rows = [
            {
                "review_id": uuid4(),
                "reviewed_at": datetime(2026, 12, 2, tzinfo=UTC),
                "review_status": "modified",
                "generated_rca": {
                    "root_cause": "Generated",
                    "evidence": [
                        {
                            "category": "root_cause",
                            "claim": "Claim",
                            "source_ids": ["private-source"],
                        }
                    ],
                },
                "reviewed_rca": {
                    "root_cause": "Reviewed",
                    "incident_id": "private-incident",
                },
            },
            {
                "review_id": uuid4(),
                "reviewed_at": datetime(2026, 12, 1, tzinfo=UTC),
                "review_status": "rejected",
                "generated_rca": {"root_cause": "Rejected RCA"},
                "reviewed_rca": None,
            },
        ]

    async def fetch(self, query: str, *args: Any) -> list[dict[str, Any]]:
        self.queries.append((query, args))
        return self.rows


class _GroundTruthAcquireContext:
    def __init__(self, connection: _GroundTruthConnection) -> None:
        self.connection = connection

    async def __aenter__(self) -> _GroundTruthConnection:
        return self.connection

    async def __aexit__(self, *_: object) -> None:
        return None


class _GroundTruthPool:
    def __init__(self, connection: _GroundTruthConnection) -> None:
        self.connection = connection

    def acquire(self) -> _GroundTruthAcquireContext:
        return _GroundTruthAcquireContext(self.connection)


def _feedback_row(modified_rca: dict[str, object] | None = None) -> dict[str, Any]:
    return {
        "id": uuid4(),
        "incident_id": uuid4(),
        "report_id": uuid4(),
        "review_status": "modified" if modified_rca else "approved",
        "approved": modified_rca is None,
        "rejected": False,
        "modified": modified_rca is not None,
        "review_notes": "Reviewer note",
        "reviewed_at": datetime.now(UTC),
        "modified_rca": modified_rca,
    }


@pytest.mark.anyio
async def test_repository_persists_review_and_json_snapshot() -> None:
    snapshot = {"root_cause": "Reviewer-modified"}
    row = _feedback_row(snapshot)
    connection = _Connection(row)
    repository = PostgresIncidentReviewFeedbackRepository(_Pool(connection))  # type: ignore[arg-type]
    feedback = IncidentReviewFeedback(
        id=row["id"],
        incident_id=row["incident_id"],
        report_id=row["report_id"],
        review_status="modified",
        approved=False,
        rejected=False,
        modified=True,
        review_notes="Reviewer note",
        reviewed_at=row["reviewed_at"],
        modified_rca=snapshot,
    )

    saved = await repository.create(feedback)

    assert saved == feedback
    query, args = connection.queries[0]
    assert "INSERT INTO incident_review_feedback" in query
    assert args[-1] == '{"root_cause": "Reviewer-modified"}'


@pytest.mark.anyio
async def test_repository_returns_review_metrics_from_persisted_counts() -> None:
    connection = _Connection(
        {
            "total_reviews": 4,
            "approved_count": 2,
            "rejected_count": 1,
            "modified_count": 1,
        }
    )
    repository = PostgresIncidentReviewFeedbackRepository(_Pool(connection))  # type: ignore[arg-type]

    metrics = await repository.get_metrics()

    assert metrics == ReviewMetrics(4, 2, 1, 1)
    assert "incident_review_feedback" in connection.queries[0][0]


def test_dataset_snapshot_contains_rca_content_without_source_ids() -> None:
    snapshot = PostgresIncidentReviewFeedbackRepository._dataset_rca(
        {
            "report_id": "private-report-id",
            "root_cause": "Disk exhaustion",
            "impact": "Write failures",
            "evidence": [
                {
                    "category": "root_cause",
                    "claim": "No space left on device",
                    "source_ids": ["private-source-id"],
                }
            ],
        }
    )

    assert "report_id" not in snapshot
    assert snapshot["root_cause"] == "Disk exhaustion"
    assert snapshot["evidence"] == [
        {"category": "root_cause", "claim": "No space left on device"}
    ]


@pytest.mark.anyio
async def test_evaluation_dataset_applies_filters_and_stable_sorting() -> None:
    connection = _EvaluationDatasetConnection()
    repository = PostgresIncidentReviewFeedbackRepository(  # type: ignore[arg-type]
        _EvaluationDatasetPool(connection)
    )

    page = await repository.list_evaluation_dataset(
        search=" memory ",
        approval_status="modified",
        severity="P2",
        category="root_cause",
        sort_by="root_cause",
        sort_order="asc",
        page=2,
        page_size=10,
    )

    assert page.total_samples == 3
    assert page.page == 2
    assert page.page_size == 10
    assert page.items[0].generated_rca["root_cause"] == "Generated cause"
    assert page.items[0].reviewed_rca["root_cause"] == "Corrected cause"
    assert "report_id" not in page.items[0].generated_rca
    assert page.items[0].generated_rca["evidence"] == [
        {"category": "root_cause", "claim": "No space left"}
    ]
    count_query, count_args = connection.queries[0]
    page_query, page_args = connection.queries[1]
    assert "feedback.review_status = $2" in count_query
    assert "dataset_claim.claim->>'category' = $4" in count_query
    assert count_args == ("memory", "modified", "P2", "root_cause")
    assert "ORDER BY report.root_cause ASC NULLS LAST" in page_query
    assert page_args == ("memory", "modified", "P2", "root_cause", 10, 10)


@pytest.mark.anyio
async def test_evaluation_dataset_rejects_untrusted_sort_identifiers() -> None:
    connection = _EvaluationDatasetConnection()
    repository = PostgresIncidentReviewFeedbackRepository(  # type: ignore[arg-type]
        _EvaluationDatasetPool(connection)
    )

    with pytest.raises(ValueError, match="Unsupported dataset sort field"):
        await repository.list_evaluation_dataset(
            search=None,
            approval_status=None,
            severity=None,
            category=None,
            sort_by="reviewed_at; DROP TABLE reports",
            sort_order="desc",
            page=1,
            page_size=25,
        )
    assert connection.queries == []


@pytest.mark.anyio
async def test_ground_truth_records_expose_versions_without_private_identifiers() -> None:
    connection = _GroundTruthConnection()
    repository = PostgresIncidentReviewFeedbackRepository(  # type: ignore[arg-type]
        _GroundTruthPool(connection)
    )

    page = await repository.list_ground_truth_evaluation_comparisons(
        limit=10,
        cursor=None,
    )
    records = page.items

    assert len(records) == 2
    assert records[0].approval_status == "modified"
    assert records[0].reviewed_rca is not None
    assert records[0].reviewed_rca["root_cause"] == "Reviewed"
    assert "incident_id" not in records[0].reviewed_rca
    assert records[0].generated_rca["evidence"] == [
        {"category": "root_cause", "claim": "Claim"}
    ]
    assert records[1].approval_status == "rejected"
    assert records[1].reviewed_rca is None
    assert "WHEN 'approved' THEN generated_rca" in connection.queries[0][0]
    assert "WHEN 'modified' THEN modified_rca" in connection.queries[0][0]


@pytest.mark.anyio
async def test_ground_truth_comparison_pages_cursor_ordered_records() -> None:
    connection = _GroundTruthConnection()
    repository = PostgresIncidentReviewFeedbackRepository(  # type: ignore[arg-type]
        _GroundTruthPool(connection)
    )

    page = await repository.list_ground_truth_evaluation_comparisons(
        limit=1,
        cursor=None,
    )

    assert len(page.items) == 1
    assert page.next_cursor is not None
    assert "ORDER BY reviewed_at DESC, review_id DESC" in connection.queries[0][0]
    assert connection.queries[0][1] == (None, None, 2)
