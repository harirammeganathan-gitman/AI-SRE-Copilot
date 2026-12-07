from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends

from backend.app.application.ports.services import DashboardService, EvaluationService
from backend.app.interfaces.api.dependencies import (
    get_dashboard_service,
    get_evaluation_service,
)
from backend.app.interfaces.api.v1.schemas.dashboard import (
    DashboardSummaryResponse,
    EvaluationDashboardResponse,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    dashboard_service: Annotated[DashboardService, Depends(get_dashboard_service)],
) -> DashboardSummaryResponse:
    summary = await dashboard_service.get_summary()
    return DashboardSummaryResponse(
        total_documents=summary.total_documents,
        total_chunks=summary.total_chunks,
        total_rca_reports=summary.total_rca_reports,
    )


@router.get("/evaluation", response_model=EvaluationDashboardResponse)
async def get_evaluation_dashboard(
    evaluation_service: Annotated[
        EvaluationService,
        Depends(get_evaluation_service),
    ],
) -> EvaluationDashboardResponse:
    metrics = await evaluation_service.get_dashboard()
    return EvaluationDashboardResponse.model_validate(asdict(metrics))
