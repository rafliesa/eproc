from typing import Annotated

from fastapi import APIRouter, Body
from fastapi.responses import JSONResponse

from app.api.schemas import (
    ErrorResponse,
    ImportResult,
    SourceInput,
    SourceList,
    SourceRead,
)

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
def import_sources() -> JSONResponse:
    return JSONResponse(status_code=503, content=STORAGE_UNAVAILABLE)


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
def list_sources() -> JSONResponse:
    return JSONResponse(status_code=503, content=STORAGE_UNAVAILABLE)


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
) -> JSONResponse:
    return JSONResponse(status_code=503, content=STORAGE_UNAVAILABLE)
