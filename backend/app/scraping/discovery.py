"""Discover and check a bounded, same-origin public tender list."""

import re
from collections import deque
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from html import escape
from itertools import islice
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Literal
from urllib.parse import urljoin, urlsplit

import pymupdf
from selectolax.lexbor import LexborHTMLParser, LexborNode

from app.modules.sources import validate_url
from app.modules.tender_links import (
    BANK_JATIM,
    bank_jatim_download_caption,
    is_bank_jatim_pdf,
    tender_key,
)
from app.modules.tender_types import CheckResult, PageSample, PortalLink, TenderData
from app.scraping.http_types import Document, FetchError
from app.scraping.rules import RuleCandidate, SourceRule, make_sample
from app.scraping.table import (
    DATE_FIELDS,
    LEADING_DETAILS,
    DetailAccessRequired,
    _access_required,
    _detail_fields,
    _document,
    _normalized,
    _origin,
    _text,
    _values,
    parse_table,
    plan_details,
)

MAX_PAGES = 20
MAX_ROUTE_DEPTH = 3
MAX_ROUTE_LINKS = 8
MAX_REQUESTS = 180
MAX_SECONDS = 150
MAX_BYTES = 5 * 1024 * 1024
MAX_LINKS = 8
MAX_ARTICLES = 40
# Details accumulate over several checks, so list more cards than one check can open.
MAX_CARDS = 980
BANK_PDF_BATCH = 8
MAX_PDF_PAGES = 15
MAX_TEXT = 12_000
OCR_DATA = Path.home() / ".local/share/eproc/tessdata"
HTML_TYPES = {"text/html", "application/xhtml+xml"}
LIST_LINK = re.compile(
    r"\b(?:daftar\s+(?:lelang|tender|pengadaan|paket)|"
    r"(?:paket|pengumuman)\s+(?:lelang|tender|pengadaan)|"
    r"procurement\s+opportunities|(?:open|current|active)\s+tenders?|"
    r"tender\s+(?:notices|opportunities|list))\b"
)
LIST_LABELS = {"pengadaan", "tender", "tenders", "lelang", "procurement", "procurment"}
TENDER = re.compile(
    r"\b(?:lelang|tender|pengadaan|procurement|procurment|pemilihan)\b", re.I
)
EXCLUDE = re.compile(
    r"\b(?:pemenang|pembatalan|dibatalkan|award notice|tender gagal|lelang gagal)\b",
    re.I,
)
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


def _pagination_url(base: str, href: str) -> str | None:
    # Some TLS-terminated portals still generate absolute HTTP pager links.
    if base.startswith("https://") and href.startswith("http://"):
        href = "https://" + href[7:]
    return _link(base, href)


def _next_link(page: LexborHTMLParser, base: str) -> tuple[bool, str | None]:
    if page.css_first('html[data-eproc-partial="true"]'):
        return True, None
    for anchor in page.css(
        "a[rel~='next'], link[rel~='next'], a[href], .pagination button"
    ):
        attributes = anchor.attributes
        if any(
            c.startswith("carousel-control")
            for c in attributes.get("class", "").split()
        ):
            continue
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
        return True, _pagination_url(base, attributes.get("href") or "")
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
                return True, _pagination_url(base, anchor.attributes["href"] or "")
    return False, None


def _article_fields(page: LexborHTMLParser, base: str, title: str) -> dict:
    fields = _detail_fields(page)
    body = page.css_first(
        "article, .entry-content, .post-content, .elementor-widget-theme-post-content, main"
    )
    if base.startswith("https://eproc.pulomasjaya.co.id/pengumuman/detail/"):
        heading = page.css_first(".panel-body > h3")
        if heading and TENDER.search(_text(heading)):
            body = heading.parent
            if EXCLUDE.search(_text(heading)):
                fields["detail_stage"] = ("Judul pengumuman", _text(heading))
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


