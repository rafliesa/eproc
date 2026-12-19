"""Read bounded pages of the public JSON feeds used by the listing pages."""

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime
from time import monotonic, time
from urllib.parse import quote, urlencode, urljoin

from app.modules.tender_types import CheckResult, PortalLink, TenderData
from app.scraping.discovery import EXCLUDE, _pdf_text
from app.scraping.http_types import Document, FetchError
from app.scraping.table import CYCLE_SECONDS, _detail_fields, _document, _text, _values

CARD_PAGERS = {
    "https://eproc.ui.ac.id/main/index/tender": (
        "paket_json/tender/",
        "tbodyPaketLelang",
        5,
    ),
    "https://eproc.paljaya.com/main/index/tender": (
        "paket_json/tender/",
        "tbodyPaketLelang",
        5,
    ),
    "https://eproc.lamongenergi.co.id/": ("paket_json/home/", "area-paket-lelang", 14),
}


def expand_cards(doc: Document, resource: Callable) -> Document:
    """Read local public page fragments without executing inline JavaScript."""
    path, container, size = CARD_PAGERS[doc.url]
    fragment = doc
    parts = [doc.body]
    size_bytes = len(doc.body)
    for offset in range(size, 70 * size, size):
        page = _document(fragment.text)
        action = next(
            (
                a.attributes["onclick"]
                for a in page.css("a[onclick]")
                if _text(a) == "›"
            ),
            "",
        )
        endpoint = (
            path.rstrip("/")
            if action.startswith(f"$.post('{path.rstrip('/')}',")
            else path
        )
        if not action.startswith(f"$.post('{endpoint}',"):
            break
        args = dict(
            re.findall(
                r"'(page|show|content)'\s*:\s*'?([\w-]+)'?(?=\s*[,}])",
                action,
            )
        )
        filters = re.search(r"'array_serialized'\s*:\s*'([^']{1,1024})'", action)
        if (
            not filters
            or args.get("page") != str(offset)
            or args.get("show") != str(size)
            or args.get("content") != container
        ):
            break
        args.update(array_serialized=filters[1], search="", search2="")
        try:
            fragment = resource(
                "POST",
                urljoin(doc.url, "/" + endpoint),
                urlencode(args).encode(),
                {
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "X-Requested-With": "XMLHttpRequest",
                },
            )
        except FetchError:
            break
        if (
            fragment.status != 200
            or fragment.authenticated
            or fragment.content_type != "text/html"
            or fragment.body in parts
            or size_bytes + len(fragment.body) > 5 * 1024 * 1024
            or not re.search(rb"paket_(?:lelang_)?detil/", fragment.body)
        ):
            break
        parts.append(fragment.body)
        size_bytes += len(fragment.body)
    return replace(doc, body=b"\n".join(parts))


PLN = "https://eproc.pln.co.id/portal/homepage"
IOM = "https://indonesia.iom.int/id/pengadaan"
IOM_UNGM = "https://www.ungm.org/Public/Notice?agencyEnglishAbbreviation=IOM"


def iom_rows(doc: Document, active: bool) -> list[TenderData]:
    if doc.status != 200 or doc.authenticated or doc.content_type != "text/html":
        return []
    items = []
    for row in _document(doc.text).css(".notice-table[data-noticeid]")[:30]:
        cells = row.css(".tableCell")
        agency = row.css_first(".resultAgency")
        title = row.css_first(".resultTitle .ungm-title")
        link = row.css_first(".resultTitle a[href]")
        deadline = row.css_first(".deadline")
        if (
            len(cells) < 7
            or _text(cells[-1]) != "Indonesia"
            or not agency
            or _text(agency) != "IOM"
            or not title
            or not _text(title)
            or not link
            or not deadline
        ):
            continue
        path = link.attributes["href"]
        if (
            not re.fullmatch(r"/Public/Notice/[0-9]+", path)
            or path.rsplit("/", 1)[1] != row.attributes["data-noticeid"]
        ):
            continue
        url = urljoin(IOM_UNGM, path)
        end = re.match(
            r"\d{1,2}-[A-Za-z]{3}-\d{4} \d{2}:\d{2} \(GMT [+-]?\d{1,2}\.\d{2}\)",
            _text(deadline),
        )
        evidence = {
            "official_url": f"UNGM · {url}",
            "title": _text(title),
            "location": "Indonesia",
            "organizer": "IOM",
        }
        fields = {
            "published_at": ("Published", _text(cells[-5])),
            "method": ("Type", _text(cells[-3])),
            "code": ("Reference", _text(cells[-2])),
        }
        if end:
            fields["description"] = ("Deadline", f"Tenggat UNGM: {end.group()}")
        values, _ = _values(fields, "UNGM", evidence)
        items.append(
            TenderData(
                **values,
                title=_text(title),
                official_url=url,
                organizer="IOM",
                location="Indonesia",
                source_status="Active" if active else "Closed",
                detail_status="unavailable",
                evidence=evidence,
            )
        )
    return items


