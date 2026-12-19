"""Run one source check. All connections share the same scope and resource budget."""

import json
import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from time import monotonic, sleep
from typing import Literal
from urllib.parse import urldefrag, urlsplit
from zoneinfo import ZoneInfo

from app.modules.portal_access import PortalAccess
from app.modules.tender_links import BANK_JATIM
from app.modules.tender_types import CheckResult
from app.scraping import feeds
from app.scraping.browser import render_page
from app.scraping.discovery import HTML_TYPES, discover
from app.scraping.http_types import Document, FetchError
from app.scraping.rules import RuleCandidate
from app.scraping.table import _access_required, _document, _verification_required
from app.scraping.transport import SafeFetcher

MAX_REQUESTS = 220
logger = logging.getLogger(__name__)
MAX_BYTES = 32 * 1024 * 1024
MAX_SECONDS = 180
MIN_INTERVAL = 0.35
# A browser loads a page's own files in parallel. Keep them closer together.
RESOURCE_INTERVAL = 0.05
BLANK_PAUSE = 3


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
        self.origin = urlsplit(url).netloc
        self.list_rejected = False
        self.public_result: CheckResult | None = None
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
            try:
                doc = self._get(url)
            except FetchError as transient:
                if (
                    self.access is not None
                    or self.origin != "phc.co.id"
                    or not url.startswith(
                        (
                            "https://phc.co.id/images/",
                            "https://phc.co.id/news-room/procurement/",
                        )
                    )
                    or str(transient)
                    not in {
                        "fetch_timeout",
                        "network_failed",
                        "http_502",
                        "http_503",
                        "http_504",
                    }
                ):
                    raise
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

    def close(self) -> None:
        if close := getattr(self.client, "close", None):
            close()

    def _cookie(self) -> str | None:
        return self.access.cookie() if self.access else None

    def resource(
        self, method: str, url: str, body: bytes | None, headers: Mapping[str, str]
    ) -> Document:
        """Serve a rendered page. Vendor sessions stay limited to same-host reads."""
        load = getattr(self.client, "resource", None)
        if self.access is not None or load is None:
            if method != "GET":
                raise FetchError("method_not_allowed")
            return self.fetch(url)
        self.client.check_resource(method, url)
        if (
            self.initial
            and self.initial.url == feeds.PELINDO
            and not self.initial.authenticated
            and method == "GET"
            and url.startswith(feeds.PELINDO_API + "?pageNumber=1&pageSize=10&tahun=")
        ):

            def get_page(number: int) -> Document:
                target = url.replace("?pageNumber=1&", f"?pageNumber={number}&")
                self.client.check_resource(method, target)
                return self._send(
                    lambda: load(method, target, body, headers), RESOURCE_INTERVAL
                )

            response = get_page(1)
            self.public_result = feeds.pelindo_result(response, get_page)
            return response
        if (
            method == "POST"
            and url == "https://www.ungm.org/Public/Notice/Search"
            and body
        ):
            # The site accepts its native page size. Keep page one on any later failure.
            try:
                query = json.loads(body)
            except (ValueError, RecursionError):
                query = None
            if (
                isinstance(query, dict)
                and query.get("PageIndex") == 0
                and query.get("PageSize") == 15
            ):
                first = self._send(
                    lambda: load(method, url, body, headers), RESOURCE_INTERVAL
                )
                selector = ".notice-table[data-noticeid]"
                if (
                    first.status != 200
                    or first.content_type != "text/html"
                    or first.authenticated
                ):
                    return first
                first_ids = {
                    a.attributes["data-noticeid"]
                    for a in _document(first.text).css(selector)
                }
                if len(first_ids) != 15:
                    return first
                next_body = json.dumps(
                    {**query, "PageIndex": 1}, separators=(",", ":")
                ).encode()
                try:
                    second = self._send(
                        lambda: load(method, url, next_body, headers), MIN_INTERVAL
                    )
                except FetchError:
                    return first
                if (
                    second.status != 200
                    or second.content_type != "text/html"
                    or second.authenticated
                ):
                    return first
                extra = [
                    a.html
                    for a in _document(second.text).css(selector)
                    if a.attributes["data-noticeid"] not in first_ids
                ]
                return replace(first, body=first.body + "".join(extra[:15]).encode())
        try:
            doc = self._send(
                lambda: load(method, url, body, headers), RESOURCE_INTERVAL
            )
            if url == "https://promiseterbuka.ut.ac.id/api/sidapet" and (
                doc.status in (401, 403)
                or b"<title>request rejected</title>" in doc.body[:512].lower()
            ):
                self.list_rejected = True
            return doc
        except FetchError as exc:
            target = urlsplit(url)
            if (
                str(exc) == "network_failed"
                and method == "GET"
                and target.scheme == "https"
                and target.netloc == self.origin
                and target.path.startswith("/_next/static/chunks/")
                and target.path.endswith(".js")
            ):
                return self._get(url)
            raise

    def _get(self, url: str, cookie: str | None = None) -> Document:
        def load() -> Document:
            return self.client(url, cookie) if cookie else self.client(url)

        doc = self._send(load, MIN_INTERVAL)
        # Rotate past empty Bank Jatim articles; still retry the public lists.
        bank_article = url.startswith(BANK_JATIM + "/") and not url.startswith(
            BANK_JATIM + "/archive/"
        )
        if (
            doc.status == 200
            and not doc.body.strip()
            and doc.content_type == "text/html"
            and not bank_article
        ):
            # An overloaded portal sometimes answers 200 without a page.
            sleep(BLANK_PAUSE)
            doc = self._send(load, MIN_INTERVAL)
        return doc

    def _send(self, load: Callable[[], Document], interval: float) -> Document:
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
        self.next_request = monotonic() + interval
        doc = load()
        self.bytes_left -= len(doc.body)
        if self.bytes_left < 0:
            raise FetchError("size_limit")
        return doc