def _ui_cards(page: LexborHTMLParser, base: str) -> dict:
    root = page.css_first("base[href]")
    relative = _link(base, root.attributes["href"]) if root else base
    cards = {}
    for anchor in page.css('a[href*="paket_detil/"]'):
        target = _link(relative or base, anchor.attributes["href"])
        if not target:
            continue
        fields = {}
        for node in anchor.css("small"):
            text = _text(node)
            for label, field in [
                ("No. Paket:", "code"),
                ("Harga Perkiraan Sendiri IDR", "hps"),
                ("Metode Pengadaan:", "method"),
                ("Lokasi Pekerjaan:", "location"),
            ]:
                if text.startswith(label) and (value := text[len(label) :].strip()):
                    fields[field] = (label, value)
        cards[target] = fields
    return cards


def _article_items(page: LexborHTMLParser, base: str) -> Iterator[tuple[str, str]]:
    heading = page.css_first("h1")
    path = re.sub(r"[-_/]", " ", urlsplit(base).path)
    context = f"{_text(heading) if heading else ''} {path}"
    seen = {_key(base)}
    for row_selector, title_selector, link_selector in (
        (".list-box .mid", "p.poppin", "a.link[href]"),
        (
            ".notice-table[data-noticeid]",
            ".resultTitle .ungm-title",
            ".resultTitle a[href]",
        ),
    ):
        for row in page.css(row_selector):
            title = row.css_first(title_selector)
            link = row.css_first(link_selector)
            if (
                not title
                or not link
                or not _text(title)
                or EXCLUDE.search(_text(title))
            ):
                continue
            url = _link(base, link.attributes["href"])
            if url and _key(url) not in seen:
                seen.add(_key(url))
                yield _text(title), url
    for card in page.css("article, .post, .entry, h2.wpex-card-title"):
        title_link = card.css_first(
            "a[href]"
            if card.tag == "h2"
            else "h2 a[href], h3 a[href], a[rel='bookmark'][href]"
        )
        if title_link is None:
            continue
        title = _label(title_link)
        if not title or EXCLUDE.search(title) or EXCLUDE.search(context):
            continue
        if not TENDER.search(f"{title} {context}"):
            continue
        url = _link(base, title_link.attributes["href"])
        if url is not None and _key(url) not in seen:
            seen.add(_key(url))
            yield title, url

    # Some portals wrap the entire announcement in a link, outside an article.
    root = page.css_first("base[href]")
    relative_to = _link(base, root.attributes["href"]) if root else base
    if not relative_to or EXCLUDE.search(context):
        return
    for anchor in page.css("a[href]"):
        href = anchor.attributes["href"]
        bank_jatim = (
            urlsplit(base).hostname == "www.bankjatim.co.id"
            and "/id/informasi/lelang-pengadaan/" in href
        )
        if bank_jatim and re.search(
            r"lelang (?:bekas|aset|kendaraan)", _text(anchor), re.I
        ):
            continue
        special = (
            bank_jatim
            or (
                base == "https://eproc.ui.ac.id/main/index/tender"
                and "paket_detil/" in href
                and anchor.css_first("strong")
            )
            or (urlsplit(base).hostname == "smart.gep.com" and "/Sourcing/Rfx?" in href)
            or "paket_lelang_detil/" in href
        )
        if not special and not re.search(
            r"(?:^|/)(?:paket_detil|lelang|news-room/procurement|procurement/detail-procurement|(?:pengumuman|announcement)/detail)/[^#]",
            href,
            re.I,
        ):
            continue
        title = _text(
            anchor.css_first(".pi-card-title, .card-text, strong, h2, h3, h4") or anchor
        )
        if urlsplit(base).hostname == "eproc.pulomasjaya.co.id" and re.search(
            r"\b(?:lelang penjualan aset|waspada adanya penipuan)\b", title, re.I
        ):
            continue
        if (
            (not special and not TENDER.search(title))
            or EXCLUDE.search(title)
            or len(title) < 12
        ):
            continue
        if "/announcement/detail/" in href:
            href = re.sub(r"\?_token=[^&#]*$", "", href)
        url = _link(relative_to, href)
        if url and _key(url) not in seen:
            seen.add(_key(url))
            yield title, url


