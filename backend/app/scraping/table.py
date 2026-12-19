"""Read static, public tender tables and their detail pages."""

import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from datetime import UTC, date, datetime, timedelta, timezone
from time import time
from urllib.parse import urljoin, urlsplit
from zlib import crc32

from selectolax.lexbor import LexborHTMLParser, LexborNode

from app.modules.sources import validate_url
from app.modules.tender_links import is_sealed, tender_key
from app.modules.tender_types import CheckResult, TenderData

CYCLE_SECONDS = 6 * 3600
LEADING_DETAILS = 5
# A stored detail is read again about every two days.
REFRESH_CYCLES = 8
LABELS = {
    "code": (
        "kode",
        "kode tender",
        "kode lelang",
        "kode paket",
        "kode rup",
        "id paket",
        "nomor pengadaan",
        "nomor pengumuman",
        "no. rfq",
        "reference number",
        "tender id",
        "tender number",
        "tender reference",
    ),
    "title": (
        "nama paket",
        "nama tender",
        "nama lelang",
        "judul paket",
        "judul",
        "judul pekerjaan",
        "nama perkerjaan",
        "nama pengadaan",
        "paket pengadaan",
        "subyek pekerjaan",
        "title",
        "tender title",
        "tender name",
        "nama pekerjaan",
    ),
    "organizer": (
        "instansi",
        "penyelenggara",
        "satuan kerja",
        "unit kerja",
        "procuring entity",
        "organizer",
    ),
    "location": ("lokasi", "lokasi pekerjaan", "location"),
    "category": ("kategori", "jenis pengadaan"),
    "description": ("uraian", "uraian pekerjaan", "deskripsi", "lingkup pekerjaan"),
    "method": ("metode", "metode pengadaan", "metode pemilihan"),
    "requirements": ("persyaratan", "syarat", "syarat kualifikasi", "kualifikasi"),
    "source_status": ("status", "status tender", "tahap", "tahap tender", "tahapan"),
    "official_url": ("detail", "details", "tautan", "tautan resmi", "aksi"),
    "hps": ("hps", "nilai hps", "nilai total hps", "total hps"),
    "budget": ("pagu", "nilai pagu", "nilai pagu paket", "pagu anggaran"),
    "registration_start": (
        "awal pendaftaran",
        "mulai pendaftaran",
        "pembukaan pendaftaran",
    ),
    "registration_end": (
        "akhir pendaftaran",
        "batas pendaftaran",
        "batas akhir pendaftaran",
        "penutupan pendaftaran",
        "terakhir pendaftaran",
        "registration deadline",
    ),
    "offer_end": ("batas penawaran", "akhir penawaran", "batas pemasukan penawaran"),
    "published_at": (
        "tanggal pengumuman",
        "tanggal publikasi",
        "tanggal tayang",
        "publication date",
        "published on",
    ),
}
FIELDS = {label: field for field, labels in LABELS.items() for label in labels}
DETAIL_FIELDS = FIELDS | {
    "deskripsi pekerjaan": "description",
    "klasifikasi peserta": "requirements",
    "jenis pekerjaan": "category",
    "tipe pengadaan": "category",
    "uraian singkat pekerjaan": "description",
    "ruang lingkup": "description",
    "persyaratan peserta": "requirements",
    "tahapan saat ini": "detail_stage",
    "tahap paket saat ini": "detail_stage",
    "procurement process": "method",
    "office": "organizer",
    "reference": "code",
    "description": "description",
    "beneficiary countries or territories": "location",
    "published on": "published_at",
}
DATE_FIELDS = {"registration_start", "registration_end", "offer_end", "published_at"}
MONEY_FIELDS = {"hps", "budget"}
MISSING = {"", "-", "–", "—", "n/a", "tidak tersedia", "belum tersedia"}
EMPTY = {
    "tidak ada data",
    "tidak ada paket",
    "tidak ada tender",
    "belum ada paket",
    "no data available in table",
    "no matching records found",
}
ACCESS = {
    "akses ditolak",
    "authentication required",
    "masuk sebagai penyedia",
    "perlu akun",
    "silakan login",
    "silakan masuk",
    "sesi kedaluwarsa",
    "session expired",
}
MONTHS = {
    name: month
    for month, name in enumerate(
        "januari februari maret april mei juni juli agustus september oktober november desember".split(),
        start=1,
    )
}
MONTHS.update({name[:3]: month for name, month in MONTHS.items()})
MONTHS.update({"may": 5, "aug": 8, "oct": 10, "dec": 12})
ZONES = {"wib": 7, "wita": 8, "wit": 9}
RUPIAH = re.compile(
    r"(?:rp\.?\s*|idr\s*)?([0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)(?:,00?)?", re.I
)
PORTAL_DATE = re.compile(
    r"([0-9]{1,2})[ /-]([0-9]{1,2}|[a-z]+)[ /-]([0-9]{4})"
    r"(?:\s+([0-9]{1,2})[.:]([0-9]{2})(?::([0-9]{2}))?\s*(wib|wita|wit))?",
    re.I,
)


