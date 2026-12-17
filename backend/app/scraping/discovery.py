"""Discover and check a bounded, same-origin public tender list."""

import re
from collections import deque
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from html import escape
from itertools import islice
from time import monotonic
from typing import Literal
from urllib.parse import urljoin, urlsplit

import pymupdf
from selectolax.lexbor import LexborHTMLParser, LexborNode

from app.modules.sources import validate_url
from app.modules.tender_types import CheckResult, PageSample, PortalLink, TenderData
from app.scraping.http_types import Document, FetchError
from app.scraping.rules import RuleCandidate, SourceRule, make_sample
from app.scraping.table import (
    DATE_FIELDS,
    DetailAccessRequired,
    _access_required,
    _detail_fields,
    _document,
    _normalized,
    _origin,
    _text,
    _values,
    parse_table,
)

MAX_PAGES = 20
MAX_ROUTE_DEPTH = 3
MAX_ROUTE_LINKS = 8
MAX_REQUESTS = 80
MAX_SECONDS = 60
MAX_BYTES = 5 * 1024 * 1024
MAX_LINKS = 8
MAX_ARTICLES = 40
MAX_PDF_PAGES = 15
MAX_TEXT = 12_000
HTML_TYPES = {"text/html", "application/xhtml+xml"}
LIST_LINK = re.compile(
    r"\b(?:daftar\s+(?:lelang|tender|pengadaan|paket)|"
    r"(?:paket|pengumuman)\s+(?:lelang|tender|pengadaan)|"
    r"procurement\s+opportunities)\b"
)
LIST_LABELS = {"pengadaan", "tender", "lelang", "procurement", "procurment"}
TENDER = re.compile(
    r"\b(?:lelang|tender|pengadaan|procurement|procurment|pemilihan)\b", re.I
)
EXCLUDE = re.compile(r"\b(?:pemenang|pembatalan|dibatalkan|award notice)\b", re.I)
SCHEDULE = re.compile(r"\b(?:jadwal|schedule|timeline)\b")
KAK = re.compile(r"\b(?:kak|kerangka acuan kerja|terms? of reference|tor)\b", re.I)
NEXT = {
    "next",
    "next page",
    "selanjutnya",
    "berikutnya",
    "halaman berikutnya",
    "›",
    "»",
    "→",
}
EMPTY = {"tidak ada tender", "tidak ada lelang", "tidak ada paket", "belum ada paket"}
LOADING = {"memuat", "memuat data", "loading"}


def _media(document: Document) -> str:
    return document.content_type.partition(";")[0].strip().lower()


def _link(base: str, href: str) -> str | None:
    if not href.strip() or href.lstrip().startswith("#"):
        return None
    if any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in href):
        return None
    try:
        target = validate_url(urljoin(base, href.strip())).original
        if _origin(target) == _origin(base):
            return target
    except ValueError:
        pass
    return None


def _key(url: str) -> tuple:
    parts = urlsplit(url)
    return _origin(url), parts.path or "/", parts.query, parts.fragment


def _label(link: LexborNode) -> str:
    return (
        _text(link)
        or link.attributes.get("aria-label")
        or link.attributes.get("title", "")
    )


LinkKind = Literal["schedule", "kak", "attachment"]
ScheduleFields = tuple[dict, dict[str, str]]
Attachment = tuple[str | None, bool, ScheduleFields | None]


def _attachment_kind(anchor: LexborNode) -> LinkKind | None:
    path = anchor.attributes["href"].partition("?")[0]
    name = f"{_label(anchor)} {re.sub(r'[-_/]', ' ', path)}".casefold()
    if SCHEDULE.search(name):
        return "schedule"
    if KAK.search(name):
        return "kak"
    if re.search(r"\.pdf(?:[?#]|$)|\b(?:lampiran|attachment)\b", name):
        return "attachment"
    return None