def read_iom_details(
    items: list[TenderData], fetch: Callable, known: Mapping[str, str]
) -> None:
    """Add the public description of each notice. Contact persons are left out."""
    for item in items:
        if known.get(item.official_url) == "available":
            item.detail_status = "available"
            continue
        try:
            doc = fetch(item.official_url)
        except FetchError:
            continue
        if doc.status != 200 or doc.authenticated or doc.content_type != "text/html":
            continue
        name, text = _detail_fields(_document(doc.text)).get("description", ("", ""))
        if text:
            item.description = f"{item.description or ''}\n{text}".strip()[:12000]
            item.evidence["description"] = f"UNGM · {name}: {text[:180]}"
            item.detail_status = "available"


BI = "https://www.bi.go.id/id/layanan/lelang-jasa-barang/default.aspx"
BI_RANGE = re.compile(r"Menampilkan (\d{1,6})\s*[–-]\s*(\d{1,6}) dari (\d{1,6}) data")


def _bi_rows(page) -> tuple[list[str], tuple[int, int, int]] | None:
    """Return the announcement rows and their position. Later tables hold history."""
    note = page.css_first(".paging-info p")
    position = BI_RANGE.search(_text(note)) if note else None
    table = next(
        (
            table
            for table in page.css("table")
            if [_text(cell) for cell in table.css("th")][:2]
            == ["Tanggal Pengumuman", "Nama Perkerjaan"]
        ),
        None,
    )
    if position is None or table is None:
        return None
    rows = [row.html for row in table.css("tr") if row.css_first("td")]
    first, last, total = map(int, position.groups())
    if last - first + 1 != len(rows) or not last <= total <= 5000:
        return None
    return rows, (first, last, total)


def expand_bi(doc: Document, resource: Callable) -> Document:
    """Follow the visitor's page size and next buttons, which submit the page's form."""
    found = _bi_rows(page := _document(doc.text))
    if found is None:
        return doc
    rows, (_, last, total) = found
    size = page.css_first('select[name$="$ddlPageSize"]')
    button = None
    while last < total and size is not None:
        fields = {
            node.attributes["name"]: node.attributes.get("value") or ""
            for node in page.css("form input[name]")
            if node.attributes.get("type") in {"hidden", "text"}
        }
        for select in page.css("form select[name]"):
            option = select.css_first("option[selected]") or select.css_first("option")
            if option is not None:
                fields[select.attributes["name"]] = option.attributes.get("value") or ""
        fields[size.attributes["name"]] = "100"
        fields["__EVENTTARGET"] = "" if button else size.attributes["name"]
        if button:
            fields.update({f"{button}.x": "1", f"{button}.y": "1"})
        try:
            reply = resource(
                "POST",
                BI,
                urlencode(fields).encode(),
                {"Content-Type": "application/x-www-form-urlencoded"},
            )
        except FetchError:
            break
        if (
            reply.status != 200
            or reply.authenticated
            or reply.content_type != "text/html"
        ):
            break
        found = _bi_rows(page := _document(reply.text))
        if found is None or found[1][2] != total:
            break
        more, (first, end, _) = found
        if first != (last + 1 if button else 1):
            break
        rows, last = (rows + more if button else more), end
        following = page.css_first('.pagination input.next[name*="DataPager"]')
        if following is None:
            break
        button = following.attributes["name"]
    heads = "Tanggal Pengumuman,Nama Perkerjaan,Batas Akhir Pendaftaran,Status,Hits"
    header = "".join(f"<th>{name}</th>" for name in heads.split(","))
    # An unusable next link keeps a shortened list partial.
    more = "" if last == total else '<a rel="next" href="javascript:void(0)">Next</a>'
    return replace(
        doc,
        body=f"<table><tr>{header}</tr>{''.join(rows)}</table>{more}".encode(),
    )


CIVD = "https://civd.skkmigas.go.id/index.jwebs"
CIVD_SEARCH = "https://civd.skkmigas.go.id/ajax/search/tnd.jwebs"