class DetailAccessRequired(Exception):
    """A detail response requires authorized portal access."""


def _document(html: str) -> LexborHTMLParser:
    document = LexborHTMLParser(html)
    for node in document.css(
        "script, style, template, noscript, [hidden], [aria-hidden='true']"
    ):
        # An open dialog marks the page behind it as hidden. That is still the page.
        if "aria-hidden" in node.attributes and node.parent == document.body:
            if node.tag not in {"script", "style", "template", "noscript"}:
                continue
        node.decompose()
    return document


def _text(node: LexborNode) -> str:
    return " ".join(node.text(separator=" ", strip=True).split())


def _normalized(text: str) -> str:
    return text.casefold().rstrip(" :.!")


def _verification_required(document: LexborHTMLParser) -> bool:
    """Detect a one-time code or CAPTCHA page that only the user may complete."""
    if document.css_first("input[type='password']"):
        return False
    return bool(
        document.css_first(
            "input[autocomplete='one-time-code'], input[name='otp' i], "
            "input[name='otp_code' i], input[name='kode_otp' i]"
        )
        or (
            document.css_first(
                ".g-recaptcha, .h-captcha, .cf-turnstile, iframe[src*='captcha' i]"
            )
            and document.css_first("table, article, main p") is None
        )
    )


def _access_required(document: LexborHTMLParser) -> bool:
    # A public package list can include an optional vendor sign-in dialog.
    passwords = document.css("form input[type='password']")
    optional_login = document.css_first("a[href*='paket_detil/']") is not None and len(
        document.css(".modal form input[type='password']")
    ) == len(passwords)
    return (
        (bool(passwords) and not optional_login)
        or _verification_required(document)
        or any(
            _normalized(_text(node)) in ACCESS
            for node in document.css("title, h1, h2, [role='alert']")
        )
    )


def _rows(table: LexborNode) -> Iterator[list[LexborNode]]:
    for row in table.css("tr"):
        parent = row.parent
        if parent.tag in {"thead", "tbody", "tfoot"}:
            parent = parent.parent
        if parent == table and row.parent.tag != "tfoot":
            yield [cell for cell in row.iter() if cell.tag in {"th", "td"}]


def _headers(cells: list[LexborNode]) -> dict[str, tuple[int, str]]:
    return {
        FIELDS[label]: (index, original)
        for index, cell in enumerate(cells)
        if (label := _normalized(original := _text(cell))) in FIELDS
    }


def _table(
    document: LexborHTMLParser,
) -> tuple[dict[str, tuple[int, str]], Iterator[list[LexborNode]]] | None:
    for table in document.css("table"):
        rows = _rows(table)
        for cells in rows:
            headers = _headers(cells)
            if "title" in headers and len(headers) > 1:
                body = document.css_first("table#tbToDo")
                if (
                    body is not None
                    and body != table
                    and headers.get("code", (None, ""))[1].lower() == "no. rfq"
                ):
                    return headers, _rows(body)
                return headers, rows
    return None