def _inline_list(page: LexborHTMLParser, url: str) -> list[TenderData]:
    """Read public rows whose details are in a dialog or on another origin."""
    host = urlsplit(url).hostname
    selectors = {
        "id.usembassy.gov": (
            'a[href^="https://sam.gov/workspace/contract/opp/"], '
            'a[href^="https://sam.gov/opp/"][href$="/review"]'
        ),
        "rapid.kai.id": "#lelangTable tbody .judul",
        "civd.skkmigas.go.id": "#proclist h5.card-title",
        "p2l.simaster.ugm.ac.id": ".panel.bg-primary .font-size-14.font-weight-semibold",
        "www.inka.co.id": 'td a[href^="https://web-cms.inka.co.id/uploads/"]',
    }
    columns = {
        "www.ptkbi.com": "title",
        "p-eproc.pelindo.co.id": "name",
        "apis.unair.ac.id": "nama pengadaan",
        "promiseterbuka.ut.ac.id": "paket",
    }
    if host in columns:
        nodes = []
        for table in page.css("table"):
            header = table.css_first("tr")
            if header is None:
                continue
            names = [_normalized(_text(cell)) for cell in header.iter()]
            if columns[host] in names:
                column = names.index(columns[host]) + 1
                nodes.extend(table.css(f"tbody tr td:nth-child({column})"))
    elif host in selectors:
        nodes = page.css(selectors[host])
    else:
        return []
    items = []
    for node in nodes[:200]:
        title = _text(node)
        if len(title) < 10 or EXCLUDE.search(title):
            continue
        if host == "www.inka.co.id" and not re.search(
            r"tender terbuka|pengumuman pengadaan", title, re.I
        ):
            continue
        evidence = {
            "title": f"Daftar · Judul: {title}",
            "official_url": f"Daftar · {url}",
        }
        code = None
        fields = {}
        standalone = False
        if host == "apis.unair.ac.id":
            cells = [cell for cell in node.parent.iter() if cell.tag == "td"]
            labels = {
                "unit": "organizer",
                "metode": "method",
                "hps": "hps",
                "status": "source_status",
            }
            parts = {}
            for line in cells[-1].text(separator="\n", strip=True).splitlines():
                label, sep, value = line.partition(":")
                if sep:
                    parts[label.strip().casefold()] = value.strip()
                field = labels.get(label.strip().casefold())
                if field and sep and value.strip() not in {"", "-", "0"}:
                    fields[field] = (label.strip(), value.strip())
            if (
                len(cells) == 4
                and parts.get("tahun anggaran")
                and parts.get("nama pemenang") not in {None, "", "-"}
                and _text(cells[2])
            ):
                price = _text(cells[2])
                evidence["contract"] = (
                    f"{parts['tahun anggaran']} / {parts['nama pemenang']} / {price}"
                )
                fields["description"] = (
                    "Keterangan",
                    f"Harga Kontrak: {price}. {_text(cells[-1])}",
                )
                standalone = (
                    parts.get("status", "").casefold() == "selesai"
                    and "method" in fields
                    and "organizer" in fields
                )
        elif host == "p2l.simaster.ugm.ac.id":
            category = node.parent.css_first(".m-l-1 .font-weight-semibold")
            if category:
                fields["category"] = ("Jenis", _text(category))
        elif host == "www.ptkbi.com":
            cells = [cell for cell in node.parent.iter() if cell.tag == "td"]
            if len(cells) == 6 and _text(cells[4]).casefold() in {
                "open",
                "close",
                "closed",
            }:
                fields["source_status"] = ("Status", _text(cells[4]))
                start, end = _text(cells[2]), _text(cells[3])
                if start and end:
                    fields["description"] = (
                        "Jadwal",
                        f"Waktu mulai: {start}. Waktu selesai: {end}.",
                    )
                    try:
                        standalone = not _text(cells[5]) and datetime.fromisoformat(
                            start
                        ) <= datetime.fromisoformat(end)
                    except (TypeError, ValueError):
                        pass
        values, malformed = _values(fields, "Daftar", evidence)
        values.setdefault("source_status", "")
        if host == "id.usembassy.gov":
            match = re.search(r"\bPR\d{6,}\b", title)
            if not match:
                continue
            code = match.group()
            evidence["code"] = f"Daftar · Kode: {code}"
        items.append(
            TenderData(
                title=title,
                code=code,
                **values,
                official_url=url,
                detail_status="available"
                if standalone and not malformed
                else "unavailable",
                evidence=evidence,
            )
        )
    return items


