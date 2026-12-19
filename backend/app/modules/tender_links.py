"""Recognize a tender when its portal writes a new link on every page load."""

import json
import re
from urllib.parse import urlsplit

BANK_JATIM = "https://www.bankjatim.co.id/id/informasi/lelang-pengadaan"
BANK_JATIM_FILES = "https://www.bankjatim.co.id/files/pengumuman/"


def is_bank_jatim_pdf(url: str) -> bool:
    return url.startswith(BANK_JATIM_FILES) and urlsplit(url).path.lower().endswith(
        ".pdf"
    )


def bank_jatim_download_caption(url: str, description: str | None) -> bool:
    return (
        url.startswith(BANK_JATIM + "/")
        and " ".join((description or "").casefold().split()) == "kategori : download"
    )


# Laravel encrypts link parameters with a random value, so the base64 JSON always
# starts with {"iv": but never repeats.
SEALED = re.compile(r"eyJpdiI6[A-Za-z0-9+/_-]+(?:=|%3D)*")
ROTATING_PORTALS = ("https://dpt.um.ac.id/", "https://quotation.integrasi.uns.ac.id/")
UNPAD = re.compile(
    r"(https://eproc\.unpad\.ac\.id/index\.php/home/detail/[^/?#]+)/\d{1,3}"
)


def is_sealed(url: str) -> bool:
    return url.startswith(ROTATING_PORTALS) and SEALED.search(url) is not None


def stable_url(url: str) -> str:
    """Drop the parts that change between visits. The result is only for comparison."""
    if match := UNPAD.fullmatch(url):
        return match[1]
    return SEALED.sub("~", url) if is_sealed(url) else url


def tender_key(url: str, title: str, mark: str | None) -> str:
    """Name a tender across checks. A sealed link says nothing, so use its list row."""
    if not is_sealed(url):
        return stable_url(url)
    return json.dumps(
        [stable_url(url), " ".join(title.casefold().split()), mark], ensure_ascii=False
    )
