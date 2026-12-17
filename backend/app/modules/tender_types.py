import re
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    Field,
    TypeAdapter,
    ValidatorFunctionWrapHandler,
    WrapValidator,
    field_validator,
)

from app.modules.sources import validate_url

CheckStatus = Literal["complete", "partial", "failed", "access_required"]
DetailStatus = Literal["available", "access_required", "unavailable"]
RegistrationStatus = Literal["open", "closed", "cancelled", "upcoming", "unknown"]
TenderSort = Literal["deadline", "newest", "hps_desc", "title", "relevance"]
Rupiah = Annotated[int, Field(strict=True, ge=0)]
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
ISO_DATETIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ]")
AWARE_DATETIME = TypeAdapter(AwareDatetime)


def parse_portal_date(
    value: object, _handler: ValidatorFunctionWrapHandler
) -> date | datetime:
    if isinstance(value, datetime) or (
        isinstance(value, str) and ISO_DATETIME.match(value)
    ):
        return AWARE_DATETIME.validate_python(value)
    if isinstance(value, date):
        return value
    if isinstance(value, str) and ISO_DATE.fullmatch(value):
        return date.fromisoformat(value)
    raise ValueError("Gunakan tanggal ISO atau waktu dengan zona.")


PortalDate = Annotated[date | AwareDatetime, WrapValidator(parse_portal_date)]


class PortalLink(BaseModel):
    kind: Literal["schedule", "kak", "attachment"]
    url: str
    title: str
    text: Annotated[str | None, Field(max_length=16_000)] = None

    @field_validator("url")
    @classmethod
    def safe_url(cls, value: str) -> str:
        return validate_url(value).original


class TenderData(BaseModel):
    links: list[PortalLink] = Field(default_factory=list)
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
    # Some value came from behind a vendor login, so it must stay local by default.
    restricted: bool = False

    @field_validator("official_url")
    @classmethod
    def safe_official_url(cls, value: str) -> str:
        return validate_url(value).original


class PageSample(BaseModel):
    """A reduced page for analysis. Real link targets stay in the application."""

    url: str
    html: str
    links: dict[str, str]


class CheckResult(BaseModel):
    status: CheckStatus
    items: list[TenderData]
    reason: str | None = None
    pages: Annotated[int, Field(ge=0)] = 0
    list_url: str | None = None
    resume_url: str | None = None
    # Reading rules: the one that worked, proposals that failed and a page to study.
    rule_id: str | None = None
    rejected_rules: list[str] = Field(default_factory=list)
    sample: PageSample | None = None

    @field_validator("list_url", "resume_url")
    @classmethod
    def safe_page(cls, value: str | None) -> str | None:
        return validate_url(value).original if value is not None else None