def _route_links(page: LexborHTMLParser, base: str) -> Iterator[str]:
    for anchor in page.css("a[href]"):
        label = _normalized(_label(anchor))
        if (label in LIST_LABELS or LIST_LINK.search(label)) and not EXCLUDE.search(
            label
        ):
            if (target := _link(base, anchor.attributes["href"])) is not None:
                yield target


def _next_link(page: LexborHTMLParser, base: str) -> tuple[bool, str | None]:
    for anchor in page.css(
        "a[rel~='next'], link[rel~='next'], a[href], .pagination button"
    ):
        attributes = anchor.attributes
        label = attributes.get("aria-label") or _label(anchor)
        if "next" not in attributes.get("rel", "").lower().split():
            if _normalized(label) not in NEXT:
                continue
        if (
            attributes.get("aria-disabled") == "true"
            or "disabled" in attributes
            or "disabled" in attributes.get("class", "").split()
            or anchor.parent
            and "disabled" in anchor.parent.attributes.get("class", "").split()
        ):
            continue
        return True, _link(base, attributes.get("href", ""))
    for pagination in page.css(
        ".pagination, nav[aria-label='Pagination'], nav[aria-label='Paginasi']"
    ):
        current = pagination.css_first("[aria-current='page'], .active, .current")
        if (
            current is None
            or not (number := _text(current)).isdecimal()
            or len(number) > 8
        ):
            continue
        for anchor in pagination.css("a[href]"):
            if _text(anchor) == str(int(number) + 1):
                return True, _link(base, anchor.attributes["href"])
    return False, None


def _article_fields(page: LexborHTMLParser, base: str, title: str) -> dict:
    fields = _detail_fields(page)
    body = page.css_first("article, .entry-content, .post-content, main")
    if body is None:
        return fields
    summary = " ".join(filter(None, map(_text, body.css("p"))))[:MAX_TEXT]
    path = re.sub(r"[-_/]", " ", urlsplit(base).path)
    relevant = TENDER.search(f"{title} {summary} {path}") or KAK.search(
        " ".join(_label(link) for link in body.css("a[href]"))
    )
    if relevant and not EXCLUDE.search(title) and summary:
        fields.setdefault("description", ("Uraian", summary))
    return fields


def _article_items(page: LexborHTMLParser, base: str) -> Iterator[tuple[str, str]]:
    heading = page.css_first("h1")
    path = re.sub(r"[-_/]", " ", urlsplit(base).path)
    context = f"{_text(heading) if heading else ''} {path}"
    for card in page.css("article, .post, .entry"):
        title_link = card.css_first("h2 a[href], h3 a[href], a[rel='bookmark'][href]")
        if title_link is None:
            continue
        title = _label(title_link)
        if not title or EXCLUDE.search(title) or EXCLUDE.search(context):
            continue
        if not TENDER.search(f"{title} {context}"):
            continue
        url = _link(base, title_link.attributes["href"])
        if url is not None and _key(url) != _key(base):
            yield title, url


@dataclass
class _Page:
    document: Document
    markup: LexborHTMLParser
    result: CheckResult