def _civd_item(card) -> TenderData | None:
    heading = card.css_first(".card-title")
    subtitle = card.css_first(".card-subtitle")
    if heading is None or subtitle is None or not _text(heading):
        return None
    labels = {}
    for node in card.css(".tipe span"):
        label, _, value = _text(node).partition(":")
        labels[label.strip().casefold()] = value.strip()
    fields = {}
    if (organizer := subtitle.css_first("strong")) and _text(organizer):
        fields["organizer"] = ("Oleh", _text(organizer))
    if category := labels.get("jenis pengadaan"):
        fields["category"] = ("Jenis Pengadaan", category)
    business = [
        f"Golongan usaha {labels['golongan usaha']}."
        if labels.get("golongan usaha")
        else "",
        labels.get("bidang usaha", ""),
    ]
    if requirement := " ".join(filter(None, business)):
        fields["requirements"] = ("Golongan dan bidang usaha", requirement)
    text = card.css_first(".card-text")
    files = [
        node.attributes["data-name"]
        for node in card.css("a[data-name]")
        if node.attributes["data-name"]
    ]
    # The portal gives the last day of publication, not a registration deadline.
    parts = [_text(subtitle), _text(text) if text else ""]
    if files:
        parts.append("Lampiran: " + "; ".join(files))
    fields["description"] = ("Pengumuman", "\n".join(filter(None, parts))[:12000])
    evidence = {"official_url": f"Daftar · {CIVD}", "title": _text(heading)}
    values, _ = _values(fields, "Daftar", evidence)
    return TenderData(
        **values,
        title=_text(heading),
        source_status="",
        official_url=CIVD,
        detail_status="available",
        evidence=evidence,
    )


def civd_announcements(resource: Callable) -> CheckResult | None:
    """Read both announcement tabs through the search used by the visitor page."""
    items = {}
    pages = 0
    whole = True
    for kind in (1, 3):
        url, method = CIVD_SEARCH, "POST"
        body = urlencode({"type": kind, "keyword": ""}).encode()
        total, count = None, 0
        for _ in range(30):
            headers = {"X-Requested-With": "XMLHttpRequest"}
            if body:
                headers["Content-Type"] = (
                    "application/x-www-form-urlencoded; charset=UTF-8"
                )
            try:
                doc = resource(method, url, body, headers)
            except FetchError:
                whole = False
                break
            if (
                doc.status != 200
                or doc.authenticated
                or doc.content_type != "text/html"
            ):
                whole = False
                break
            page = _document(doc.text)
            pages += 1
            for card in page.css(".card-body"):
                if item := _civd_item(card):
                    count += 1
                    items[item.title.casefold(), item.organizer, item.description] = (
                        item
                    )
            banner = re.search(r"(\d{1,5}) items was found", doc.text)
            if banner and total is None:
                total = int(banner[1])
            following = page.css_first('a[title="Next"][href]')
            target = following.attributes["href"] if following else ""
            if not re.fullmatch(
                re.escape(CIVD_SEARCH) + rf"\?type={kind}&keyword=&d-\d+-p=\d+", target
            ):
                break
            url, method, body = target, "GET", None
        whole &= total is None or count == total
    if not items:
        return None
    return CheckResult(
        status="partial",
        items=list(items.values()),
        pages=pages,
        list_url=CIVD,
        reason="Seluruh pengumuman terbaca. Isi lampiran belum dibaca."
        if whole
        else "Sebagian halaman pengumuman atau lampiran belum terbaca.",
    )


KAI = "https://rapid.kai.id/kai/portal.promise#lelangTable"
MRT = "https://eproc.jakartamrt.co.id/announcement"
NTB = "https://www.bankntbsyariah.co.id/posts?slug=lelang-pengadaan&page=Lelang%20Pengadaan"


ANCOL = "https://eproc.ancol.com/eProc/tenderannouncement"
PELINDO = "https://p-eproc.pelindo.co.id/pages/tender-umum"
PELINDO_API = "https://pelindo-hub.pelindo.co.id/prod/api/eproc/portal/TenderUmum"


def pelindo_result(
    doc: Document, get_page: Callable[[int], Document]
) -> CheckResult | None:
    rows = []
    pages = 0
    total = None
    for number in range(1, 6):
        try:
            if number > 1:
                doc = get_page(number)
            if (
                doc.status != 200
                or doc.content_type != "application/json"
                or doc.authenticated
            ):
                break
            page = json.loads(doc.body)
            batch = page["Data"]
            if (
                page["PageNumber"] != number
                or not isinstance(batch, list)
                or not 0 < len(batch) <= 10
            ):
                break
            if total is None:
                total = page["TotalItems"]
            if type(total) is not int or total < 1 or page["TotalItems"] != total:
                break
        except (FetchError, ValueError, KeyError, TypeError, RecursionError):
            break
        rows.extend(batch)
        pages += 1
        if number * 10 >= total:
            break
    items = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        fields = {
            field: (key, row[key].strip())
            for field, key in [
                ("code", "tracking_number"),
                ("title", "nama"),
                ("category", "bidang"),
                ("location", "lokasi"),
            ]
            if isinstance(row.get(key), str)
        }
        try:
            fields["published_at"] = (
                "Tanggal",
                datetime.strptime(row.get("tanggal", ""), "%m/%d/%Y %H:%M:%S")
                .date()
                .isoformat(),
            )
        except (ValueError, TypeError):
            pass
        evidence = {"official_url": f"Daftar · {PELINDO}"}
        values, _ = _values(fields, "Daftar", evidence)
        if values.get("title") and values.get("code"):
            items[values["code"]] = TenderData(
                **values,
                official_url=PELINDO,
                source_status="",
                detail_status="unavailable",
                evidence=evidence,
            )
    if items:
        return CheckResult(
            status="partial",
            items=list(items.values()),
            pages=pages,
            list_url=PELINDO,
            reason=f"{len(items)} dari {total} paket Pelindo terbaca. Detail dan arsip belum lengkap.",
        )
    return None