def _iom_alternative(known: Mapping[str, str]) -> CheckResult | None:
    # Use UNGM's own anonymous browser session for both public search tabs.
    session = CrawlSession(feeds.IOM_UNGM)
    items = {}
    pages = 0

    def resource(method, url, body, headers):
        nonlocal pages
        if (
            method != "POST"
            or url != "https://www.ungm.org/Public/Notice/Search"
            or not body
        ):
            return session.resource(method, url, body, headers)
        try:
            query = json.loads(body)
        except (ValueError, RecursionError):
            raise FetchError("invalid_response") from None
        if (
            not isinstance(query, dict)
            or query.get("Agencies") != [2795]
            or query.get("PageIndex") != 0
        ):
            raise FetchError("invalid_response")
        query["Countries"] = [2387]
        first = session.resource(method, url, json.dumps(query).encode(), headers)
        for item in feeds.iom_rows(first, True):
            items[item.official_url] = item
        if first.status != 200 or first.authenticated:
            return first
        pages += 1
        since = f"01-Jan-{datetime.now(ZoneInfo('Asia/Jakarta')).year - 1}"
        query.update(
            IsActive=False, PublishedFrom=since, DeadlineFrom=since, SortAscending=False
        )
        try:
            archive = session.resource(method, url, json.dumps(query).encode(), headers)
            if archive.status == 200:
                pages += 1
            for item in feeds.iom_rows(archive, False):
                items.setdefault(item.official_url, item)
        except FetchError:
            pass
        return first

    try:
        session.initial = session.fetch(feeds.IOM_UNGM)
        if session.initial.status == 200 and not _lock(session.initial):
            render_page(feeds.IOM_UNGM, session.fetch, resource)
            feeds.read_iom_details(list(items.values()), session.fetch, known)
    except FetchError:
        pass
    finally:
        session.close()
    if items:
        return CheckResult(
            status="partial",
            items=list(items.values()),
            pages=pages,
            list_url=feeds.IOM_UNGM,
            reason="Situs IOM Indonesia tidak terbaca. Hanya pengumuman IOM untuk Indonesia di UNGM yang terverifikasi.",
        )
    return None


def check_portal(
    url: str,
    access: PortalAccess | None = None,
    rules: Sequence[RuleCandidate] = (),
    known: Mapping[str, str] | None = None,
    *,
    bank_pdfs: Mapping[str, str] | None = None,
) -> CheckResult:
    # The vendor portal publishes the public list under “Pengumuman Tender”.
    # Never forward the original host's session or learned rules to another host.
    if url == "https://www.antam.com/id/e-procurement" and access is None:
        url = "https://eproc.antam.com/escmextranet/eprocannounce.aspx"
        rules = ()
    try:
        session = CrawlSession(url, access)
    except FetchError:
        return CheckResult(status="failed", items=[], reason="URL portal tidak valid.")
    try:
        if url != BANK_JATIM or access is not None:
            bank_pdfs = None
        result = _check(session, url, rules, known, bank_pdfs)
        if (
            url == feeds.IOM
            and access is None
            and not result.items
            and result.status in {"failed", "access_required"}
        ):
            result = _iom_alternative(known or {}) or result
        if (
            url == BANK_JATIM
            and access is None
            and result.status == "failed"
            and not result.items
            and (session.initial is None or session.initial.status == 200)
        ):
            # The bank links to an independent annual archive on each detail page.
            year = datetime.now(ZoneInfo("Asia/Jakarta")).year
            archive = f"{url}/archive/{year}"
            alternative = discover(
                archive, session.fetch, known=known, bank_pdfs=bank_pdfs
            )
            if alternative.items:
                result = alternative.model_copy(
                    update={
                        "status": "partial",
                        "reason": f"Daftar utama tidak tersedia. Hanya arsip resmi tahun {year} yang diperiksa.",
                    }
                )
        logger.info(
            "Portal %s: HTTP %s, hasil %s, paket %d.",
            urlsplit(url).hostname,
            session.initial.status if session.initial else "-",
            result.status,
            len(result.items),
        )
        return result
    finally:
        session.close()


