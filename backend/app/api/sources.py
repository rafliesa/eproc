from typing import Annotated

from fastapi import APIRouter, Body, Response
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import (
    ErrorResponse,
    ImportResult,
    SourceInput,
    SourceList,
    SourceRead,
)
from app.db import get_engine
from app.models import Source
from app.modules.sources import read_workbook, save_source, validate_url

router = APIRouter(prefix="/api/sources", tags=["Sumber"])

SOURCE = {
    "id": "s1",
    "source_number": 19,
    "url": "https://example.org/pengadaan?tahun=2026#/daftar",
}
INVALID_URL = {"error": {"code": "invalid_url", "message": "URL sumber tidak valid."}}
STORAGE_UNAVAILABLE = {
    "error": {
        "code": "storage_unavailable",
        "message": "Penyimpanan sementara tidak tersedia.",
    }
}
STORAGE_RESPONSE = {
    "model": ErrorResponse,
    "description": "Penyimpanan tidak tersedia",
    "content": {"application/json": {"example": STORAGE_UNAVAILABLE}},
}
IMPORT_ROW_ERROR = {"cell": "B34", "source_number": 33, "code": "invalid_url"}


@router.post(
    "/import",
    response_model=ImportResult,
    responses={
        200: {
            "content": {
                "application/json": {
                    "examples": {
                        "impor_awal": {
                            "value": {
                                "created": 54,
                                "existing": 0,
                                "errors": [IMPORT_ROW_ERROR],
                            }
                        },
                        "impor_ulang": {
                            "value": {
                                "created": 0,
                                "existing": 54,
                                "errors": [IMPORT_ROW_ERROR],
                            }
                        },
                        "semua_valid": {
                            "value": {"created": 54, "existing": 0, "errors": []}
                        },
                    }
                }
            }
        },
        503: STORAGE_RESPONSE,
    },
)
def import_sources() -> ImportResult:
    valid, errors = read_workbook()
    created = 0
    with Session(get_engine()) as session, session.begin():
        for source_number, url in valid:
            _, new = save_source(session, url, source_number)
            created += new
    return ImportResult(created=created, existing=len(valid) - created, errors=errors)


@router.get(
    "",
    response_model=SourceList,
    responses={
        200: {
            "content": {
                "application/json": {
                    "examples": {
                        "berisi": {"value": {"items": [SOURCE]}},
                        "kosong": {"value": {"items": []}},
                    }
                }
            }
        },
        503: STORAGE_RESPONSE,
    },
)
def list_sources() -> SourceList:
    with Session(get_engine()) as session:
        sources = session.scalars(
            select(Source).order_by(Source.source_number, Source.id)
        )
        return SourceList(
            items=[SourceRead.model_validate(source) for source in sources]
        )


@router.post(
    "",
    status_code=201,
    response_model=SourceRead,
    responses={
        200: {
            "model": SourceRead,
            "description": "Sumber sudah tersimpan",
            "content": {"application/json": {"example": SOURCE}},
        },
        201: {
            "description": "Sumber baru tersimpan",
            "content": {
                "application/json": {"example": {**SOURCE, "source_number": None}}
            },
        },
        422: {
            "model": ErrorResponse,
            "description": "URL sumber tidak valid",
            "content": {"application/json": {"example": INVALID_URL}},
        },
        503: STORAGE_RESPONSE,
    },
)
def add_source(
    source: Annotated[SourceInput, Body(examples=[{"url": SOURCE["url"]}])],
    response: Response,
) -> SourceRead | JSONResponse:
    try:
        url = validate_url(source.url)
    except ValueError:
        return JSONResponse(status_code=422, content=INVALID_URL)
    with Session(get_engine()) as session, session.begin():
        stored, created = save_source(session, url)
        result = SourceRead.model_validate(stored)
    if not created:
        response.status_code = 200
    return result
