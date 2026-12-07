from dataclasses import asdict
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from backend.app.application.dto.corpus import CorpusEntryCommand
from backend.app.application.ports.services import RealIncidentCorpusService
from backend.app.domain.entities.real_incident_corpus import RealIncidentCorpusEntry
from backend.app.interfaces.api.dependencies import get_real_incident_corpus_service
from backend.app.interfaces.api.v1.schemas.corpus import (
    CorpusEntryRequest,
    CorpusEntryResponse,
    CorpusImportRequest,
    CorpusImportResponse,
    CorpusMetricsResponse,
    CorpusPageResponse,
)

router = APIRouter(prefix="/corpus", tags=["incident corpus"])


@router.get("", response_model=CorpusPageResponse)
async def list_corpus(
    service: Annotated[
        RealIncidentCorpusService,
        Depends(get_real_incident_corpus_service),
    ],
    search: Annotated[str | None, Query(max_length=200)] = None,
    severity: Literal["P1", "P2", "P3", "P4", "unknown"] | None = None,
    source_name: Annotated[str | None, Query(max_length=100)] = None,
    linked: bool | None = None,
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> CorpusPageResponse:
    result = await service.list_entries(
        search=search,
        severity=severity,
        source_name=source_name,
        linked=linked,
        page=page,
        page_size=page_size,
    )
    return CorpusPageResponse(
        items=[_entry_response(item) for item in result.items],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
    )


@router.get("/metrics", response_model=CorpusMetricsResponse)
async def get_corpus_metrics(
    service: Annotated[
        RealIncidentCorpusService,
        Depends(get_real_incident_corpus_service),
    ],
) -> CorpusMetricsResponse:
    metrics = await service.get_metrics()
    return CorpusMetricsResponse.model_validate(asdict(metrics))


@router.post(
    "",
    response_model=CorpusEntryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_corpus_entry(
    request: CorpusEntryRequest,
    service: Annotated[
        RealIncidentCorpusService,
        Depends(get_real_incident_corpus_service),
    ],
) -> CorpusEntryResponse:
    entry = await service.create(_to_command(request))
    return _entry_response(entry)


@router.post(
    "/import",
    response_model=CorpusImportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def import_corpus_entries(
    request: CorpusImportRequest,
    service: Annotated[
        RealIncidentCorpusService,
        Depends(get_real_incident_corpus_service),
    ],
) -> CorpusImportResponse:
    entries = await service.create_many(tuple(_to_command(item) for item in request.items))
    return CorpusImportResponse(
        imported_count=len(entries),
        items=[_entry_response(item) for item in entries],
    )


@router.get("/{corpus_id}", response_model=CorpusEntryResponse)
async def get_corpus_entry(
    corpus_id: UUID,
    service: Annotated[
        RealIncidentCorpusService,
        Depends(get_real_incident_corpus_service),
    ],
) -> CorpusEntryResponse:
    entry = await service.get(corpus_id)
    return _entry_response(entry)


@router.put("/{corpus_id}", response_model=CorpusEntryResponse)
async def update_corpus_entry(
    corpus_id: UUID,
    request: CorpusEntryRequest,
    service: Annotated[
        RealIncidentCorpusService,
        Depends(get_real_incident_corpus_service),
    ],
) -> CorpusEntryResponse:
    entry = await service.update(corpus_id, _to_command(request))
    return _entry_response(entry)


def _entry_response(entry: RealIncidentCorpusEntry) -> CorpusEntryResponse:
    return CorpusEntryResponse.model_validate(asdict(entry))


def _to_command(request: CorpusEntryRequest) -> CorpusEntryCommand:
    return CorpusEntryCommand(
        external_id=request.external_id,
        source_name=request.source_name,
        title=request.title,
        description=request.description,
        occurred_at=request.occurred_at,
        service_name=request.service_name,
        expected_root_cause=request.expected_root_cause,
        expected_severity=request.expected_severity,
        expected_impact=request.expected_impact,
        expected_consequences=tuple(request.expected_consequences),
        source_url=request.source_url,
        report_id=request.report_id,
    )