def _check(
    session: CrawlSession,
    url: str,
    rules: Sequence[RuleCandidate],
    known: Mapping[str, str] | None = None,
    bank_pdfs: Mapping[str, str] | None = None,
) -> CheckResult:
    try:
        try:
            session.initial = session.fetch(url)
        except FetchError as error:
            if session.access or str(error) not in {
                "fetch_timeout",
                "network_failed",
                "dns_failed",
                "http_502",
                "http_503",
                "http_504",
            }:
                raise
            if str(error) == "dns_failed" or str(error).startswith("http_5"):
                sleep(2)
            session.initial = session.fetch(url)
    except FetchError as exc:
        if str(exc) == "verification_required":
            return CheckResult(
                status="access_required",
                items=[],
                reason="Firewall portal meminta verifikasi browser.",
            )
        reasons = {
            "unsafe_address": "Tujuan koneksi tidak diizinkan.",
            "outside_source": "Pengalihan di luar cakupan portal.",
            "invalid_redirect": "Pengalihan portal tidak valid atau berulang.",
            "fetch_timeout": "Portal melewati batas waktu.",
            "dns_failed": "DNS portal tidak dapat diakses.",
            "network_failed": "Koneksi portal terputus.",
            "http_status": "Server portal mengembalikan status HTTP yang tidak didukung.",
            "http_502": "Server perantara portal bermasalah (HTTP 502).",
            "http_503": "Layanan portal sementara tidak tersedia (HTTP 503).",
            "http_503_retry_after": "Layanan portal sementara tidak tersedia (HTTP 503) dan meminta jeda sebelum dicoba lagi.",
            "http_504": "Server perantara portal melewati batas waktu (HTTP 504).",
            "response_too_large": "Ukuran halaman melebihi batas.",
        }
        return CheckResult(
            status="failed",
            items=[],
            reason=reasons.get(str(exc), "Halaman awal portal tidak dapat diakses."),
        )
    if (
        session.access is None
        and session.initial.status == 200
        and not session.initial.authenticated
    ):
        if (
            session.initial.url
            in {feeds.ANCOL, feeds.ANCOL + "?AspxAutoDetectCookieSupport=1"}
            and b"isReadOnly = 'True'" in session.initial.body
            and (result := feeds.ancol_announcements(session.resource))
        ):
            return result
        if session.initial.url == feeds.BI:
            session.initial = feeds.expand_bi(session.initial, session.resource)
        if urldefrag(session.initial.url).url == feeds.CIVD and (
            result := feeds.civd_announcements(session.resource)
        ):
            return result
        if session.initial.url == feeds.MRT and (
            result := feeds.mrt_announcements(
                session.initial, session.resource, session.fetch
            )
        ):
            return result
        if session.initial.url == feeds.NTB and (
            result := feeds.ntb_announcements(session.resource)
        ):
            return result
    if (
        session.initial.url == feeds.KAI
        and session.initial.status == 200
        and session.access is None
        and not session.initial.authenticated
        and b"lelangTable" in session.initial.body
    ):
        if result := feeds.kai_announcements(session.resource):
            return result
    if (
        session.initial.url in {feeds.PLN, feeds.VALE}
        and session.initial.status == 200
        and session.access is None
    ):
        if result := feeds.public_listing(session.initial.url, session.resource):
            return result
    if (
        session.initial.url in feeds.ENDPOINTS
        and session.initial.status == 200
        and session.access is None
    ):
        if result := feeds.announcements(session.initial.url, session.fetch):
            return result
    if (
        url == "https://eproc.antam.com/escmextranet/eprocannounce.aspx"
        and session.initial.status == 200
    ):
        page = _document(session.initial.text)
        if all(
            (node := page.css_first(selector)) is not None
            and node.text(strip=True).casefold() == "data tidak ada"
            for selector in ("#lblPQEmpty", "#lblRegEmpty")
        ):
            return CheckResult(status="complete", pages=1, list_url=url, items=[])
    if (
        session.initial.url in feeds.CARD_PAGERS
        and session.access is None
        and session.initial.status == 200
        and not session.initial.authenticated
    ):
        session.initial = feeds.expand_cards(session.initial, session.resource)
    # Discovery follows the effective location, including a same-host TLS upgrade.
    # The original URL stays on the Source record.
    result = discover(
        session.initial.url,
        session.fetch,
        lambda target: render_page(target, session.fetch, session.resource),
        rules,
        known,
        bank_pdfs=bank_pdfs,
    )
    if session.public_result and len(session.public_result.items) >= len(result.items):
        return session.public_result
    # When a Next.js chunk fails, the browser may never reach the data request.
    # Confirm an explicit rejection before reporting an access restriction.
    if (
        url == "https://promiseterbuka.ut.ac.id/pengumuman"
        and result.status == "failed"
        and session.access is None
        and not session.list_rejected
    ):
        try:
            session.resource(
                "GET", "https://promiseterbuka.ut.ac.id/api/sidapet", None, {}
            )
        except FetchError:
            pass
    if session.list_rejected and not result.items:
        return CheckResult(
            status="access_required",
            items=[],
            reason="Portal menolak permintaan data pengumuman.",
        )
    return result
