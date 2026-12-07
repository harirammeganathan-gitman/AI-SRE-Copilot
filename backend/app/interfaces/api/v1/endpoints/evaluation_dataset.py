from dataclasses import asdict
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from backend.app.application.ports.services import (
    GroundTruthEvaluationService,
    ReviewIntelligenceService,
)
from backend.app.interfaces.api.dependencies import (
    get_ground_truth_evaluation_service,
    get_review_intelligence_service,
)
from backend.app.interfaces.api.v1.schemas.evaluation_dataset import (
    EvaluationDatasetPageResponse,
    EvaluationDatasetStatsResponse,
)
from backend.app.interfaces.api.v1.schemas.ground_truth_evaluation import (
    EvaluationComparisonPageResponse,
    GroundTruthEvaluationMetricsResponse,
)

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


@router.get("/dataset", response_model=EvaluationDatasetPageResponse)
async def get_evaluation_dataset(
    service: Annotated[
        ReviewIntelligenceService,
        Depends(get_review_intelligence_service),
    ],
    search: Annotated[str | None, Query(max_length=200)] = None,
    approval_status: Literal["approved", "modified", "rejected"] | None = None,
    severity: Literal["P1", "P2", "P3", "P4", "unknown"] | None = None,
    category: Annotated[str | None, Query(max_length=100)] = None,
    sort_by: Literal[
        "reviewed_at",
        "severity",
        "root_cause",
        "confidence_score",
        "approval_status",
    ] = "reviewed_at",
    sort_order: Literal["asc", "desc"] = "desc",
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> EvaluationDatasetPageResponse:
    dataset = await service.get_evaluation_dataset(
        search=search,
        approval_status=approval_status,
        severity=severity,
        category=category,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    return EvaluationDatasetPageResponse.model_validate(asdict(dataset))


@router.get("/stats", response_model=EvaluationDatasetStatsResponse)
async def get_evaluation_dataset_stats(
    service: Annotated[
        ReviewIntelligenceService,
        Depends(get_review_intelligence_service),
    ],
) -> EvaluationDatasetStatsResponse:
    stats = await service.get_dataset_stats()
    return EvaluationDatasetStatsResponse.model_validate(asdict(stats))


@router.get("/metrics", response_model=GroundTruthEvaluationMetricsResponse)
async def get_ground_truth_evaluation_metrics(
    service: Annotated[
        GroundTruthEvaluationService,
        Depends(get_ground_truth_evaluation_service),
    ],
) -> GroundTruthEvaluationMetricsResponse:
    metrics = await service.get_metrics()
    return GroundTruthEvaluationMetricsResponse.model_validate(asdict(metrics))


@router.get("/comparison", response_model=EvaluationComparisonPageResponse)
async def get_evaluation_comparisons(
    service: Annotated[
        GroundTruthEvaluationService,
        Depends(get_ground_truth_evaluation_service),
    ],
    limit: Annotated[int, Query(ge=1, le=1000)] = 100,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
) -> EvaluationComparisonPageResponse:
    comparisons = await service.get_comparisons(limit=limit, cursor=cursor)
    return EvaluationComparisonPageResponse.model_validate(asdict(comparisons))
