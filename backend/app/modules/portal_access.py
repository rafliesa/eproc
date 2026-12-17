"""Encrypted vendor portal sessions. Each one belongs to exactly one source."""

import json
import os
import re
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Literal
from urllib.parse import urlsplit
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import Engine, update
from sqlalchemy.orm import Session

from app.models import PortalSession, Source, SourceSchedule

SESSION_LIFETIME = timedelta(days=7)
MAX_COOKIE = 8192
# Accept spaces and commas in values because portals use them despite RFC 6265.
COOKIE = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+=[\x20-\x3a\x3c-\x7e]*")
Rejection = Literal["expired", "verification_required"]


class VaultUnavailable(Exception):
    """The encryption key is missing or unusable."""


class InsecurePortal(ValueError):
    """Session cookies may only travel over HTTPS."""


def _vault() -> Fernet:
    try:
        return Fernet(os.environ.get("PORTAL_SESSION_KEY", ""))
    except ValueError:
        raise VaultUnavailable from None


def parse_cookie(value: str) -> str:
    if len(value) > MAX_COOKIE:
        raise ValueError("invalid_access")
    value = re.sub(r"^\s*cookie:", "", value, flags=re.IGNORECASE)
    pairs = [pair.strip(" ") for pair in value.strip().split(";") if pair.strip(" ")]
    if not pairs or not all(COOKIE.fullmatch(pair) for pair in pairs):
        raise ValueError("invalid_access")
    return "; ".join(pairs)


def connect(
    session: Session, source: Source, cookie: str, now: datetime
) -> PortalSession:
    if urlsplit(source.url).scheme.lower() != "https":
        raise InsecurePortal
    # The source ID is sealed with the cookie so a swapped row cannot be used.
    payload = json.dumps({"source": source.id, "cookie": parse_cookie(cookie)})
    stored = session.merge(
        PortalSession(
            source_id=source.id,
            id=str(uuid4()),
            secret=_vault().encrypt(payload.encode()).decode(),
            status="connected",
            connected_at=now,
            expires_at=now + SESSION_LIFETIME,
        )
    )
    schedule = session.get(SourceSchedule, source.id, with_for_update=True)
    if schedule is not None:
        if schedule.started_at is not None:
            schedule.next_at = now
        elif schedule.due_at is None or schedule.due_at > now:
            schedule.due_at = now
    return stored


def effective_status(stored: PortalSession, now: datetime) -> str:
    if stored.status == "connected" and stored.expires_at <= now:
        return "expired"
    return stored.status


class PortalAccess:
    """A revocable reference. The secret is read again for every request that needs it."""

    def __init__(
        self,
        engine: Engine,
        source_id: str,
        session_id: str,
        clock: Callable[[], datetime],
    ):
        self._engine = engine
        self._source_id = source_id
        self._session_id = session_id
        self._clock = clock

    def cookie(self) -> str | None:
        with Session(self._engine) as session:
            stored = session.get(PortalSession, self._source_id)
            if (
                stored is None
                or stored.id != self._session_id
                or stored.secret is None
                or effective_status(stored, self._clock()) != "connected"
            ):
                return None
            secret = stored.secret
        try:
            payload = json.loads(_vault().decrypt(secret.encode()))
        except (InvalidToken, VaultUnavailable):
            return None
        return payload["cookie"] if payload["source"] == self._source_id else None

    def reject(self, status: Rejection) -> None:
        # Never change a session that the user reconnected during this check.
        with Session(self._engine) as session, session.begin():
            session.execute(
                update(PortalSession)
                .where(
                    PortalSession.source_id == self._source_id,
                    PortalSession.id == self._session_id,
                )
                .values(status=status, secret=None)
            )


def open_access(
    engine: Engine, source_id: str, clock: Callable[[], datetime]
) -> PortalAccess | None:
    with Session(engine) as session:
        stored = session.get(PortalSession, source_id)
        if stored is None or stored.status != "connected":
            return None
        access = PortalAccess(engine, source_id, stored.id, clock)
        expired = effective_status(stored, clock()) == "expired"
    if expired:
        access.reject("expired")
        return None
    return access
