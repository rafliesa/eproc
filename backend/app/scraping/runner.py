"""Run one source check. All connections share the same scope and resource budget."""

from collections.abc import Sequence
from dataclasses import replace
from time import monotonic, sleep
from typing import Literal
from urllib.parse import urldefrag

from app.modules.portal_access import PortalAccess
from app.modules.tender_types import CheckResult
from app.scraping.browser import render_page
from app.scraping.discovery import HTML_TYPES, discover
from app.scraping.http_types import Document, FetchError
from app.scraping.rules import RuleCandidate
from app.scraping.table import _access_required, _document, _verification_required
from app.scraping.transport import SafeFetcher

MAX_REQUESTS = 100
MAX_BYTES = 32 * 1024 * 1024
MAX_SECONDS = 90
MIN_INTERVAL = 0.35


def _lock(doc: Document) -> Literal["login", "verification", "denied"] | None:
    if doc.status in (401, 403):
        return "login" if doc.status == 401 else "denied"
    if doc.content_type not in HTML_TYPES:
        return None
    page = _document(doc.text)
    if _verification_required(page):
        return "verification"
    return "login" if _access_required(page) else None


class CrawlSession:
    def __init__(self, url: str, access: PortalAccess | None = None):
        self.client = SafeFetcher(url)
        self.access = access
        self.remaining = MAX_REQUESTS
        self.bytes_left = MAX_BYTES
        self.deadline = monotonic() + MAX_SECONDS
        self.next_request = 0.0
        self.initial: Document | None = None

    def fetch(self, url: str) -> Document:
        if self.initial and urldefrag(url).url == urldefrag(self.initial.url).url:
            return self.initial
        try:
            doc = self._get(url)
        except FetchError as exc:
            # Some portals send anonymous visitors to a separate sign-in host.
            if str(exc) != "outside_source" or (cookie := self._cookie()) is None:
                raise
            doc = None
        else:
            if _lock(doc) is None or (cookie := self._cookie()) is None:
                return doc
        private = self._get(url, cookie)
        lock = _lock(private)
        if lock is None:
            return replace(private, authenticated=True)
        if lock != "denied":
            # Stop at once. Only the user may sign in again or finish verification.
            self.access.reject(
                "expired" if lock == "login" else "verification_required"
            )
            self.access = None
        return doc or private

    def _cookie(self) -> str | None:
        return self.access.cookie() if self.access else None

    def _get(self, url: str, cookie: str | None = None) -> Document:
        now = monotonic()
        if (
            self.remaining <= 0
            or self.bytes_left <= 0
            or max(now, self.next_request) >= self.deadline
        ):
            raise FetchError("request_limit")
        if self.next_request > now:
            sleep(self.next_request - now)
        self.remaining -= 1
        self.next_request = monotonic() + MIN_INTERVAL
        doc = self.client(url, cookie) if cookie else self.client(url)
        self.bytes_left -= len(doc.body)
        if self.bytes_left < 0:
            raise FetchError("size_limit")
        return doc


def check_portal(
    url: str,
    access: PortalAccess | None = None,
    rules: Sequence[RuleCandidate] = (),
) -> CheckResult:
    try:
        session = CrawlSession(url, access)
        session.initial = session.fetch(url)
    except FetchError as exc:
        reasons = {
            "unsafe_address": "Tujuan koneksi tidak diizinkan.",
            "outside_source": "Pengalihan di luar cakupan portal.",
            "fetch_timeout": "Portal melewati batas waktu.",
            "response_too_large": "Ukuran halaman melebihi batas.",
        }
        return CheckResult(
            status="failed",
            items=[],
            reason=reasons.get(str(exc), "Halaman awal portal tidak dapat diakses."),
        )
    # Discovery follows the effective location, including a same-host TLS upgrade.
    # The original URL stays on the Source record.
    return discover(
        session.initial.url,
        session.fetch,
        lambda target: render_page(target, session.fetch),
        rules,
    )
