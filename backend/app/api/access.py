from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, SecretStr
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.api.errors import ApiError, error_response
from app.api.schemas import SourceAccess
from app.api.session import AUTH_RESPONSE, require_login
from app.db import get_engine
from app.models import PortalSession, Source
from app.modules.portal_access import InsecurePortal, VaultUnavailable, connect
from app.modules.tenders import utc_now

INVALID_ACCESS = ("invalid_access", "Cookie sesi portal tidak valid.")
SOURCE_NOT_FOUND = ("source_not_found", "Sumber tidak ditemukan.")
INSECURE = ("insecure_portal", "Akun hanya dapat dihubungkan ke portal HTTPS.")
NO_VAULT = (
    "vault_unavailable",
    "Penyimpanan sesi belum dikonfigurasi. Tetapkan PORTAL_SESSION_KEY.",
)


class AccessInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cookie: SecretStr


router = APIRouter(
    prefix="/api/sources/{id}/access",
    tags=["Akses"],
    dependencies=[Depends(require_login)],
    responses=AUTH_RESPONSE,
)


@router.put(
    "",
    response_model=SourceAccess,
    responses={
        404: error_response("Sumber tidak ditemukan", *SOURCE_NOT_FOUND),
        409: error_response("Portal tanpa HTTPS", *INSECURE),
        422: error_response("Cookie tidak valid", *INVALID_ACCESS),
        503: error_response("Penyimpanan sesi tidak tersedia", *NO_VAULT),
    },
)
def connect_source(id: UUID, value: AccessInput) -> SourceAccess:
    """Store an official portal session. The cookie is never returned."""
    with Session(get_engine()) as session, session.begin():
        source = session.get(Source, str(id))
        if source is None:
            raise ApiError(404, *SOURCE_NOT_FOUND)
        try:
            stored = connect(
                session, source, value.cookie.get_secret_value(), utc_now()
            )
        except InsecurePortal:
            raise ApiError(409, *INSECURE) from None
        except VaultUnavailable:
            raise ApiError(503, *NO_VAULT) from None
        except ValueError:
            raise ApiError(422, *INVALID_ACCESS) from None
        return SourceAccess.model_validate(stored)


@router.delete("", status_code=204)
def disconnect_source(id: UUID) -> None:
    """Erase the session. A running check stops using it at its next request."""
    with Session(get_engine()) as session, session.begin():
        session.execute(delete(PortalSession).where(PortalSession.source_id == str(id)))
