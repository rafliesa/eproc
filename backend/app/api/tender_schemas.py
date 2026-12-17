from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field

from app.ai.contract import Level
from app.modules.tender_types import (
    CheckStatus,
    RegistrationStatus,
    TenderData,
    TenderSort,
)


class TenderQuery(BaseModel):
    q: Annotated[str | None, Field(max_length=300)] = None
    status: RegistrationStatus | None = None
    source_id: UUID | None = None
    organizer: Annotated[str | None, Field(max_length=300)] = None
    location: Annotated[str | None, Field(max_length=300)] = None
    min_hps: Annotated[int | None, Field(ge=0)] = None
    max_hps: Annotated[int | None, Field(ge=0)] = None
    sort: TenderSort = "deadline"
    page: Annotated[int, Field(ge=1)] = 1
    page_size: Annotated[int, Field(ge=1, le=100)] = 10


class TenderAnalysisRead(BaseModel):
    status: Literal["pending", "done", "failed"]
    # A restricted tender is not sent to an external provider.
    local_only: bool
    level: Level | None = None
    reason: str | None = None
    evidence: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    assessed_at: AwareDatetime | None = None
    simulated: bool = False


class TenderRead(TenderData):
    analysis: TenderAnalysisRead | None = None
    id: str
    source_id: str
    source_url: str
    is_sample: bool
    registration_status: RegistrationStatus
    status_reason: str
    checked_at: AwareDatetime
    check_status: CheckStatus
    check_reason: str | None = None
    observed_at: AwareDatetime


class TenderSource(BaseModel):
    id: str
    url: str
    checked_at: AwareDatetime | None = None
    check_status: CheckStatus | None = None
    check_reason: str | None = None
    is_sample: bool = False


class TenderList(BaseModel):
    items: list[TenderRead]
    total: int
    page: int
    page_size: int
    sources: list[TenderSource]


class TenderVersionRead(TenderData):
    id: str
    observed_at: AwareDatetime


class TenderDetail(TenderRead):
    versions: list[TenderVersionRead]
    check_count: int


class TenderErrorDetail(BaseModel):
    code: Literal["invalid_query", "tender_not_found"]
    message: str


class TenderErrorResponse(BaseModel):
    error: TenderErrorDetail