def ancol_announcements(resource: Callable) -> CheckResult | None:
    items = {}
    pages = 0
    complete = True
    total = None
    for number in range(1, 6):
        body = urlencode(
            dict(skip=(number - 1) * 15, page=number, pagesize=15)
        ).encode()
        try:
            doc = resource(
                "POST",
                urljoin(ANCOL, "tenderAnnouncementManage"),
                body,
                {
                    "Content-Type": "application/x-www-form-urlencoded",
                    "X-Requested-With": "XMLHttpRequest",
                },
            )
            if (
                doc.status != 200
                or doc.authenticated
                or doc.content_type != "application/json"
            ):
                break
            page = json.loads(doc.body)
            rows = page["result"]
            if (
                page["Status"] != 0
                or not isinstance(rows, list)
                or not 0 < len(rows) <= 15
                or type(page["totalcount"]) is not int
            ):
                break
            if total is not None and total != page["totalcount"]:
                break
            total = page["totalcount"]
        except (FetchError, ValueError, KeyError, TypeError, RecursionError):
            break
        before = len(items)
        pages += 1
        for row in rows:
            if not isinstance(row, dict):
                complete = False
                continue
            fields = {
                field: (key, row[key].strip())
                for field, key in [
                    ("code", "ptm_number"),
                    ("title", "ptm_subject_of_work"),
                    ("organizer", "ptm_district"),
                    ("requirements", "ptp_klasifikasi_peserta"),
                    ("category", "q_info"),
                    ("source_status", "statusCaption"),
                ]
                if isinstance(row.get(key), str)
            }
            for field, key in [
                ("registration_start", "ptp_reg_opening_date"),
                ("registration_end", "ptp_reg_closing_date"),
            ]:
                match = re.fullmatch(r"/Date\((\d{13})\)/", str(row.get(key)))
                if match:
                    fields[field] = (
                        key,
                        datetime.fromtimestamp(int(match[1]) / 1000, UTC).isoformat(),
                    )
            evidence = {"official_url": f"Daftar · {ANCOL}"}
            values, _ = _values(fields, "Daftar", evidence)
            if not values.get("code") or not values.get("title"):
                complete = False
                continue
            valid = (
                len(values) == 8
                and values["registration_end"] >= values["registration_start"]
            )
            complete &= valid and values["code"] not in items
            values.setdefault("source_status", "")
            items[values["code"]] = TenderData(
                **values,
                official_url=ANCOL,
                detail_status="available" if valid else "unavailable",
                evidence=evidence,
            )
        if len(items) == before or len(items) >= total:
            break
    if not items:
        return None
    complete &= len(items) == total
    return CheckResult(
        status="complete" if complete else "partial",
        items=list(items.values()),
        pages=pages,
        list_url=ANCOL,
        reason=None
        if complete
        else "Sebagian pengumuman atau jadwal Ancol belum lengkap.",
    )


def _mrt_login_only(url: str, fetch: Callable) -> bool:
    try:
        doc = fetch(url)
    except FetchError:
        return False
    return (
        doc.status == 200
        and "silahkan login untuk melihat detail pengadaan" in doc.text.casefold()
    )


