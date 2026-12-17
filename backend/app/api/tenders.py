from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.api.session import AUTH_RESPONSE, require_login
from app.api.sources import STORAGE_RESPONSE
from app.api.tender_schemas import (
    TenderDetail,
    TenderErrorResponse,
    TenderList,
    TenderQuery,
)
from app.db import get_engine
from app.modules.analysis import retry_analysis
from app.modules.tender_types import TenderData
from app.modules.tenders import fetch_tender, search_tenders, utc_now

router = APIRouter(
    prefix="/api/tenders",
    tags=["Tender"],
    dependencies=[Depends(require_login)],
    responses=AUTH_RESPONSE,
)

INVALID_QUERY = {
    "error": {"code": "invalid_query", "message": "Parameter tender tidak valid."}
}
TENDER_NOT_FOUND = {
    "error": {"code": "tender_not_found", "message": "Tender tidak ditemukan."}
}
QUERY_RESPONSE = {
    "model": TenderErrorResponse,
    "description": "Parameter tidak valid",
    "content": {"application/json": {"example": INVALID_QUERY}},
}
NOT_FOUND_RESPONSE = {
    "model": TenderErrorResponse,
    "description": "Tender tidak ditemukan",
    "content": {"application/json": {"example": TENDER_NOT_FOUND}},
}

EXAMPLE_CHECKED_AT = "2026-12-17T04:00:00Z"
EXAMPLE_SOURCE = {
    "id": "805f0e84-68c1-4482-8bd4-1e6d182ed72d",
    "url": "https://example.org/pengadaan",
    "checked_at": EXAMPLE_CHECKED_AT,
    "check_status": "complete",
    "check_reason": None,
    "is_sample": True,
}
EXAMPLE_PACKAGE = TenderData(
    code="A-17",
    title="Pengadaan peralatan laboratorium",
    organizer="Universitas Contoh",
    location="Malang",
    source_status="Evaluasi",
    detail_status="available",
    detail_stage="Evaluasi penawaran",
    official_url="https://example.org/pengadaan/A-17",
    registration_start="2026-12-07",
    registration_end="2026-12-16T15:00:00+07:00",
    offer_end="2026-12-20",
    evidence={
        "registration_end": "Detail · Batas pendaftaran: 16 Desember 2026 15.00 WIB",
        "source_status": "Daftar · Tahap: Evaluasi",
        "detail_stage": "Detail · Tahap: Evaluasi penawaran",
    },
).model_dump(mode="json")
EXAMPLE_TENDER = {
    **EXAMPLE_PACKAGE,
    "id": "7b5da3b3-b236-4310-976a-b385dd590ebf",
    "source_id": EXAMPLE_SOURCE["id"],
    "source_url": EXAMPLE_SOURCE["url"],
    "is_sample": True,
    "registration_status": "closed",
    "status_reason": "Batas pendaftaran telah lewat.",
    "checked_at": EXAMPLE_CHECKED_AT,
    "check_status": "complete",
    "check_reason": None,
    "observed_at": EXAMPLE_CHECKED_AT,
    "analysis": {
        "status": "done",
        "local_only": False,
        "level": "low",
        "reason": "Pekerjaan berupa pengadaan alat laboratorium.",
        "evidence": ["Pengadaan peralatan laboratorium"],
        "unknowns": [],
        "assessed_at": EXAMPLE_CHECKED_AT,
        "simulated": True,
    },
}
EXAMPLE_LOCKED = {
    **EXAMPLE_TENDER,
    "id": "a98db397-08ab-401c-a858-d63dc1f10923",
    "code": "A-18",
    "title": "Pengadaan meja kerja",
    "source_status": "Pengumuman",
    "detail_status": "access_required",
    "detail_stage": None,
    "official_url": "https://example.org/pengadaan/A-18",
    "registration_start": None,
    "registration_end": None,
    "offer_end": None,
    "evidence": {"source_status": "Daftar · Tahap: Pengumuman"},
    "registration_status": "unknown",
    "status_reason": "Jadwal pendaftaran belum diketahui.",
    "check_status": "partial",
    "check_reason": "Detail memerlukan akses vendor.",
    "analysis": None,
}
EXAMPLE_LIST = {"page": 1, "page_size": 10}
EXAMPLE_DETAIL = {
    **EXAMPLE_TENDER,
    "versions": [
        {
            **EXAMPLE_PACKAGE,
            "id": "f6b29601-bcd6-4d42-a1fe-6fd148421faf",
            "observed_at": EXAMPLE_CHECKED_AT,
        },
        {
            **EXAMPLE_PACKAGE,
            "id": "34c855e7-d082-4a6d-8992-54ade9162a54",
            "observed_at": "2026-12-15T04:00:00Z",
            "source_status": "Pendaftaran",
            "detail_stage": "Pendaftaran",
            "registration_end": "2026-12-15T15:00:00+07:00",
            "evidence": {
                "registration_end": "Detail · Batas pendaftaran: 15 Desember 2026 15.00 WIB",
                "source_status": "Daftar · Tahap: Pendaftaran",
                "detail_stage": "Detail · Tahap: Pendaftaran",
            },
        },
    ],
    "check_count": 3,
}


