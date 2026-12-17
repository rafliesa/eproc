import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from ipaddress import IPv6Address, ip_address
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Source, SourceSchedule

WORKBOOK_PATH = Path(__file__).resolve().parents[3] / "Data" / "Data.xlsx"
DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", re.ASCII)
NUMERIC_HOST_END = re.compile(r"(?:[0-9]+|0x[0-9a-f]*)", re.ASCII)
LOCAL_SUFFIXES = (".localhost", ".local", ".internal", ".lan", ".home.arpa", ".onion")
SESSION_PARAMETER = re.compile(
    r"(?:^|[?&#;/])(?:"
    r"(?:access|refresh|auth|id)[_-]?token|token|session(?:[_-]?id)?|sid|jsessionid|"
    r"phpsessid|api[_-]?key|password|passwd|oauth[_-]?token|session[_-]?token"
    r")=",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SourceURL:
    original: str
    key: str


class WorkbookReadError(Exception):
    pass


def _public_host(host: str) -> bool:
    try:
        address = ip_address(host)
    except ValueError:
        try:
            domain = host.encode("idna").decode("ascii").lower().removesuffix(".")
        except UnicodeError:
            return False
        labels = domain.split(".")
        return (
            len(domain) <= 253
            and len(labels) >= 2
            and all(DNS_LABEL.fullmatch(label) for label in labels)
            and not NUMERIC_HOST_END.fullmatch(labels[-1])
            and not domain.endswith(LOCAL_SUFFIXES)
            and domain != "home.arpa"
        )
    if isinstance(address, IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return address.is_global and not address.is_multicast and not address.is_reserved


def validate_url(value: object) -> SourceURL:
    if not isinstance(value, str) or any(
        ord(char) < 32 or 127 <= ord(char) <= 159 for char in value
    ):
        raise ValueError("invalid_url")
    url = value.strip()
    if not url.isprintable() or any(char.isspace() or char == "\\" for char in url):
        raise ValueError("invalid_url")

    parsed = urlsplit(url)
    if (
        parsed.scheme not in {"https", "http"}
        or not parsed.hostname
        or not _public_host(parsed.hostname)
        or "%" in parsed.hostname
        or parsed.username is not None
        or parsed.netloc.endswith(":")
        or parsed.port == 0
        or (
            parsed.netloc.startswith("[")
            and parsed.netloc.partition("]")[2][:1] not in ("", ":")
        )
    ):
        raise ValueError("invalid_url")

    authority_end = len(parsed.scheme) + len("://") + len(parsed.netloc)
    suffix = url[authority_end:]
    if SESSION_PARAMETER.search(unquote(suffix)):
        raise ValueError("invalid_url")

    # Preserve the original delimiters, port, path, query, and fragment in the comparison.
    normalized = url[:authority_end].lower() + suffix
    # Hash the normalized URL to keep the unique index key small for long URLs.
    return SourceURL(original=url, key=sha256(normalized.encode("utf-8")).hexdigest())


def read_workbook() -> tuple[list[tuple[int | None, SourceURL]], list[dict]]:
    valid = []
    errors = []
    try:
        workbook = load_workbook(
            WORKBOOK_PATH, read_only=True, data_only=False, keep_links=False
        )
        try:
            rows = workbook["List tender"].values
            header = next(rows, ())
            number_column = header.index("No")
            url_column = header.index("Link Eproc")
            url_column_letter = get_column_letter(url_column + 1)
            for row_number, row in enumerate(rows, start=2):
                number, value = row[number_column], row[url_column]
                if number is None and (
                    value is None or isinstance(value, str) and not value.strip()
                ):
                    continue
                source_number = None
                if (
                    type(number) is int
                    or isinstance(number, float)
                    and number.is_integer()
                ):
                    source_number = int(number)
                try:
                    url = validate_url(value)
                except ValueError:
                    errors.append(
                        {
                            "cell": f"{url_column_letter}{row_number}",
                            "source_number": source_number,
                            "code": "invalid_url",
                        }
                    )
                else:
                    valid.append((source_number, url))
        finally:
            workbook.close()
    except (
        OSError,
        BadZipFile,
        InvalidFileException,
        ParseError,
        KeyError,
        ValueError,
    ) as exc:
        raise WorkbookReadError from exc
    return valid, errors


def save_source(
    session: Session,
    url: SourceURL,
    source_number: int | None = None,
    *,
    now: datetime | None = None,
    queue_check: bool = True,
) -> tuple[Source, bool]:
    statement = (
        insert(Source)
        .values(url=url.original, url_key=url.key, source_number=source_number)
        .on_conflict_do_nothing(constraint="uq_sources_url_key")
        .returning(Source)
    )
    created = session.scalar(statement)
    if created is None:
        existing_query = select(Source).where(Source.url_key == url.key)
        if source_number is not None:
            # Serialize workbook provenance updates for an existing manual source.
            existing_query = existing_query.with_for_update()
        stored = session.scalars(existing_query).one()
        if source_number is not None and stored.source_number is None:
            stored.source_number = source_number
    else:
        stored = created

    if queue_check:
        queued_at = datetime.now(UTC) if now is None else now
        offset = int(url.key[:6], 16) % 900
        session.execute(
            insert(SourceSchedule)
            .values(
                source_id=stored.id,
                due_at=queued_at,
                next_at=queued_at + timedelta(hours=6, seconds=offset),
            )
            .on_conflict_do_nothing(index_elements=[SourceSchedule.source_id])
        )
    return stored, created is not None
