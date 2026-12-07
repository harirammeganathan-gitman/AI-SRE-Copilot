from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from backend.app.application.dto.review import ReviewRcaCommand
from backend.app.application.ports.services import (
    RcaReviewService,
    ReviewIntelligenceService,
)
from backend.app.domain.entities.incident_review_feedback import IncidentReviewFeedback
from backend.app.interfaces.api.dependencies import (
    get_rca_review_service,
    get_review_intelligence_service,
)
from backend.app.interfaces.api.v1.schemas.review import (
    RcaReviewFeedbackResponse,
    RcaReviewHistoryResponse,
    RcaReviewMetricsResponse,
    RcaReviewRequest,
)
from backend.app.interfaces.api.v1.schemas.review_intelligence import (
    ReviewDatasetResponse,
    ReviewIntelligenceResponse,
)

router = APIRouter(tags=["RCA review"])


def _to_response(feedback: IncidentReviewFeedback) -> RcaReviewFeedbackResponse:
    return RcaReviewFeedbackResponse(
        id=feedback.id,
        incident_id=feedback.incident_id,
        report_id=feedback.report_id,
        review_status=feedback.review_status,
        approved=feedback.approved,
        rejected=feedback.rejected,
        modified=feedback.modified,
        review_notes=feedback.review_notes,
        reviewed_at=feedback.reviewed_at,
        modified_rca=feedback.modified_rca,
    )
@router.post(
    "/review-rca",
    response_model=RcaReviewFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "RCA report not found"},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "RCA review store unavailable"
        },
    },
)
async def review_rca(
    request: RcaReviewRequest,
    review_service: Annotated[RcaReviewService, Depends(get_rca_review_service)],
) -> RcaReviewFeedbackResponse:
    feedback = await review_service.review(
        ReviewRcaCommand(
            report_id=request.report_id,
            review_status=request.review_status,
            review_notes=request.review_notes,
            optional_modified_rca=(
                request.optional_modified_rca.model_dump(exclude_unset=True)
                if request.optional_modified_rca is not None
                else None
            ),
        )
    )
    return _to_response(feedback)


@router.get(
    "/review-rca/metrics",
    response_model=RcaReviewMetricsResponse,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "RCA review store unavailable"
        },
    },
)
async def get_rca_review_metrics(
    review_service: Annotated[RcaReviewService, Depends(get_rca_review_service)],
) -> RcaReviewMetricsResponse:
    metrics = await review_service.get_metrics()
    return RcaReviewMetricsResponse(
        total_reviews=metrics.total_reviews,
        approved_count=metrics.approved_count,
        rejected_count=metrics.rejected_count,
        modified_count=metrics.modified_count,
        approval_rate=metrics.approval_rate,
        rejection_rate=metrics.rejection_rate,
        modification_rate=metrics.modification_rate,
    )


@router.get(
    "/review-rca/history/{report_id}",
    response_model=RcaReviewHistoryResponse,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "RCA report not found"},
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "description": "RCA review store unavailable"
        },
    },
)
async def get_rca_review_history(
    report_id: UUID,
    review_service: Annotated[RcaReviewService, Depends(get_rca_review_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> RcaReviewHistoryResponse:
    reviews = await review_service.list_history(report_id, limit=limit)
    return RcaReviewHistoryResponse(
        report_id=report_id,
        reviews=[_to_response(item) for item in reviews],
    )


@router.get(
    "/review-rca/intelligence",
    response_model=ReviewIntelligenceResponse,
)
async def get_review_intelligence(
    intelligence_service: Annotated[
        ReviewIntelligenceService,
        Depends(get_review_intelligence_service),
    ],
) -> ReviewIntelligenceResponse:
    metrics = await intelligence_service.get_intelligence()
    return ReviewIntelligenceResponse.model_validate(asdict(metrics))


@router.get(
    "/review-rca/dataset",
    response_model=ReviewDatasetResponse,
)
async def get_review_dataset(
    intelligence_service: Annotated[
        ReviewIntelligenceService,
        Depends(get_review_intelligence_service),
    ],
    limit: Annotated[int, Query(ge=1, le=1000)] = 500,
    cursor: Annotated[str | None, Query(max_length=256)] = None,
) -> ReviewDatasetResponse:
    page = await intelligence_service.get_dataset(limit=limit, cursor=cursor)
    return ReviewDatasetResponse.model_validate(asdict(page))
