"""Password and browser sessions for the single internal user."""

import base64
import hashlib
import hmac
import secrets
from collections import defaultdict, deque
from datetime import datetime, timedelta
from threading import Lock
from time import monotonic

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AppAccount, AppSession

SESSION_LIFETIME = timedelta(days=7)
MIN_PASSWORD = 12
MAX_PASSWORD = 1024
ACCOUNT_ID = 1
# Each derivation needs about 32 MiB, so concurrent logins wait for one another.
SCRYPT = {"n": 2**15, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024}
_hashing = Lock()


class LoginLimiter:
    """Limit attempts per client. The API runs as a single process."""

    def __init__(self, attempts: int = 5, window: float = 300, clients: int = 1000):
        self.attempts, self.window, self.clients = attempts, window, clients
        self._log: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def allow(self, client: str) -> bool:
        now = monotonic()
        with self._lock:
            if client not in self._log and len(self._log) >= self.clients:
                self._log = defaultdict(
                    deque,
                    {
                        key: log
                        for key, log in self._log.items()
                        if now - log[-1] < self.window
                    },
                )
                if len(self._log) >= self.clients:
                    return False
            log = self._log[client]
            while log and now - log[0] >= self.window:
                log.popleft()
            if len(log) >= self.attempts:
                return False
            # Reserve the attempt first so parallel requests cannot exceed the limit.
            log.append(now)
            return True

    def clear(self, client: str) -> None:
        with self._lock:
            self._log.pop(client, None)


def _derive(password: str, salt: bytes) -> bytes:
    with _hashing:
        return hashlib.scrypt(password.encode(), salt=salt, **SCRYPT)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def set_password(session: Session, password: str) -> None:
    if not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
        raise ValueError(f"Kata sandi minimal {MIN_PASSWORD} karakter.")
    salt = secrets.token_bytes(16)
    stored = (
        base64.b64encode(salt) + b"$" + base64.b64encode(_derive(password, salt))
    ).decode()
    session.merge(AppAccount(id=ACCOUNT_ID, password_hash=stored))
    # A new password signs out every browser.
    session.execute(delete(AppSession))


def has_password(session: Session) -> bool:
    return session.get(AppAccount, ACCOUNT_ID) is not None


def verify_password(session: Session, password: str) -> bool:
    account = session.get(AppAccount, ACCOUNT_ID)
    if account is None:
        return False
    salt, expected = map(base64.b64decode, account.password_hash.split("$"))
    return hmac.compare_digest(_derive(password, salt), expected)


def open_session(session: Session, now: datetime) -> str:
    session.execute(delete(AppSession).where(AppSession.expires_at <= now))
    token = secrets.token_urlsafe(32)
    session.add(
        AppSession(token_hash=_token_hash(token), expires_at=now + SESSION_LIFETIME)
    )
    return token


def is_signed_in(session: Session, token: str, now: datetime) -> bool:
    return (
        session.scalar(
            select(AppSession.token_hash).where(
                AppSession.token_hash == _token_hash(token),
                AppSession.expires_at > now,
            )
        )
        is not None
    )


def close_session(session: Session, token: str) -> None:
    session.execute(
        delete(AppSession).where(AppSession.token_hash == _token_hash(token))
    )
