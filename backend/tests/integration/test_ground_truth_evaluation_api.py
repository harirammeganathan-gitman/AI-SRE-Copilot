from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from backend.app.application.container import ServiceContainer
from backend.app.application.dto.ground_truth_evaluation import (
    EvaluationAccuracyTrend,
    EvaluationCategoryAccuracy,
    EvaluationCategoryCount,
    EvaluationComparisonPage,
    EvaluationComparisonRecord,
    GroundTruthEvaluationMetrics,
)

pytestmark = pytest.mark.anyio


class _FakeGroundTruthEvaluationService:
    async def get_metrics(self) -> GroundTruthEvaluationMetrics:
        return GroundTruthEvaluationMetrics(
            total_reviews=3,
            evaluated_samples=2,
            approved_samples=1,
            modified_samples=1,
            rejected_samples=1,
            root_cause_accuracy=0.5,
            severity_accuracy=1.0,
            impact_accuracy=0.5,
            consequence_accuracy=1.0,
            recommendation_acceptance_rate=0.75,
            overall_accuracy=0.75,
            approval_rate=1 / 3,
            modification_rate=1 / 3,
            rejection_rate=1 / 3,
            category_accuracy=(
                EvaluationCategoryAccuracy("Root Cause", 0.5, 1, 2),
            ),
            top_modified_categories=(EvaluationCategoryCount("Severity", 1),),
            accuracy_trends=(
                EvaluationAccuracyTrend("2026-11-30", 0.75, 2),
            ),
        )

    async def get_comparisons(
        self,
        *,
        limit: int,
        cursor: str | None,
    ) -> EvaluationComparisonPage:
        assert limit == 50
        assert cursor == "cursor-token"
        return EvaluationComparisonPage(
            items=(
                EvaluationComparisonRecord(
                    generated_rca={"root_cause": "Generated"},
                    reviewed_rca=None,
                    approval_status="rejected",
                    reviewed_at=datetime(2026, 12, 1, tzinfo=UTC),
                    field_comparison={
                        "root_cause": None,
                        "severity": None,
                        "impact": None,
                        "consequences": None,
                        "recommendations": None,
                    },
                    recommendation_acceptance=None,
                ),
            ),
            next_cursor="next-cursor",
        )


async def test_ground_truth_metrics_and_comparison_endpoints(
    client: AsyncClient,
    app: FastAPI,
) -> None:
    app.state.container = ServiceContainer(
        ground_truth_evaluation=_FakeGroundTruthEvaluationService()
    )

    metrics_response = await client.get("/api/v1/evaluation/metrics")
    comparison_response = await client.get(
        "/api/v1/evaluation/comparison",
        params={"limit": 50, "cursor": "cursor-token"},
    )

    assert metrics_response.status_code == 200
    metrics = metrics_response.json()
    assert metrics["overall_accuracy"] == 0.75
    assert metrics["recommendation_acceptance_rate"] == 0.75
    assert metrics["evaluated_samples"] == 2
    assert metrics["category_accuracy"][0]["correct_items"] == 1
    assert metrics["accuracy_trends"][0]["week"] == "2026-11-30"

    assert comparison_response.status_code == 200
    comparison = comparison_response.json()
    assert comparison["items"][0]["reviewed_rca"] is None
    assert comparison["items"][0]["field_comparison"]["root_cause"] is None
    assert comparison["next_cursor"] == "next-cursor"