def _listed(title: str, url: str, status: str, origin: str = "Daftar") -> TenderData:
    return TenderData(
        title=title,
        source_status="",
        official_url=url,
        detail_status=status,
        evidence={
            "official_url": f"{origin} · {url}",
            "title": f"Daftar · Judul: {title}",
        },
    )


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
        known: Mapping[str, str] | None = None,
        bank_pdfs: Mapping[str, str] | None = None,
    ):
        self.rules = rules
        # Details stored by earlier checks, by official URL.
        self.known = known or {}
        self.bank_pdfs = bank_pdfs or {}
        self.leading = LEADING_DETAILS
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
        if "/_Incapsula_Resource?" in document.text and (
            not _text(page.body)
            or page.css_first('iframe[src^="/_Incapsula_Resource?"]')
        ):
            raise DetailAccessRequired
        public_list = (
            (
                urlsplit(url).hostname == "eproc.ui.ac.id"
                and "/paket_detil/" in urlsplit(url).path
                and page.css_first(".modal form input[type=password]")
                and "Pendaftaran dan Download Dokumen Pengadaan" in _text(page.body)
            )
            or (
                urlsplit(url).hostname == "rapid.kai.id"
                and page.css_first("#lelangTable")
            )
            or (
                urlsplit(url).hostname == "eproc.jakpro.co.id"
                and "Nomor Pengumuman Nama Pengadaan" in _text(page.body)
            )
            or (
                urlsplit(url).hostname == "eproc.lamongenergi.co.id"
                and page.css_first('a[href*="paket_lelang_detil/"]')
            )
        )
        if _access_required(page) and not public_list:
            raise DetailAccessRequired
        return document, page

    def _table_detail(self, url: str) -> str:
        doc = self._read(url)
        if (
            doc.status == 200
            and _media(doc) == "application/pdf"
            and doc.body.startswith(b"%PDF-")
        ):
            text, complete = _pdf_text(doc.body, self.deadline)
            if text and complete:
                return f"<dl><dt>Uraian</dt><dd>{escape(text)}</dd></dl>"
        document, page = self._html(url)
        heading = page.css_first("article h1, main h1")
        if heading is not None and not _detail_fields(page):
            fields = _article_fields(page, document.url, _text(heading))
            if description := fields.get("description"):
                return f"<dl><dt>Uraian</dt><dd>{escape(description[1])}</dd></dl>"
        return document.text

    def _plan(self, keys: Sequence[str | None]) -> tuple[list[int], dict[int, str]]:
        order, kept = plan_details(
            keys,
            self.known,
            self.leading,
            rotate_all_unread=self.origin[1] == "www.bankjatim.co.id",
        )
        self.leading = max(0, self.leading - len(keys))
        return order, kept

    def _articles(self, cards: Sequence[tuple[str, str]]) -> list[TenderData]:
        leading = self.leading
        order, kept = self._plan([tender_key(url, title, None) for title, url in cards])
        items = {
            index: _listed(*cards[index], status) for index, status in kept.items()
        }
        pending = (
            (index, self.bank_pdfs[cards[index][1]])
            for index in order
            if index >= leading
            and cards[index][1].startswith(BANK_JATIM + "/")
            and is_bank_jatim_pdf(self.bank_pdfs.get(cards[index][1], ""))
        )
        for index, link in islice(pending, BANK_PDF_BATCH):
            item = _listed(*cards[index], "unavailable")
            self._bank_pdf_detail(item, link)
            if item.description:
                items[index] = item
        for index in order:
            if index not in items:
                items[index] = self._article(*cards[index])
        return [items[index] for index in range(len(cards))]

    def _article(
        self,
        title: str,
        url: str,
        detail: tuple[Document, LexborHTMLParser] | None = None,
    ) -> TenderData:
        item = _listed(title, url, "unavailable", "Artikel" if detail else "Daftar")
        try:
            document, page = detail or self._html(url)
        except DetailAccessRequired:
            item.detail_status = "access_required"
            return item
        except FetchError:
            return item

        if (
            document.status == 200
            and not document.authenticated
            and not document.body.strip()
            and url.startswith(BANK_JATIM + "/")
            and (link := self.bank_pdfs.get(url))
            and is_bank_jatim_pdf(link)
        ):
            self._bank_pdf_detail(item, link)
            return item

        values, malformed = _values(
            _article_fields(page, document.url, title), "Artikel", item.evidence
        )
        values.pop("title", None)
        bank_article = document.url.startswith(BANK_JATIM + "/")
        if bank_jatim_download_caption(document.url, values.get("description")):
            values.pop("description")
            item.evidence.pop("description", None)
        if bank_article and not values.get("description"):
            for node in page.css(
                'iframe[src*="/files/pengumuman/"], a[href*="/files/pengumuman/"]'
            ):
                link = _link(
                    document.url,
                    node.attributes.get("src") or node.attributes.get("href", ""),
                )
                if not link or not is_bank_jatim_pdf(link):
                    continue
                text, complete = self._bank_pdf(item, link)
                if text:
                    values["description"] = text
                malformed |= not complete
                break
        if document.url.startswith("https://phc.co.id/news-room/procurement/"):
            for img in page.css(".article-details img[src]")[:MAX_LINKS]:
                src = _link(document.url, img.attributes["src"])
                if not src or not re.search(
                    r"^/images/.*(?:lelang|pengadaan|tender).*\.jpe?g$",
                    urlsplit(src).path,
                    re.I,
                ):
                    continue
                text = None
                try:
                    scan = self._read(src)
                    if (
                        scan.status == 200
                        and not scan.authenticated
                        and _media(scan) == "image/jpeg"
                        and scan.body.startswith(b"\xff\xd8\xff")
                    ):
                        text = _phc_text(scan.body, self.deadline)
                except (FetchError, RuntimeError, ValueError):
                    pass
                item.links.append(
                    PortalLink(
                        kind="attachment", url=src, title="Pengumuman", text=text
                    )
                )
                if text:
                    values.setdefault("description", text)
                    item.evidence.setdefault("description", f"Gambar · {text[:180]}")
                else:
                    malformed = True
        if (
            "silahkan login untuk melihat detail pengadaan"
            in _text(page.body).casefold()
        ):
            code = re.search(r"\bPROC/(?:LRT|MRT)/\d{4}/\d{2}/\d+\b", _text(page.body))
            if code:
                item.code = code.group()
                item.evidence["code"] = f"Detail · Kode: {item.code}"
            item.detail_status = "access_required"
            return item
        attached = not bank_article and any(
            _attachment_kind(anchor)
            for anchor in page.css("article a[href], .entry-content a[href]")
        )
        if values or attached:
            item = item.model_copy(update=values)
            item.detail_status = "available" if not malformed else "unavailable"
        return item

    def _bank_pdf(self, item: TenderData, link: str) -> tuple[str | None, bool]:
        text, complete, _ = self._attachment("attachment", link)
        item.links.append(
            PortalLink(kind="attachment", url=link, title="Pengumuman", text=text)
        )
        if text:
            item.evidence["description"] = f"PDF · {text[:180]}"
        return text, complete

    def _bank_pdf_detail(self, item: TenderData, link: str) -> None:
        text, complete = self._bank_pdf(item, link)
        item.description = text
        if text and complete:
            item.detail_status = "available"

    def _page(
        self,
        url: str,
        *,
        follow_routes: bool = False,
        rendered: bool = False,
    ) -> tuple[_Page, list[str]]:
        document, page = self._html(url, rendered=rendered)
        result = parse_table(
            document.text, document.url, self._table_detail, self._plan
        )
        if (
            rendered
            and document.url == "https://promiseterbuka.ut.ac.id/pengumuman"
            and not result.items
            and re.search(
                r"\b(?:tidak|belum) ada data yang tersedia untuk ditampilkan saat ini\b",
                _text(page.body),
                re.I,
            )
        ):
            return _Page(document, page, CheckResult(status="complete", items=[])), []
        if not result.items and (inline := _inline_list(page, document.url)):
            # These two public tables have no separate action on closed records.
            complete = (
                document.url
                in {
                    "https://apis.unair.ac.id/det-pengadaan",
                    "https://www.ptkbi.com/pengadaan-barang-dan-jasa",
                }
                and not page.css_first(
                    "table a, table button, table [onclick], .pagination, [rel=next]"
                )
                and sum(1 for row in page.css("tbody tr") if row.css_first("td"))
                == len(inline)
                == len(
                    {
                        (item.title.casefold(), item.evidence.get("contract"))
                        for item in inline
                    }
                )
                and all(
                    item.detail_status == "available"
                    and item.source_status.casefold() in {"close", "closed", "selesai"}
                    for item in inline
                )
            )
            return _Page(
                document,
                page,
                CheckResult(status="complete" if complete else "partial", items=inline),
            ), []
        if result.status == "access_required":
            # _html has already checked the login wall. Public widgets may still need rendering.
            result = CheckResult(
                status="failed", items=[], reason="Daftar belum dimuat."
            )
        routes = []
        loading = page.css_first("[aria-busy='true']") or any(
            _normalized(_text(node)) in LOADING
            for node in page.css("[role='status'], td, [data-loading]")
        )
        if (
            loading
            and not result.items
            and not page.css_first(
                'a[href*="/procurement/detail-procurement/"] .card-text'
            )
        ):
            result = CheckResult(
                status="failed", items=[], reason="Daftar masih dimuat."
            )
            return _Page(document, page, result), routes
        if result.status == "failed":
            cards = list(islice(_article_items(page, document.url), MAX_CARDS + 1))
            if not cards and follow_routes:
                routes = list(
                    islice(
                        dict.fromkeys(_route_links(page, document.url)), MAX_ROUTE_LINKS
                    )
                )
            if not routes:
                article_items = self._articles(cards[:MAX_CARDS])
                if document.url == "https://eproc.ui.ac.id/main/index/tender":
                    metadata = _ui_cards(page, document.url)
                    for item in article_items:
                        fields = {
                            field: pair
                            for field, pair in metadata.get(
                                item.official_url, {}
                            ).items()
                            if not getattr(item, field)
                        }
                        values, _ = _values(fields, "Daftar", item.evidence)
                        for field, value in values.items():
                            setattr(item, field, value)
                heading = page.css_first("article h1, .entry-content h1, main h1")
                title = _text(heading) if heading is not None else ""
                if (
                    not article_items
                    and document.url.rstrip("/") != "https://www.ungm.org/Public/Notice"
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
                    # UNGM can cap the response at its default 15 without a next link.
                    full_batch = (
                        urlsplit(document.url).hostname == "www.ungm.org"
                        and len(page.css(".notice-table[data-noticeid]")) >= 15
                    )
                    complete = (
                        len(cards) <= MAX_CARDS
                        and not full_batch
                        and all(
                            item.detail_status == "available" for item in article_items
                        )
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
                if self.render is not None and (
                    not routes
                    or page.markup.css_first('table, [role="table"], #noticeSearch')
                    or urlsplit(url).hostname
                    in {"www.ungm.org", "eproc.lrtjakarta.co.id", "civd.skkmigas.go.id"}
                ):
                    try:
                        dynamic, more = self._page(
                            url, follow_routes=True, rendered=True
                        )
                    except FetchError:
                        pass
                    else:
                        if dynamic.result.status != "failed":
                            return dynamic
                        routes = list(dict.fromkeys([*routes, *more]))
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
        if document.url.startswith(BANK_JATIM + "/"):
            seen.update((link.kind, _key(link.url)) for link in item.links)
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

            def identity_of(item):
                if item.code:
                    return item.code
                if item.official_url == list_url:
                    return (
                        _key(list_url),
                        item.title.casefold(),
                        item.evidence.get("contract"),
                    )
                return _key(item.official_url)

            signature = frozenset(map(identity_of, page.result.items))
            if _key(url) in seen_pages or (signature and signature <= seen_items):
                reason = "Halaman daftar berulang."
                resume_url = url
                break
            seen_pages.add(_key(url))
            pages += 1
            incomplete = page.result.status == "partial"
            for item in page.result.items:
                identity = identity_of(item)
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
            if (
                has_next
                and next_url is None
                and url
                in {
                    "https://eproc.ui.ac.id/main/index/tender",
                    "https://eproc.paljaya.com/main/index/tender",
                    "https://eproc.lamongenergi.co.id/",
                }
            ):
                # Merged fragments retain the older page controls. Stop only when
                # the last fragment and the distinct package count agree.
                totals = re.findall(
                    r"Menampilkan (\d{1,8}) ke (\d{1,8}) dari (\d{1,8})",
                    _text(page.markup.body),
                    re.I,
                )
                if totals and int(totals[-1][1]) == int(totals[-1][2]) == len(items):
                    break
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


_phc_cache: dict[bytes, str] = {}
_phc_lock = Lock()


def _phc_text(body: bytes, deadline: float) -> str | None:
    # Revalidate the image on each check. Keep only successful text, never JPEGs.
    if not (OCR_DATA / "ind.traineddata").is_file():
        return None
    key = sha256(body).digest()
    with _phc_lock:
        if key in _phc_cache:
            return _phc_cache[key]
    with pymupdf.open(stream=body, filetype="jpeg") as image:
        text = _ocr_page(image[0], deadline)
    if text:
        with _phc_lock:
            if len(_phc_cache) >= 64:
                _phc_cache.pop(next(iter(_phc_cache)))
            _phc_cache[key] = text
    return text


def _ocr_page(page, deadline: float) -> str | None:
    if monotonic() + 4 >= deadline or not (OCR_DATA / "ind.traineddata").is_file():
        return None
    rect = page.rect
    if rect.is_empty or max(rect.width, rect.height) > 3000:
        return None
    dpi = min(140, int(2000 * 72 / max(rect.width, rect.height)))
    try:
        layer = page.get_textpage_ocr(
            language="ind", full=True, dpi=dpi, tessdata=str(OCR_DATA)
        )
        text = page.get_text(textpage=layer).strip()
    except (RuntimeError, ValueError):
        return None
    if len(text) >= 40:
        return "[OCR]\n" + text[: MAX_TEXT - 6]
    return None


def _pdf_text(body: bytes, deadline: float) -> tuple[str | None, bool]:
    with pymupdf.open(stream=body, filetype="pdf") as pdf:
        if pdf.needs_pass:
            return None, False
        text = ""
        complete = len(pdf) <= MAX_PDF_PAGES
        for index in range(min(len(pdf), MAX_PDF_PAGES)):
            if monotonic() >= deadline:
                return text.strip() or None, False
            page = pdf[index]
            content = page.get_text()
            if not content.strip():
                content = _ocr_page(page, deadline) if index < 3 else None
                if not content or len(content) >= MAX_TEXT:
                    complete = False
            text += (content or "") + "\n"
            if len(text) > MAX_TEXT:
                return text[:MAX_TEXT].strip() or None, False
        return text.strip() or None, complete and bool(text.strip())


def discover(
    source_url: str,
    fetch: Callable[[str], Document],
    render: Callable[[str], Document] | None = None,
    rules: Sequence[RuleCandidate] = (),
    known: Mapping[str, str] | None = None,
    *,
    bank_pdfs: Mapping[str, str] | None = None,
) -> CheckResult:
    """Check a public list using loaders that guard each network hop before access."""
    try:
        source = validate_url(source_url).original
    except ValueError:
        return CheckResult(status="failed", items=[], reason="URL sumber tidak valid.")
    return _Discovery(source, fetch, render, rules, known, bank_pdfs).run(source)