@router.get(
    "",
    response_model=TenderList,
    responses={
        200: {
            "content": {
                "application/json": {
                    "examples": {
                        "berisi": {
                            "value": {
                                **EXAMPLE_LIST,
                                "items": [EXAMPLE_TENDER],
                                "total": 1,
                                "sources": [EXAMPLE_SOURCE],
                            }
                        },
                        "detail_terkunci": {
                            "value": {
                                **EXAMPLE_LIST,
                                "items": [EXAMPLE_LOCKED],
                                "total": 1,
                                "sources": [
                                    {
                                        **EXAMPLE_SOURCE,
                                        "check_status": EXAMPLE_LOCKED["check_status"],
                                        "check_reason": EXAMPLE_LOCKED["check_reason"],
                                    }
                                ],
                            }
                        },
                        "kosong": {
                            "value": {
                                **EXAMPLE_LIST,
                                "items": [],
                                "total": 0,
                                "sources": [],
                            }
                        },
                    }
                }
            }
        },
        422: QUERY_RESPONSE,
        503: STORAGE_RESPONSE,
    },
)
def list_tenders(
    query: Annotated[TenderQuery, Query()],
    now: Annotated[datetime, Depends(utc_now)],
) -> TenderList | JSONResponse:
    if (
        query.min_hps is not None
        and query.max_hps is not None
        and query.min_hps > query.max_hps
    ):
        return JSONResponse(status_code=422, content=INVALID_QUERY)
    with Session(
        get_engine().execution_options(isolation_level="REPEATABLE READ")
    ) as session:
        return search_tenders(session, query, now)


@router.get(
    "/{id}",
    response_model=TenderDetail,
    responses={
        200: {"content": {"application/json": {"example": EXAMPLE_DETAIL}}},
        404: NOT_FOUND_RESPONSE,
        422: QUERY_RESPONSE,
        503: STORAGE_RESPONSE,
    },
)
def get_tender(
    id: UUID, now: Annotated[datetime, Depends(utc_now)]
) -> TenderDetail | JSONResponse:
    with Session(
        get_engine().execution_options(isolation_level="REPEATABLE READ")
    ) as session:
        tender = fetch_tender(session, str(id), now)
    if tender is None:
        return JSONResponse(status_code=404, content=TENDER_NOT_FOUND)
    return tender


@router.post(
    "/{id}/analysis",
    status_code=202,
    responses={404: NOT_FOUND_RESPONSE, 422: QUERY_RESPONSE, 503: STORAGE_RESPONSE},
)
def assess_again(id: UUID, now: Annotated[datetime, Depends(utc_now)]) -> None:
    """Queue a new relevance assessment at the user's request."""
    with Session(get_engine()) as session, session.begin():
        if not retry_analysis(session, str(id), now):
            raise ApiError(404, *TENDER_NOT_FOUND["error"].values())