def _origin(url: str) -> tuple[str, str, int]:
    parts = urlsplit(url)
    hostname = parts.hostname.encode("idna").decode("ascii").lower()
    default_port = 443 if parts.scheme == "https" else 80
    return parts.scheme, hostname, parts.port or default_port


def _detail_url(list_url: str, cells: list[LexborNode]) -> str | None:
    for cell in cells:
        for link in cell.css("a[href], button[data-url]"):
            if link.tag == "button":
                href = link.attributes["data-url"] or ""
                if (
                    urlsplit(list_url).hostname != "procurement.pelni.co.id"
                    or _normalized(_text(link)) != "lihat"
                    or not href.startswith(
                        (
                            "/welcome/lelang_overview/",
                            "https://procurement.pelni.co.id/welcome/lelang_overview/",
                        )
                    )
                ):
                    continue
            else:
                href = link.attributes["href"]
            if href == "#" and link.attributes.get("data-url"):
                href = link.attributes["data-url"]
            if not href or not href.strip() or href.lstrip().startswith("#"):
                continue
            if any(ord(char) < 32 or 127 <= ord(char) <= 159 for char in href):
                continue
            try:
                url = validate_url(urljoin(list_url, href.strip())).original
                if _origin(url) == _origin(list_url) and url != list_url:
                    return url
            except ValueError:
                continue
    return None


def _date(raw: str) -> date | datetime | None:
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw):
            return date.fromisoformat(raw)
        if re.match(r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ]", raw):
            suffix = re.search(r"\s+(wib|wita|wit)$", raw, re.I)
            if suffix:
                local = datetime.fromisoformat(raw[: suffix.start()])
                if local.tzinfo is None:
                    zone = timezone(timedelta(hours=ZONES[suffix[1].lower()]))
                    return local.replace(tzinfo=zone).astimezone(UTC)
                return None
            value = datetime.fromisoformat(raw)
            return value.astimezone(UTC) if value.tzinfo is not None else None

        weekdays = r"^(?:senin|selasa|rabu|kamis|jumat|jum'at|sabtu|minggu),?\s+"
        raw = re.sub(weekdays, "", raw, flags=re.I)
        match = PORTAL_DATE.fullmatch(raw)
        if match:
            day, raw_month, year, hour, minute, second, zone_name = match.groups()
            month = int(raw_month) if raw_month.isdigit() else MONTHS[raw_month.lower()]
            if hour is None:
                return date(int(year), month, int(day))
            zone = timezone(timedelta(hours=ZONES[zone_name.lower()]))
            return datetime(
                int(year),
                month,
                int(day),
                int(hour),
                int(minute),
                int(second or 0),
                tzinfo=zone,
            ).astimezone(UTC)
    except (OverflowError, ValueError, KeyError):
        return None
    return None


def _rupiah(raw: str) -> int | None:
    # Keep the tax qualifier in evidence, without adding or subtracting tax.
    raw = re.sub(
        r"(?:,-)?\s+(?:\((?:sudah |belum )?termasuk ppn\)|include ppn)$",
        "",
        raw,
        flags=re.I,
    )
    match = RUPIAH.fullmatch(raw)
    if match is None:
        return None
    try:
        return int(match[1].replace(".", ""))
    except ValueError:
        return None


def _values(
    fields: dict[str, tuple[str, str]], source: str, evidence: dict[str, str]
) -> tuple[dict, bool]:
    values = {}
    malformed = False
    for field, (label, raw) in fields.items():
        if field == "official_url" or _normalized(raw) in MISSING:
            continue
        if field in MONEY_FIELDS:
            value = _rupiah(raw)
            if value is not None:
                values["currency"] = "IDR"
        elif field in DATE_FIELDS:
            value = _date(raw)
        else:
            value = raw
        evidence[field] = f"{source} · {label}: {raw}"
        if value is None:
            malformed = True
        else:
            values[field] = value
    return values, malformed


