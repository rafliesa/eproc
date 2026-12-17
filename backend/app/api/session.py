import os
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy.orm import Session

from app.api.errors import ApiError, error_response
from app.db import get_engine
from app.modules import auth
from app.modules.tenders import utc_now

COOKIE_NAME = "eproc_session"
AUTH_REQUIRED = ("auth_required", "Masuk untuk melanjutkan.")
AUTH_RESPONSE = {401: error_response("Belum masuk", *AUTH_REQUIRED)}
INVALID_LOGIN = ("invalid_credentials", "Kata sandi tidak sesuai.")
TOO_MANY = ("too_many_attempts", "Terlalu banyak percobaan. Coba lagi dalam 5 menit.")
NO_PASSWORD = (
    "password_not_set",
    "Kata sandi belum dibuat. Jalankan make password di server.",
)
limiter = auth.LoginLimiter()


def same_origin(request: Request) -> None:
    """Reject state changes started by another site or another local port."""
    if request.method not in {"GET", "HEAD", "OPTIONS"} and request.headers.get(
        "sec-fetch-site", "same-origin"
    ) not in {"same-origin", "none"}:
        raise ApiError(403, "cross_site", "Permintaan dari situs lain ditolak.")


SessionToken = Annotated[str | None, Cookie(alias=COOKIE_NAME, include_in_schema=False)]


def require_login(
    _: Annotated[None, Depends(same_origin)], token: SessionToken = None
) -> None:
    if token:
        with Session(get_engine()) as session:
            if auth.is_signed_in(session, token, utc_now()):
                return
    raise ApiError(401, *AUTH_REQUIRED)


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: Annotated[SecretStr, Field(min_length=1, max_length=auth.MAX_PASSWORD)]


router = APIRouter(
    prefix="/api/session", tags=["Akses"], dependencies=[Depends(same_origin)]
)


def _secure() -> bool:
    return os.environ.get("COOKIE_SECURE", "true").lower() != "false"


@router.get(
    "", status_code=204, responses=AUTH_RESPONSE, dependencies=[Depends(require_login)]
)
def read_session() -> None:
    return None


@router.post(
    "",
    status_code=204,
    responses={
        401: error_response("Kata sandi salah", *INVALID_LOGIN),
        409: error_response("Kata sandi belum dibuat", *NO_PASSWORD),
        429: error_response("Percobaan dibatasi", *TOO_MANY),
    },
)
def sign_in(login: LoginInput, request: Request, response: Response) -> None:
    client = request.client.host if request.client else ""
    with Session(get_engine()) as session, session.begin():
        if not auth.has_password(session):
            raise ApiError(409, *NO_PASSWORD)
        if not limiter.allow(client):
            raise ApiError(429, *TOO_MANY)
        if not auth.verify_password(session, login.password.get_secret_value()):
            raise ApiError(401, *INVALID_LOGIN)
        token = auth.open_session(session, utc_now())
    limiter.clear(client)
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(auth.SESSION_LIFETIME.total_seconds()),
        path="/api",
        secure=_secure(),
        httponly=True,
        samesite="strict",
    )


@router.delete("", status_code=204)
def sign_out(response: Response, token: SessionToken = None) -> None:
    if token:
        with Session(get_engine()) as session, session.begin():
            auth.close_session(session, token)
    response.delete_cookie(
        COOKIE_NAME, path="/api", secure=_secure(), httponly=True, samesite="strict"
    )
