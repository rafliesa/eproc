from datetime import date
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, field_validator

from app.modules.sources import validate_url

CheckStatus = Literal["complete", "partial", "failed", "access_required"]
DetailStatus = Literal["available", "access_required", "unavailable"]
RegistrationStatus = Literal["open", "closed", "cancelled", "upcoming", "unknown"]
TenderSort = Literal["deadline", "newest", "hps_desc", "title"]
PortalDate = date | AwareDatetime
Rupiah = Annotated[int, Field(strict=True, ge=0)]


class TenderData(BaseModel):
    code: str | None = None
    title: Annotated[str, Field(min_length=1)]
    organizer: str | None = None
    location: str | None = None
    category: str | None = None
    description: str | None = None
    method: str | None = None
    requirements: str | None = None
    source_status: str
    detail_status: DetailStatus | None = None
    detail_stage: str | None = None
    official_url: str
    hps: Rupiah | None = None
    budget: Rupiah | None = None
    currency: Literal["IDR"] | None = None
    registration_start: PortalDate | None = None
    registration_end: PortalDate | None = None
    offer_end: PortalDate | None = None
    published_at: PortalDate | None = None
    evidence: dict[str, str] = Field(default_factory=dict)

    @field_validator("official_url")
    @classmethod
    def safe_official_url(cls, value: str) -> str:
        return validate_url(value).original


class CheckResult(BaseModel):
    status: CheckStatus
    items: list[TenderData]
    reason: str | None = None
