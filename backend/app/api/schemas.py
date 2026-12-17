from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class SourceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str


class SourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    source_number: int | None
    url: str


class SourceCoverage(BaseModel):
    status: Literal[
        "unscheduled",
        "queued",
        "running",
        "complete",
        "partial",
        "failed",
        "access_required",
    ]
    checked_at: datetime | None
    last_success_at: datetime | None
    next_check_at: datetime | None
    reason: str | None
    pages: int
    package_count: int
    list_url: str | None
    resume_url: str | None


class SourceListItem(SourceRead):
    coverage: SourceCoverage


class SourceList(BaseModel):
    items: list[SourceListItem]


class ImportRowError(BaseModel):
    cell: str
    source_number: int | None
    code: Literal["invalid_url"]


class ImportResult(BaseModel):
    created: int
    existing: int
    errors: list[ImportRowError]


class ErrorDetail(BaseModel):
    code: Literal["invalid_url", "storage_unavailable"]
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