def _detail_fields(document: LexborHTMLParser) -> dict[str, tuple[str, str]]:
    fields = {}
    for row in document.css("tr"):
        cells = list(row.iter())
        if (
            len(cells) != 2
            or _normalized(_text(cells[0]))
            != "pendaftaran dan download dokumen pengadaan"
        ):
            continue
        dates = re.split(r"\s+s\.d\.?\s+", _text(cells[1]), flags=re.I)
        if len(dates) == 2:
            for field, raw in zip(
                ("registration_start", "registration_end"), dates, strict=True
            ):
                fields[field] = (_text(cells[0]), raw.replace(", ", " "))
    for label in document.css(
        "tr > :first-child, dt, td > small:first-child, .form-group > label, .row > span.label, .ungm-list-item > .title"
    ):
        name = _text(label)
        field = DETAIL_FIELDS.get(_normalized(name))
        if not field or field == "official_url":
            continue
        if label.tag == "small":
            value = _text(label.parent).removeprefix(name).lstrip(" :")
        else:
            cell = label.next
            while cell is not None and (
                cell.tag in {"-text", "-comment"}
                or (cell.tag == "td" and _text(cell) in {":", ";"})
            ):
                cell = cell.next
            if (
                cell is None
                or cell.tag not in {"td", "dd", "div", "span"}
                or cell.css_first("select,input[type=password]")
            ):
                continue
            value = _text(cell)
        if value and _normalized(value) not in MISSING:
            field = "detail_stage" if field == "source_status" else field
            fields.setdefault(field, (name, value[:12000]))
    return fields


