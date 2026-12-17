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


class SourceList(BaseModel):
    items: list[SourceRead]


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
