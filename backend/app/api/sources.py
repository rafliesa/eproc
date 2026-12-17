from typing import Annotated

from fastapi import APIRouter, Body, Depends, Response
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, true
from sqlalchemy.orm import Session

from app.api.schemas import (
    ErrorResponse,
    ImportResult,
    SourceAccess,
    SourceCoverage,
    SourceInput,
    SourceList,
    SourceListItem,
    SourceRead,
)
from app.api.session import AUTH_RESPONSE, require_login
from app.db import get_engine
from app.models import (
    PortalSession,
    Source,
    SourceSchedule,
    TenderCheck,
    TenderObservation,
)
from app.modules.portal_access import effective_status
from app.modules.sources import read_workbook, save_source, validate_url
from app.modules.tenders import utc_now

router = APIRouter(
    prefix="/api/sources",
    tags=["Sumber"],
    dependencies=[Depends(require_login)],
    responses=AUTH_RESPONSE,
)

SOURCE = {
    "id": "s1",
    "source_number": 19,
    "url": "https://example.org/pengadaan?tahun=2026#/daftar",
}
QUEUED_COVERAGE = {
    "status": "queued",
    "checked_at": None,
    "last_success_at": None,
    "next_check_at": "2026-12-17T04:00:00Z",
    "reason": None,
    "pages": 0,
    "package_count": 0,
    "locked_count": 0,
    "list_url": None,
    "resume_url": None,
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
                        "berisi": {
                            "value": {
                                "items": [
                                    {
                                        **SOURCE,
                                        "access": None,
                                        "coverage": QUEUED_COVERAGE,
                                    }
                                ]
                            }
                        },
                        "kosong": {"value": {"items": []}},
                    }
                }
            }
        },
        503: STORAGE_RESPONSE,
    },
)
def list_sources() -> SourceList:
    real_checks = select(TenderCheck).where(
        TenderCheck.source_id == Source.id, TenderCheck.is_sample.is_(False)
    )
    latest = real_checks.order_by(TenderCheck.checked_at.desc()).limit(1).lateral()
    last_success_at = (
        real_checks.with_only_columns(func.max(TenderCheck.checked_at))
        .where(TenderCheck.status == "complete")
        .correlate(Source)
        .scalar_subquery()
        .label("last_success_at")
    )
    package_count = (
        select(func.count())
        .where(TenderObservation.check_id == latest.c.id)
        .scalar_subquery()
        .label("package_count")
    )
    query = (
        select(
            Source,
            SourceSchedule,
            PortalSession,
            latest,
            last_success_at,
            package_count,
        )
        .outerjoin(PortalSession, PortalSession.source_id == Source.id)
        .outerjoin(SourceSchedule, SourceSchedule.source_id == Source.id)
        .outerjoin(latest, true())
        .order_by(Source.source_number, Source.id)
    )
    now = utc_now()
    with Session(get_engine()) as session:
        items = []
        for row in session.execute(query):
            source, schedule, portal_session = row[:3]
            status = row.status or "unscheduled"
            next_check_at = None
            if schedule is not None:
                next_check_at = schedule.next_at
                if schedule.started_at is not None:
                    status = "running"
                elif schedule.due_at is not None:
                    status = "queued"
                    next_check_at = schedule.due_at
            items.append(
                SourceListItem(
                    **SourceRead.model_validate(source).model_dump(),
                    access=SourceAccess(
                        status=effective_status(portal_session, now),
                        connected_at=portal_session.connected_at,
                        expires_at=portal_session.expires_at,
                    )
                    if portal_session
                    else None,
                    coverage=SourceCoverage(
                        status=status,
                        checked_at=row.checked_at,
                        last_success_at=row.last_success_at,
                        next_check_at=next_check_at,
                        reason=row.reason,
                        pages=row.pages or 0,
                        package_count=row.package_count,
                        locked_count=row.locked_count or 0,
                        list_url=row.list_url,
                        resume_url=row.resume_url,
                    ),
                )
            )
        return SourceList(items=items)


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