def plan_details(
    keys: Sequence[str | None],
    known: Mapping[str, str],
    leading: int = LEADING_DETAILS,
    *,
    rotate_all_unread: bool = False,
) -> tuple[list[int], dict[int, str]]:
    """Choose which rows to open now and which keep the status of a stored detail.

    Leading and unread rows come first. Reserve an early slot for due refreshes
    so a large unread backlog cannot consume the entire request budget.
    """
    cycle = int(time() // CYCLE_SECONDS)
    first = min(leading, len(keys))
    unread, refresh, kept = [], [], {}
    for index in range(first, len(keys)):
        key = keys[index]
        if key is None or key not in known:
            unread.append(index)
        elif (crc32(key.encode()) - cycle) % REFRESH_CYCLES:
            kept[index] = known[key]
        else:
            refresh.append(index)
    if len(unread) > (10 if rotate_all_unread else 75):
        # Newest rows come first. Among the rest, rows that always fail must not
        # starve the ones behind them.
        keep, step = (0, 10) if rotate_all_unread else (15, 20)
        newest, older = unread[:keep], unread[keep:]
        windows = (len(older) + step - 1) // step
        start = step * (cycle % windows)
        unread = newest + older[start:] + older[:start]
    if len(refresh) > 3:
        offset = (cycle // REFRESH_CYCLES * 3) % len(refresh)
        refresh = refresh[offset:] + refresh[:offset]
    return [*range(first), *unread[:5], *refresh[:3], *unread[5:], *refresh[3:]], kept


def _read_detail(
    url: str, load_detail: Callable[[str], str], values: dict, evidence: dict[str, str]
) -> bool:
    try:
        document = _document(load_detail(url))
    except DetailAccessRequired:
        values["detail_status"] = "access_required"
        return False
    except Exception:
        # The loader is injected, so keep its exception and request details out of evidence.
        values["detail_status"] = "unavailable"
        return False
    if _access_required(document):
        values["detail_status"] = "access_required"
        return False

    detail_evidence = {}
    detail, malformed = _values(_detail_fields(document), "Detail", detail_evidence)
    if not detail or (
        values.get("code") and detail.get("code", values["code"]) != values["code"]
    ):
        values["detail_status"] = "unavailable"
        return False
    values.update(detail, detail_status="available")
    for field, reference in detail_evidence.items():
        if field in detail or field not in evidence:
            evidence[field] = reference
    return not malformed


def parse_table(
    html: str,
    list_url: str,
    load_detail: Callable[[str], str],
    plan: Callable[[Sequence[str | None]], tuple[list[int], dict[int, str]]]
    | None = None,
) -> CheckResult:
    """Check a known list page using a caller-provided same-origin detail loader."""
    try:
        list_url = validate_url(list_url).original
    except ValueError:
        return CheckResult(status="failed", items=[], reason="URL daftar tidak valid.")

    document = _document(html)
    selected = _table(document)
    if selected is None:
        if _access_required(document):
            return CheckResult(
                status="access_required", items=[], reason="Portal meminta akses."
            )
        return CheckResult(
            status="failed", items=[], reason="Struktur tabel tender tidak dikenali."
        )

    headers, rows = selected
    last_column = max(index for index, _ in headers.values())
    pending = []
    empty = False
    incomplete = False
    for cells in rows:
        if not cells:
            continue
        if _headers(cells) == headers:
            continue  # DataTables clones its header when scrolling is enabled.
        if len(cells) == 1 and _normalized(_text(cells[0])) in EMPTY:
            empty = True
            continue
        if last_column >= len(cells) or any(
            cell.attributes.get("colspan", "1") != "1"
            or cell.attributes.get("rowspan", "1") != "1"
            for cell in cells
        ):
            incomplete = True
            continue

        links = [
            cells[headers[field][0]]
            for field in ("title", "official_url", "code")
            if field in headers
        ]
        detail_url = _detail_url(list_url, links)
        fields = {
            field: (label, _text(cells[index]))
            for field, (index, label) in headers.items()
        }
        evidence = {}
        if urlsplit(list_url).hostname == "epbj-sinanda.unj.ac.id" and detail_url:
            # UNJ reuses one budget classification for many independent detail URLs.
            fields.pop("code", None)
        if (
            urlsplit(list_url).hostname == "silapetro.ub.ac.id"
            and len(cells) == 14
            and headers.get("method", (None,))[0] == 9
        ):
            fields["category"] = ("Jenis", _text(cells[8]))
        values, malformed = _values(fields, "Daftar", evidence)
        if not values.get("title") or not (values.get("code") or detail_url):
            incomplete = True
            continue
        start = _text(cells[0])
        if urlsplit(list_url).hostname == "dpt.um.ac.id" and re.fullmatch(
            r"\d{4}-\d\d-\d\d", start
        ):
            # UM tenders a package again under the same title on another date.
            evidence["contract"] = f"Mulai {start}"
        values.setdefault("source_status", "")
        values.update(official_url=detail_url or list_url, detail_status="unavailable")
        evidence["official_url"] = f"Daftar · {values['official_url']}"
        pending.append((detail_url, values, evidence))
        incomplete |= malformed

    keys = [
        url and tender_key(url, values["title"], evidence.get("contract"))
        for url, values, evidence in pending
    ]
    order, kept = plan(keys) if plan else plan_details(keys, {})
    for index, status in kept.items():
        pending[index][1]["detail_status"] = status
        incomplete |= status != "available"
    for index in order:
        detail_url, values, evidence = pending[index]
        title, title_evidence = values["title"], evidence["title"]
        detail_complete = bool(
            detail_url and _read_detail(detail_url, load_detail, values, evidence)
        )
        if detail_url and is_sealed(detail_url):
            # The list title identifies this tender, also when the detail is not read.
            values["title"], evidence["title"] = title, title_evidence
        incomplete |= not detail_complete
    items = [TenderData(**values, evidence=evidence) for _, values, evidence in pending]

    if not items and (not empty or incomplete):
        return CheckResult(
            status="failed", items=[], reason="Daftar tender belum terkonfirmasi."
        )
    if incomplete or (items and empty):
        return CheckResult(
            status="partial",
            items=items,
            reason="Sebagian baris atau detail tender belum terbaca.",
        )
    return CheckResult(status="complete", items=items)
