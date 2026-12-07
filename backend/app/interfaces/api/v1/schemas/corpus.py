from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from backend.app.interfaces.api.schemas.common import ApiSchema


class CorpusEntryRequest(ApiSchema):
    external_id: str = Field(min_length=1, max_length=200)
    source_name: str = Field(default="manual", min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=500)
    description: str = Field(default="", max_length=20_000)
    occurred_at: datetime | None = None
    service_name: str | None = Field(default=None, max_length=200)
    expected_root_cause: str = Field(min_length=1, max_length=2_000)
    expected_severity: Literal["P1", "P2", "P3", "P4", "unknown"]
    expected_impact: str = Field(min_length=1, max_length=2_000)
    expected_consequences: list[str] = Field(default_factory=list, max_length=100)
    source_url: str | None = Field(default=None, max_length=2_000)
    report_id: UUID | None = None

    @field_validator(
        "external_id",
        "source_name",
        "title",
        "expected_root_cause",
        "expected_impact",
    )
    @classmethod
    def reject_blank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be blank")
        return value

    @field_validator("expected_consequences")
    @classmethod
    def reject_blank_consequences(cls, value: list[str]) -> list[str]:
        if any(not consequence.strip() for consequence in value):
            raise ValueError("consequences must not contain blank items")
        return value

    @field_validator("occurred_at")
    @classmethod
    def validate_occurred_at(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.utcoffset() is None:
            raise ValueError("occurred_at must include a timezone")
        return value


class CorpusImportRequest(ApiSchema):
    items: list[CorpusEntryRequest] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def reject_duplicate_source_ids(self) -> "CorpusImportRequest":
        keys = [
            (item.source_name.casefold(), item.external_id.casefold())
            for item in self.items
        ]
        if len(set(keys)) != len(keys):
            raise ValueError("import items must have unique source_name and external_id pairs")
        return self


class CorpusEntryResponse(ApiSchema):
    corpus_id: UUID
    external_id: str
    source_name: str
    title: str
    description: str
    occurred_at: datetime | None
    service_name: str | None
    expected_root_cause: str
    expected_severity: str
    expected_impact: str
    expected_consequences: list[str]
    source_url: str | None
    report_id: UUID | None
    review_status: str | None
    generated_rca: dict[str, Any] | None
    reviewed_rca: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime


class CorpusPageResponse(ApiSchema):
    items: list[CorpusEntryResponse]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)


class CorpusImportResponse(ApiSchema):
    imported_count: int = Field(ge=0)
    items: list[CorpusEntryResponse]


class CorpusMetricsResponse(ApiSchema):
    total_incidents: int = Field(ge=0)
    linked_incidents: int = Field(ge=0)
    evaluated_incidents: int = Field(ge=0)
    corpus_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    root_cause_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    severity_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    impact_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    consequence_accuracy: float | None = Field(default=None, ge=0.0, le=1.0)
    generated_reviewed_agreement_rate: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )
    reviewed_ground_truth_agreement_rate: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
    )
