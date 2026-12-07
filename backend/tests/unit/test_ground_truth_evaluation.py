from datetime import UTC, datetime
from uuid import uuid4

import pytest

from backend.app.application.services.ground_truth_evaluation import (
    DefaultGroundTruthEvaluationService,
)
from backend.app.domain.entities.ground_truth_evaluation import (
    GroundTruthEvaluationPage,
    GroundTruthEvaluationRecord,
)


def _rca(
    *,
    root_cause: str = "Outage due to OOM",
    severity: str = "P1",
    impact: str = "Service unavailable",
    consequences: list[str] | None = None,
    recommendations: list[str] | None = None,
) -> dict[str, object]:
    return {
        "root_cause": root_cause,
        "severity": severity,
        "impact": impact,
        "consequences": consequences or ["Pod restarted", "Alerts fired"],
        "recommendations": recommendations or ["Increase memory", "Set limits"],
    }


def _record(
    status: str,
    reviewed_rca: dict[str, object] | None,
    day: int,
) -> GroundTruthEvaluationRecord:
    return GroundTruthEvaluationRecord(
        review_id=uuid4(),
        reviewed_at=datetime(2026, 12, day, tzinfo=UTC),
        approval_status=status,
        generated_rca=_rca(),
        reviewed_rca=reviewed_rca,
    )


class _FakeEvaluationRepository:
    def __init__(self) -> None:
        self.records = (
            _record("approved", _rca(), 1),
            _record(
                "modified",
                _rca(
                    root_cause="Memory exhaustion",
                    severity="P2",
                    consequences=["alerts fired", "POD RESTARTED"],
                    recommendations=["increase memory", "Add monitoring"],
                ),
                2,
            ),
            _record("rejected", None, 3),
        )

    async def list_ground_truth_evaluation_comparisons(
        self,
        *,
        limit: int,
        cursor: str | None,
    ) -> GroundTruthEvaluationPage:
        assert limit in {50, 1000}
        if limit == 50:
            assert cursor == "next-cursor"
        else:
            assert cursor is None
        return GroundTruthEvaluationPage(
            items=self.records,
            next_cursor="following-cursor" if limit == 50 else None,
        )


@pytest.mark.anyio
async def test_ground_truth_metrics_exclude_rejections_and_score_fields() -> None:
    metrics = await DefaultGroundTruthEvaluationService(
        _FakeEvaluationRepository()
    ).get_metrics()

    assert metrics.total_reviews == 3
    assert metrics.evaluated_samples == 2
    assert metrics.approved_samples == 1
    assert metrics.modified_samples == 1
    assert metrics.rejected_samples == 1
    assert metrics.root_cause_accuracy == 0.5
    assert metrics.severity_accuracy == 0.5
    assert metrics.impact_accuracy == 1.0
    assert metrics.consequence_accuracy == 1.0
    assert metrics.recommendation_acceptance_rate == 0.75
    assert metrics.overall_accuracy == 0.75
    assert metrics.approval_rate == pytest.approx(1 / 3)
    assert metrics.modification_rate == pytest.approx(1 / 3)
    assert metrics.rejection_rate == pytest.approx(1 / 3)
    assert {
        item.label: item.count for item in metrics.top_modified_categories
    } == {
        "Recommendations": 1,
        "Root Cause": 1,
        "Severity": 1,
    }
    assert len(metrics.accuracy_trends) == 1
    assert metrics.accuracy_trends[0].evaluated_samples == 2
    assert metrics.accuracy_trends[0].overall_accuracy == 0.75


@pytest.mark.anyio
async def test_comparisons_include_versions_and_mark_rejected_fields_unknown() -> None:
    page = await DefaultGroundTruthEvaluationService(
        _FakeEvaluationRepository()
    ).get_comparisons(limit=50, cursor="next-cursor")

    assert len(page.items) == 3
    assert page.next_cursor == "following-cursor"
    modified = page.items[1]
    assert modified.generated_rca["root_cause"] == "Outage due to OOM"
    assert modified.reviewed_rca is not None
    assert modified.reviewed_rca["root_cause"] == "Memory exhaustion"
    assert modified.field_comparison["root_cause"] is False
    assert modified.field_comparison["consequences"] is True
    assert modified.recommendation_acceptance == 0.5
    rejected = page.items[2]
    assert rejected.reviewed_rca is None
    assert set(rejected.field_comparison.values()) == {None}


@pytest.mark.anyio
async def test_empty_ground_truth_returns_unavailable_accuracy_not_zero() -> None:
    repository = _FakeEvaluationRepository()
    repository.records = (_record("rejected", None, 3),)

    metrics = await DefaultGroundTruthEvaluationService(repository).get_metrics()

    assert metrics.total_reviews == 1
    assert metrics.evaluated_samples == 0
    assert metrics.overall_accuracy is None
    assert metrics.root_cause_accuracy is None
    assert metrics.recommendation_acceptance_rate is None
    assert metrics.rejection_rate == 1.0
    assert all(item.accuracy is None for item in metrics.category_accuracy)