def mrt_announcements(
    initial: Document, resource: Callable, fetch: Callable | None = None
) -> CheckResult | None:
    token = _document(initial.text).css_first('meta[name="csrf-token"]')
    if not token or not token.attributes.get("content"):
        return None
    items = {}
    pages = 0
    last = 5
    for number in range(1, 41):
        body = urlencode(
            {
                "_token": token.attributes["content"],
                "type": "",
                "param[search]": "",
                "param[showing]": "36",
                "page": number,
            }
        ).encode()
        try:
            doc = resource(
                "POST",
                MRT + "/getProc",
                body,
                {
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "X-Requested-With": "XMLHttpRequest",
                },
            )
            if doc.status != 200 or doc.authenticated:
                break
            data = json.loads(doc.body)
            if not isinstance(data["html"], str):
                break
            if number == 1 and type(data.get("maxpage")) is int and data["maxpage"] > 0:
                last = min(40, data["maxpage"])
            page = _document(data["html"])
        except (FetchError, TypeError, KeyError, ValueError, RecursionError):
            break
        prior = len(items)
        for card in page.css("a[href]")[:50]:
            # The portal appends a session token. Persist only the public path.
            url = urljoin(MRT, (card.attributes["href"] or "").split("?", 1)[0])
            title = card.css_first(".pi-card-title")
            if (
                not re.fullmatch(re.escape(MRT) + r"/detail/[A-Za-z0-9_-]+", url)
                or not title
                or not _text(title)
                or EXCLUDE.search(_text(title))
            ):
                continue
            fields = {"title": ("Judul", _text(title))}
            if status := card.css_first(".badge"):
                fields["source_status"] = ("Status", _text(status))
            period = card.css_first(".sec-content")
            if period and " - " in _text(period):
                start, end = _text(period).split(" - ", 1)
                fields["registration_start"] = ("Awal pendaftaran", start)
                fields["registration_end"] = ("Akhir pendaftaran", end)
            sections = card.css(".sec-content")
            if len(sections) == 2 and (stage := _text(sections[1])):
                fields["description"] = ("Tahap", f"Tahap: {stage[:250]}")
            evidence = {"official_url": f"Daftar · {url}"}
            values, _ = _values(fields, "Daftar", evidence)
            if not values.get("title"):
                continue
            values.setdefault("source_status", "")
            items[url] = TenderData(
                **values,
                official_url=url,
                detail_status="unavailable",
                evidence=evidence,
            )
        if len(items) == prior:
            break
        pages += 1
        if number >= last or number == data.get("maxpage"):
            break
    if items:
        # Every detail uses one template, so three samples show whether it is locked.
        samples = list(items)[:: max(1, len(items) // 3)][:3]
        locked = fetch is not None and all(
            _mrt_login_only(url, fetch) for url in samples
        )
        if locked:
            for item in items.values():
                item.detail_status = "access_required"
        return CheckResult(
            status="partial",
            items=list(items.values()),
            pages=pages,
            list_url=MRT,
            reason="Seluruh kartu publik terbaca. Detail hanya tersedia setelah login."
            if locked
            else "Kartu publik MRT terbaca. Detail dan arsip belum lengkap.",
        )
    return None


def ntb_announcements(resource: Callable) -> CheckResult | None:
    endpoint = (
        "https://admin.bankntbsyariah.co.id/api/news-post-by-menu/lelang-pengadaan"
    )
    pages = 0
    items = {}
    for number in range(1, 6):
        try:
            doc = resource("GET", f"{endpoint}?limit=50&page={number}", None, {})
            if (
                doc.status != 200
                or doc.authenticated
                or doc.content_type != "application/json"
            ):
                break
            page = json.loads(doc.body)["data"]
            rows = page["data"]
            if page["current_page"] != number or not isinstance(rows, list) or not rows:
                break
        except (FetchError, TypeError, KeyError, ValueError, RecursionError):
            break
        pages += 1
        for row in rows[:50]:
            if not isinstance(row, dict):
                continue
            title, slug = row.get("title"), row.get("slug")
            if (
                not isinstance(title, str)
                or not title.strip()
                or EXCLUDE.search(title)
                or not isinstance(slug, str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{1,500}", slug)
            ):
                continue
            url = "https://www.bankntbsyariah.co.id/posts/" + slug
            evidence = {"official_url": f"Daftar · {url}", "title": f"Daftar · {title}"}
            fields = {}
            if isinstance(row.get("date"), str):
                fields["published_at"] = ("Tanggal", row["date"])
            if isinstance(row.get("content"), str):
                text = _text(_document(row["content"]).body)
                if text:
                    fields["description"] = ("Uraian", text[:12000])
            values, _ = _values(fields, "Artikel", evidence)
            links = []
            if isinstance(row.get("document"), list):
                for src in row["document"][:8]:
                    if (
                        isinstance(src, str)
                        and src.startswith(
                            "https://asset.bankntbsyariah.co.id/images/news/"
                        )
                        and src.lower().endswith(".pdf")
                    ):
                        try:
                            links.append(
                                PortalLink(
                                    kind="attachment",
                                    url=quote(src, safe=":/%"),
                                    title="Pengumuman",
                                )
                            )
                        except ValueError:
                            continue
            items[url] = TenderData(
                **values,
                title=title.strip(),
                source_status="",
                official_url=url,
                links=links,
                detail_status="available"
                if values.get("description")
                else "unavailable",
                evidence=evidence,
            )
        if page.get("last_page") == number:
            break
    if items:
        return CheckResult(
            status="partial",
            items=list(items.values()),
            pages=pages,
            list_url=NTB,
            reason="Artikel pengadaan terbaca. Lampiran belum seluruhnya diverifikasi.",
        )
    return None


def kai_announcements(resource: Callable) -> CheckResult | None:
    endpoint = urljoin(KAI, "getListPengadaanOnlinePagging.promise?id=1")
    items = {}
    offset = pages = 0
    for draw in range(1, 6):
        body = urlencode(
            dict(
                draw=draw,
                start=offset,
                length=100,
                orgId="",
                startDate2="",
                endDate2="",
            )
        ).encode()
        try:
            doc = resource(
                "POST",
                endpoint,
                body,
                {
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "X-Requested-With": "XMLHttpRequest",
                },
            )
            if (
                doc.status != 200
                or doc.authenticated
                or doc.content_type != "application/json"
            ):
                break
            data = json.loads(doc.body)
            rows, total = data["aaData"], data["iTotalDisplayRecords"]
            if (
                not isinstance(rows, list)
                or not 0 < len(rows) <= 100
                or type(total) is not int
                or total < offset + len(rows)
            ):
                break
        except (FetchError, ValueError, TypeError, KeyError, RecursionError):
            break
        before = len(items)
        for row in rows:
            if not isinstance(row, dict) or not isinstance(
                row.get("inisialisasi"), dict
            ):
                continue
            info = row["inisialisasi"]
            fields = {}
            for name, key, source in [
                ("title", "njdl", row),
                ("organizer", "nisi", row),
                ("code", "pnoP", info),
                ("description", "pket", info),
            ]:
                value = source.get(key)
                if isinstance(value, str) and value.strip():
                    fields[name] = (key, value.strip()[:12000])
            details = []
            rks = info.get("prksNo")
            if isinstance(rks, str) and rks.strip() not in {"", "-"}:
                details.append(f"Nomor RKS: {rks.strip()[:240]}")
            # Keep the original decimal notation; the feed omits the currency.
            estimate = info.get("phps")
            if isinstance(estimate, str) and re.fullmatch(
                r"[1-9]\d{0,17}(?:\.\d{1,2})?", estimate
            ):
                details.append(f"HPS: {estimate} (mata uang tidak dicantumkan)")
            if details:
                details.append(fields.get("description", ("", ""))[1])
                fields["description"] = (
                    "RKS / HPS / Keterangan",
                    "\n".join(details).strip()[:12000],
                )
            stamp = row.get("ntglAwl")
            if type(stamp) is int and 946684800000 <= stamp < 4102444800000:
                fields["published_at"] = (
                    "ntglAwl",
                    datetime.fromtimestamp(stamp / 1000, UTC).isoformat(),
                )
            evidence = {"official_url": f"Daftar · {KAI}"}
            values, _ = _values(fields, "Pengumuman", evidence)
            if values.get("title") and values.get("code"):
                items[values["code"]] = TenderData(
                    **values,
                    source_status="",
                    detail_status="available"
                    if values.get("description")
                    else "unavailable",
                    official_url=KAI,
                    evidence=evidence,
                )
        if len(items) == before:
            break
        pages += 1
        offset += len(rows)
        if offset >= total:
            break
    if not items:
        return None
    return CheckResult(
        status="partial",
        items=list(items.values()),
        pages=pages,
        list_url=KAI,
        reason="Pengumuman KAI terbaca. Dokumen dan jadwal lengkap belum terverifikasi.",
    )


VALE = "https://eproc.valeindonesia.co.id/#/pengumuman-pengadaan-client"


def public_listing(home: str, resource: Callable) -> CheckResult | None:
    """Issue the public listing queries used by PLN and Vale's visitor pages."""
    pages = 0
    items = {}
    all_read = True
    endpoints = ("alldata", "alldatakhs") if home == PLN else ("ByIsOpen",)
    for endpoint in endpoints:
        offset = 0
        for number in range(1, 6):
            try:
                if home == PLN:
                    url = f"https://eproc.pln.co.id/portal/pengumuman_pengadaan/{endpoint}?draw={number}&start={offset}&length=50&mysearch=&kd_wilayah=&tgl_awal=&tgl_akhir="
                    doc = resource(
                        "GET", url, None, {"X-Requested-With": "XMLHttpRequest"}
                    )
                else:
                    url = "https://eproc.valeindonesia.co.id/PTVI.EPROC.WEBAPI/apps/vale/api/admin/announcement/ByIsOpen"
                    doc = resource(
                        "POST",
                        url,
                        json.dumps({"Offset": offset, "Limit": 50}).encode(),
                        {"Content-Type": "application/json"},
                    )
                if (
                    doc.status != 200
                    or doc.authenticated
                    or doc.content_type
                    not in {"application/json", "text/plain", "text/html"}
                ):
                    raise ValueError
                data = json.loads(doc.body)
                if home == PLN:
                    rows, total = (
                        data["data"]["pengumumanPengadaanList"],
                        data["recordsFiltered"],
                    )
                    if isinstance(total, str) and total.isdecimal():
                        total = int(total)
                else:
                    rows, total = data["List"], data["Count"]
                if (
                    not isinstance(rows, list)
                    or type(total) is not int
                    or total < 0
                    or offset + len(rows) > total
                    or (not rows and offset < total)
                ):
                    raise ValueError
            except (FetchError, ValueError, TypeError, KeyError, RecursionError):
                all_read = False
                break
            pages += 1
            mapping = (
                {
                    "title": "namaPengadaan",
                    "code": "noPengadaan",
                    "method": "metode",
                    "category": "kategoriPengadaan",
                    "organizer": "namaWilayah",
                    "source_status": "tahapPengadaan",
                    "requirements": "kualifikasiPenyedia",
                }
                if home == PLN
                else {
                    "title": "TenderName",
                    "code": "TenderCode",
                    "category": "CommodityName",
                    "registration_start": "StartDate",
                    "registration_end": "EndDate",
                }
            )
            before = len(items)
            for row in rows[:100]:
                if not isinstance(row, dict):
                    all_read = False
                    continue
                fields = {
                    name: (key, row[key].strip())
                    for name, key in mapping.items()
                    if isinstance(row.get(key), str)
                }
                if home == PLN:
                    terms = []
                    for key, label in [
                        ("tglPublish", "Publikasi"),
                        ("jenisPengadaan", "Jenis pengadaan"),
                        ("jenisKontrak", "Kontrak"),
                        ("penyampaianDok", "Penyampaian dokumen"),
                        ("evaluasiPenawaran", "Evaluasi"),
                        ("keterangan", "Keterangan"),
                    ]:
                        value = row.get(key)
                        if isinstance(value, str) and value.strip() not in {"", "-"}:
                            terms.append(f"{label}: {value.strip()}")
                    if terms:
                        fields["description"] = ("Pengumuman", "\n".join(terms)[:12000])
                    try:
                        day = datetime.strptime(
                            row.get("tglPublish", ""), "%d/%m/%Y %H:%M"
                        ).date()
                        fields["published_at"] = ("tglPublish", day.isoformat())
                    except (TypeError, ValueError):
                        pass
                evidence = {"official_url": f"Daftar · {home}"}
                values, _ = _values(fields, "Daftar", evidence)
                if not values.get("title") or not values.get("code"):
                    all_read = False
                    continue
                values.setdefault("source_status", "")
                items[values["code"]] = TenderData(
                    **values,
                    official_url=home,
                    detail_status="unavailable",
                    evidence=evidence,
                )
            offset += len(rows)
            if offset >= total:
                break
            if len(items) == before:
                all_read = False
                break
        else:
            all_read = False
    if items:
        return CheckResult(
            status="partial",
            items=list(items.values()),
            pages=pages,
            list_url=home,
            reason="Daftar terbaca, detail atau halaman lanjutan belum lengkap.",
        )
    if all_read and pages:
        return CheckResult(status="complete", items=[], pages=pages, list_url=home)
    return None


AIRPORTS = "https://iaproc.injourneyairports.id/"
PENGADAAN = "https://tender.pengadaan.com/tender"
ENDPOINTS = {
    AIRPORTS: AIRPORTS + "v1/api/announcements",
    PENGADAAN: "https://tender.pengadaan.com/api/v1/tenders",
}
AIRPORT_FIELDS = {
    "organizer": "procurement_location_name",
    "title": "title",
    "source_status": "progress_status",
    "location": "location_name",
    "published_at": "announcement_date",
    "registration_start": "join_start_date",
    "registration_end": "join_end_date",
}


def _enrich(item: TenderData, row: dict, home: str, fetch: Callable, deadline: float):
    if home == AIRPORTS:
        # The download URL is temporary. Keep the stable listing as the source.
        url = row.get("file_path")
        if not isinstance(url, str) or not re.fullmatch(
            re.escape(AIRPORTS) + r"v1/api/show-file/[A-Za-z0-9_=%+-]+", url
        ):
            return
        doc = fetch(url)
        if (
            doc.status != 200
            or doc.authenticated
            or doc.content_type != "application/pdf"
            or not doc.body.startswith(b"%PDF-")
        ):
            return
        text, complete = _pdf_text(doc.body, deadline)
        if text:
            item.description = text
            item.evidence["description"] = (
                f"PDF · {row.get('file_name') or 'Pengumuman'}: {text[:180]}"
            )
            if complete:
                item.detail_status = "available"
        return
    ident = row.get("id")
    if not isinstance(ident, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", ident):
        return
    doc = fetch(f"{ENDPOINTS[home]}/{ident}")
    if doc.status != 200 or doc.authenticated or doc.content_type != "application/json":
        return
    detail = json.loads(doc.body)
    if (
        not isinstance(detail, dict)
        or detail.get("id") != ident
        or detail.get("title") != row["title"]
    ):
        return
    for name, key in [
        ("method", "procurementMethod"),
        ("location", "workLocation"),
        ("category", "category"),
    ]:
        value = detail.get(key)
        if isinstance(value, str) and value.strip():
            setattr(item, name, value.strip())
            item.evidence[name] = f"Detail · {key}: {value}"
    if detail.get("tenderNumber"):
        item.evidence["tender_number"] = (
            f"Detail · tenderNumber: {detail['tenderNumber']}"
        )
    item.detail_status = "available"


TENDER_FIELDS = {
    "title": "title",
    "organizer": "organizerName",
    "source_status": "publicationStatusLabel",
    "category": "category",
}


def announcements(home: str, fetch: Callable[[str], Document]) -> CheckResult | None:
    endpoint = ENDPOINTS[home]
    mapping = AIRPORT_FIELDS if home == AIRPORTS else TENDER_FIELDS
    items = {}
    details = {}
    deadline = monotonic() + 140
    pages = 0
    recent_pages, archive_pages = 5, 15
    number, stop = 1, recent_pages
    archive_start = None
    while number <= stop and monotonic() < deadline:
        try:
            url = endpoint if number == 1 else f"{endpoint}?page={number}"
            if home == PENGADAAN:
                url = f"{endpoint}?page={number}&limit=50"
            doc = fetch(url)
            if (
                doc.status != 200
                or doc.content_type != "application/json"
                or doc.authenticated
            ):
                break
            data = json.loads(doc.body)
            if home == AIRPORTS:
                if data["status"] is not True:
                    break
                page = data["data"]["announcements"]
                rows = page["data"]
                current, last = page.get("current_page", 1), page.get("last_page")
            else:
                page = data["meta"]["pagination"]
                rows = data["data"]
                current, last = page["page"], page["totalPages"]
            if not isinstance(rows, list) or current != number:
                break
        except (FetchError, ValueError, KeyError, TypeError, RecursionError):
            break
        if number == 1 and type(last) is int and last > recent_pages:
            windows = (last - recent_pages + archive_pages - 1) // archive_pages
            cycle = int(time() // CYCLE_SECONDS)
            archive_start = recent_pages + 1 + (cycle % windows) * archive_pages
            stop = min(last, archive_start + archive_pages - 1)
        pages += 1
        for row in rows[:100]:
            if not isinstance(row, dict) or (
                home == AIRPORTS and row.get("type") != "pengumuman_tender_umum"
            ):
                continue
            fields = {
                name: (key, row[key].strip())
                for name, key in mapping.items()
                if isinstance(row.get(key), str)
            }
            if home == PENGADAAN:
                category = row.get("category")
                if isinstance(category, dict) and isinstance(category.get("name"), str):
                    fields["category"] = ("category.name", category["name"])
                for field, key in [
                    ("budget", "budgetAmount"),
                    ("hps", "estimateAmount"),
                ]:
                    raw = str(row.get(key))
                    if re.fullmatch(r"[1-9][0-9]{0,17}", raw):
                        fields[field] = (key, raw)
            evidence = {"official_url": f"Daftar · {home}"}
            values, _ = _values(fields, "Pengumuman", evidence)
            if not values.get("title"):
                continue
            values.setdefault("source_status", "")
            item = TenderData(
                **values,
                official_url=home,
                detail_status="unavailable",
                evidence=evidence,
            )
            key = item.title.casefold(), item.organizer, item.published_at
            items[key] = item
            details[key] = row
        if not rows or last == number:
            break
        number = (
            archive_start if number == recent_pages and archive_start else number + 1
        )
    if items:
        for key, item in list(items.items())[:200]:
            if monotonic() >= deadline:
                break
            try:
                _enrich(item, details[key], home, fetch, deadline)
            except (FetchError, ValueError, RuntimeError, RecursionError):
                continue
        return CheckResult(
            status="partial",
            items=list(items.values()),
            pages=pages,
            list_url=home,
            reason=(
                "Pengumuman terbaru dan sebagian arsip terbaca."
                if pages > recent_pages
                else "Pengumuman terbaru terbaca."
            )
            + " Detail dan arsip belum diperiksa seluruhnya.",
        )
    return None