class _Discovery:
    def __init__(
        self,
        source: str,
        fetch: Callable[[str], Document],
        render: Callable[[str], Document] | None,
        rules: Sequence[RuleCandidate] = (),
    ):
        self.rules = rules
        self.rule: SourceRule | None = None
        self.rule_id: str | None = None
        self.rejected_rules: list[str] = []
        self.origin = _origin(source)
        self.fetch = fetch
        self.render = render
        self.remaining = MAX_REQUESTS
        self.deadline = monotonic() + MAX_SECONDS
        self.cache: dict[tuple, Document] = {}
        self.attachment_cache: dict[tuple, Attachment] = {}

    def _read(self, url: str, *, rendered: bool = False) -> Document:
        key = _key(url), rendered
        if key in self.cache:
            return self.cache[key]
        loader = self.render if rendered else self.fetch
        if loader is None or self.remaining <= 0 or monotonic() >= self.deadline:
            raise FetchError("Batas penelusuran tercapai.")
        if _link(url, url) is None or _origin(url) != self.origin:
            raise FetchError("Tujuan di luar cakupan.")
        self.remaining -= 1
        try:
            document = loader(url)
            if (
                _link(url, document.url) is None
                or _origin(document.url) != self.origin
                or len(document.body) > MAX_BYTES
            ):
                raise ValueError
        except Exception:
            raise FetchError("Halaman tidak dapat diakses.") from None
        self.cache[key] = document
        self.cache[(_key(document.url), rendered)] = document
        return document

    def _html(
        self, url: str, *, rendered: bool = False
    ) -> tuple[Document, LexborHTMLParser]:
        document = self._read(url, rendered=rendered)
        if document.status in {401, 403}:
            raise DetailAccessRequired
        if not 200 <= document.status < 300 or _media(document) not in HTML_TYPES:
            raise FetchError("Halaman HTML tidak tersedia.")
        page = _document(document.text)
        if _access_required(page):
            raise DetailAccessRequired
        return document, page

    def _table_detail(self, url: str) -> str:
        document, page = self._html(url)
        heading = page.css_first("article h1, main h1")
        if heading is not None and not _detail_fields(page):
            fields = _article_fields(page, document.url, _text(heading))
            if description := fields.get("description"):
                return f"<dl><dt>Uraian</dt><dd>{escape(description[1])}</dd></dl>"
        return document.text

    def _article(
        self,
        title: str,
        url: str,
        detail: tuple[Document, LexborHTMLParser] | None = None,
    ) -> TenderData:
        item = TenderData(
            title=title,
            source_status="",
            official_url=url,
            detail_status="unavailable",
            evidence={
                "official_url": f"{'Artikel' if detail else 'Daftar'} · {url}",
                "title": f"Daftar · Judul: {title}",
            },
        )
        try:
            document, page = detail or self._html(url)
        except DetailAccessRequired:
            item.detail_status = "access_required"
            return item
        except FetchError:
            return item

        values, malformed = _values(
            _article_fields(page, document.url, title), "Artikel", item.evidence
        )
        values.pop("title", None)
        attached = any(
            _attachment_kind(anchor)
            for anchor in page.css("article a[href], .entry-content a[href]")
        )
        if values or attached:
            item = item.model_copy(update=values)
            item.detail_status = "available" if not malformed else "unavailable"
        return item

    def _page(
        self,
        url: str,
        *,
        follow_routes: bool = False,
        rendered: bool = False,
    ) -> tuple[_Page, list[str]]:
        document, page = self._html(url, rendered=rendered)
        result = parse_table(document.text, document.url, self._table_detail)
        routes = []
        loading = page.css_first("[aria-busy='true']") or any(
            _normalized(_text(node)) in LOADING
            for node in page.css("[role='status'], td, [data-loading]")
        )
        if loading and not result.items:
            result = CheckResult(
                status="failed", items=[], reason="Daftar masih dimuat."
            )
            return _Page(document, page, result), routes
        if result.status == "failed":
            cards = list(islice(_article_items(page, document.url), MAX_ARTICLES + 1))
            if not cards and follow_routes:
                routes = list(
                    islice(
                        dict.fromkeys(_route_links(page, document.url)), MAX_ROUTE_LINKS
                    )
                )
            if not routes:
                article_items = [
                    self._article(title, target)
                    for title, target in cards[:MAX_ARTICLES]
                ]
                heading = page.css_first("article h1, .entry-content h1, main h1")
                title = _text(heading) if heading is not None else ""
                if (
                    not article_items
                    and not _next_link(page, document.url)[0]
                    and title
                    and not EXCLUDE.search(title)
                    and (
                        _article_fields(page, document.url, title).get("description")
                        or any(
                            _attachment_kind(anchor) in {"kak", "schedule"}
                            for anchor in page.css(
                                "article a[href], .entry-content a[href]"
                            )
                        )
                    )
                ):
                    if rendered:
                        self.cache[(_key(document.url), False)] = document
                    article_items = [
                        self._article(title, document.url, (document, page))
                    ]
                if article_items:
                    complete = len(cards) <= MAX_ARTICLES and all(
                        item.detail_status == "available" for item in article_items
                    )
                    result = CheckResult(
                        status="complete" if complete else "partial",
                        items=article_items,
                    )
                elif any(
                    _normalized(_text(node)) in EMPTY
                    for node in page.css("[role='status'], [data-empty]")
                ):
                    result = CheckResult(status="complete", items=[])
        return _Page(document, page, result), routes

    def _list(self, source: str) -> _Page:
        queue = deque([(source, 0)])
        visited = set()
        locked = False
        depth_limited = False
        while queue and len(visited) < MAX_ROUTE_LINKS + 1:
            url, depth = queue.popleft()
            key = _key(url)
            if key in visited:
                continue
            visited.add(key)
            try:
                page, routes = self._page(url, follow_routes=True)
                if page.result.status != "failed":
                    return page
                if not routes and self.render is not None:
                    page, routes = self._page(url, follow_routes=True, rendered=True)
                    if page.result.status != "failed":
                        return page
            except DetailAccessRequired:
                locked = True
                continue
            except FetchError:
                continue
            routes = [route for route in routes if _key(route) not in visited]
            if depth >= MAX_ROUTE_DEPTH:
                depth_limited |= bool(routes)
            else:
                queue.extend((route, depth + 1) for route in routes)
        if locked:
            raise DetailAccessRequired
        if queue or depth_limited:
            raise FetchError("Batas penemuan daftar tercapai.")
        raise FetchError("Rute daftar tender tidak terkonfirmasi.")

    def _rule_page(self, url: str, rule: SourceRule) -> _Page:
        """Read a list page with declarative selectors instead of known patterns."""
        for rendered in (False, True) if self.render else (False,):
            if rule.rows is None:
                page, _ = self._page(url, rendered=rendered)
            else:
                document, markup = self._html(url, rendered=rendered)
                page = _Page(document, markup, self._rule_items(document, markup, rule))
            if page.result.status != "failed":
                return page
        raise FetchError("Aturan pembacaan tidak cocok dengan halaman.")

    def _rule_items(
        self, document: Document, markup: LexborHTMLParser, rule: SourceRule
    ) -> CheckResult:
        items = []
        skipped = False
        rows = markup.css(rule.rows)
        for row in rows[:MAX_ARTICLES]:
            title = row.css_first(rule.title)
            anchor = row if row.tag == "a" else row.css_first(rule.link)
            url = (
                _link(document.url, anchor.attributes.get("href") or "")
                if anchor
                else None
            )
            if title is None or not _text(title) or url is None:
                skipped = True
                continue
            item = self._article(_text(title), url)
            code = row.css_first(rule.code) if rule.code else None
            if code is not None and _text(code) and item.code is None:
                item.code = _text(code)
                item.evidence["code"] = f"Daftar · Kode: {item.code}"
            items.append(item)
        if not items:
            return CheckResult(status="failed", items=[], reason="Baris tidak ada.")
        complete = (
            not skipped
            and len(rows) <= MAX_ARTICLES
            and all(item.detail_status == "available" for item in items)
        )
        return CheckResult(status="complete" if complete else "partial", items=items)

    def _apply_rules(self) -> _Page | None:
        for candidate in self.rules:
            try:
                page = self._rule_page(candidate.rule.list_url, candidate.rule)
            except (DetailAccessRequired, FetchError):
                page = None
            # A new proposal must also lead to at least one readable detail page.
            if page is not None and (
                candidate.proven
                or any(item.detail_status == "available" for item in page.result.items)
            ):
                self.rule, self.rule_id = candidate.rule, candidate.id
                return page
            self.rejected_rules.append(candidate.id)
        return None

    def _sample(self, source: str) -> PageSample | None:
        targets = [
            candidate.rule.list_url
            for candidate in self.rules
            if candidate.rule.rows is None
        ]
        for url in [*targets, source]:
            for rendered in (True, False):
                document = self.cache.get((_key(url), rendered))
                if (
                    document is not None
                    and document.status == 200
                    and _media(document) in HTML_TYPES
                ):
                    return make_sample(document)
        return None

    def _next(self, page: _Page) -> tuple[bool, str | None]:
        url = page.document.url
        if self.rule is not None and self.rule.next:
            anchor = page.markup.css_first(self.rule.next)
            if anchor is None or "disabled" in anchor.attributes.get("class", ""):
                return False, None
            return True, _link(url, anchor.attributes.get("href") or "")
        return _next_link(page.markup, url)

    def _attachment(self, kind: LinkKind, url: str) -> Attachment:
        key = kind, _key(url)
        if key in self.attachment_cache:
            return self.attachment_cache[key]
        result = self._read_attachment(kind, url)
        self.attachment_cache[key] = result
        return result

    def _read_attachment(self, kind: LinkKind, url: str) -> Attachment:
        try:
            document = self._read(url)
            if not 200 <= document.status < 300:
                return None, False, None
            if _media(document) == "application/pdf" and document.body.startswith(
                b"%PDF-"
            ):
                text, complete = _pdf_text(document.body, self.deadline)
                return text, complete, None
            if kind == "schedule" and _media(document) in HTML_TYPES:
                page = _document(document.text)
                if not _access_required(page):
                    evidence = {}
                    values, malformed = _values(
                        {
                            name: pair
                            for name, pair in _detail_fields(page).items()
                            if name in DATE_FIELDS
                        },
                        "Jadwal",
                        evidence,
                    )
                    content = page.css_first("main, article") or page.body
                    text = _text(content) if content else ""
                    return (
                        text[:MAX_TEXT] or None,
                        bool(text) and len(text) <= MAX_TEXT and not malformed,
                        (values, evidence),
                    )
        except (FetchError, RuntimeError, ValueError):
            pass
        return None, False, None

    def _links(self, item: TenderData) -> bool:
        document = self.cache.get((_key(item.official_url), False))
        if (
            document is None
            or _media(document) not in HTML_TYPES
            or not 200 <= document.status < 300
            or item.detail_status == "access_required"
        ):
            return True
        page = _document(document.text)
        for navigation in page.css("nav, footer, aside"):
            navigation.decompose()
        content = page.css_first("article, .entry-content, main") or page
        seen = set()
        complete = True
        for anchor in content.css("a[href]"):
            kind = _attachment_kind(anchor)
            if kind is None:
                continue
            title = _label(anchor)
            url = _link(document.url, anchor.attributes["href"])
            if url is None:
                complete = False
                continue
            key = kind, _key(url)
            if key in seen:
                continue
            if len(seen) >= MAX_LINKS:
                return False
            seen.add(key)
            text = None
            if kind in {"schedule", "kak"} or urlsplit(url).path.lower().endswith(
                ".pdf"
            ):
                text, read, schedule = self._attachment(kind, url)
                complete &= read
                if schedule:
                    values, evidence = schedule
                    for field, value in values.items():
                        if getattr(item, field) is None:
                            setattr(item, field, value)
                            item.evidence[field] = evidence[field]
            item.links.append(
                PortalLink(
                    kind=kind, url=url, title=(title or kind)[:MAX_TEXT], text=text
                )
            )
        return complete

    def _used_session(self, listing: Document, item: TenderData) -> bool:
        targets = [item.official_url, *(link.url for link in item.links)]
        documents = [self.cache.get((_key(target), False)) for target in targets]
        return any(
            document is not None and document.authenticated
            for document in [listing, *documents]
        )

    def run(self, source: str) -> CheckResult:
        try:
            page = self._list(source)
        except DetailAccessRequired:
            return CheckResult(
                status="access_required", items=[], reason="Portal meminta akses."
            )
        except FetchError as error:
            page = self._apply_rules()
            if page is None:
                return CheckResult(
                    status="failed",
                    items=[],
                    reason=str(error),
                    rejected_rules=self.rejected_rules,
                    sample=self._sample(source),
                )

        list_url = page.document.url
        seen_pages = set()
        seen_items = set()
        items = []
        pages = 0
        resume_url = None
        reason = None
        while True:
            url = page.document.url
            signature = frozenset(
                item.code or _key(item.official_url) for item in page.result.items
            )
            if _key(url) in seen_pages or (signature and signature <= seen_items):
                reason = "Halaman daftar berulang."
                resume_url = url
                break
            seen_pages.add(_key(url))
            pages += 1
            incomplete = page.result.status == "partial"
            for item in page.result.items:
                identity = item.code or _key(item.official_url)
                if identity not in seen_items:
                    if _key(url) != _key(item.official_url) or item.evidence.get(
                        "official_url", ""
                    ).startswith("Artikel ·"):
                        incomplete |= not self._links(item)
                    item.restricted = self._used_session(page.document, item)
                    items.append(item)
                    seen_items.add(identity)
            if incomplete and reason is None:
                reason = (
                    page.result.reason or "Detail atau dokumen tender belum terbaca."
                )
                resume_url = url

            has_next, next_url = self._next(page)
            if not has_next:
                break
            if next_url is None:
                reason = "Tautan halaman berikutnya tidak dapat diakses."
                break
            if _key(next_url) in seen_pages:
                reason = "Halaman daftar berulang."
                resume_url = next_url
                break
            if pages >= MAX_PAGES:
                reason = "Batas halaman daftar tercapai."
                resume_url = next_url
                break
            try:
                if self.rule is not None:
                    page = self._rule_page(next_url, self.rule)
                else:
                    page, _ = self._page(next_url)
                    if page.result.status == "failed" and self.render is not None:
                        page, _ = self._page(next_url, rendered=True)
                    if page.result.status == "failed":
                        raise FetchError
                if not page.result.items and items:
                    reason = "Isi halaman lanjutan belum terkonfirmasi."
                    resume_url = next_url
                    break
            except (DetailAccessRequired, FetchError):
                reason = "Halaman lanjutan tidak dapat diperiksa."
                resume_url = next_url
                break

        return CheckResult(
            status="partial" if reason else "complete",
            items=items,
            reason=reason,
            pages=pages,
            list_url=list_url,
            resume_url=resume_url,
            rule_id=self.rule_id,
            rejected_rules=self.rejected_rules,
        )


def _pdf_text(body: bytes, deadline: float) -> tuple[str | None, bool]:
    with pymupdf.open(stream=body, filetype="pdf") as pdf:
        if pdf.needs_pass:
            return None, False
        text = ""
        complete = len(pdf) <= MAX_PDF_PAGES
        for index in range(min(len(pdf), MAX_PDF_PAGES)):
            if monotonic() >= deadline:
                return text.strip() or None, False
            text += pdf[index].get_text() + "\n"
            if len(text) > MAX_TEXT:
                return text[:MAX_TEXT].strip() or None, False
        return text.strip() or None, complete and bool(text.strip())


def discover(
    source_url: str,
    fetch: Callable[[str], Document],
    render: Callable[[str], Document] | None = None,
    rules: Sequence[RuleCandidate] = (),
) -> CheckResult:
    """Check a public list using loaders that guard each network hop before access."""
    try:
        source = validate_url(source_url).original
    except ValueError:
        return CheckResult(status="failed", items=[], reason="URL sumber tidak valid.")
    return _Discovery(source, fetch, render, rules).run(source)
