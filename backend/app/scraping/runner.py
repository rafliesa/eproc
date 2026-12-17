"""Run one source check. All connections share the same scope and resource budget."""

from time import monotonic, sleep
from urllib.parse import urldefrag

from app.modules.tender_types import CheckResult
from app.scraping.browser import render_page
from app.scraping.discovery import discover
from app.scraping.http_types import Document, FetchError
from app.scraping.transport import SafeFetcher

MAX_REQUESTS = 100
MAX_BYTES = 32 * 1024 * 1024
MAX_SECONDS = 90
MIN_INTERVAL = 0.35


class PortalSession:
    def __init__(self, url: str):
        self.client = SafeFetcher(url)
        self.remaining = MAX_REQUESTS
        self.bytes_left = MAX_BYTES
        self.deadline = monotonic() + MAX_SECONDS
        self.next_request = 0.0
        self.initial: Document | None = None

    def fetch(self, url: str) -> Document:
        if self.initial and urldefrag(url).url == urldefrag(self.initial.url).url:
            return self.initial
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
        doc = self.client(url)
        self.bytes_left -= len(doc.body)
        if self.bytes_left < 0:
            raise FetchError("size_limit")
        return doc


def check_portal(url: str) -> CheckResult:
    try:
        session = PortalSession(url)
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
    )
