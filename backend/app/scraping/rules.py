"""Declarative reading rules. Proposals are tried locally before they are trusted."""

import re
from dataclasses import dataclass
from urllib.parse import urljoin

from pydantic import BaseModel, ConfigDict, field_validator
from selectolax.lexbor import LexborHTMLParser

from app.ai.contract import (
    AnalysisRequest,
    DiscoverResult,
    Evidence,
    InvalidOutput,
    Selector,
)
from app.ai.redact import redact
from app.modules.sources import validate_url
from app.modules.tender_types import PageSample
from app.scraping.http_types import Document
from app.scraping.table import _document, _origin, _text

MAX_SAMPLE = 14_000
MAX_LINKS = 60
KEPT = {"class", "id", "role", "rel", "aria-label"}
REMOVED = (
    "script, style, noscript, template, svg, iframe, object, embed, head, "
    "input, textarea, select, img, video, audio, canvas"
)


class SourceRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    list_url: str
    rows: Selector | None = None
    title: Selector | None = None
    link: Selector | None = None
    code: Selector | None = None
    next: Selector | None = None

    @field_validator("list_url")
    @classmethod
    def safe_url(cls, value: str) -> str:
        return validate_url(value).original


@dataclass(frozen=True)
class RuleCandidate:
    id: str
    rule: SourceRule
    proven: bool


def make_sample(document: Document) -> PageSample | None:
    if document.authenticated:
        return None
    page = _document(document.text)
    for node in page.css(REMOVED):
        node.decompose()
    links: dict[str, str] = {}
    for node in page.css("body *"):
        href = node.attributes.get("href") if node.tag == "a" else None
        for name in list(node.attributes):
            if name not in KEPT or not node.attributes[name]:
                del node.attrs[name]
        if href and len(links) < MAX_LINKS:
            try:
                target = validate_url(urljoin(document.url, href.strip())).original
                same = _origin(target) == _origin(document.url)
            except ValueError:
                continue
            if same and not href.lstrip().startswith("#"):
                name = f"l{len(links) + 1}"
                links[name] = target
                node.attrs["href"] = name
    if page.body is None:
        return None
    html = re.sub(r"<!--.*?-->", "", page.body.html or "", flags=re.S)
    html = redact(re.sub(r"\s+", " ", html))[:MAX_SAMPLE]
    if not _text(_document(html).body):
        return None
    links = {name: url for name, url in links.items() if f'href="{name}"' in html}
    return PageSample(url=document.url, html=html, links=links)


def discover_request(sample: PageSample) -> AnalysisRequest:
    return AnalysisRequest(
        task="discover", evidence=[Evidence(id="page", text=sample.html)]
    )


def _select(page: LexborHTMLParser, selector: str) -> list:
    try:
        return page.css(selector)
    except Exception:
        raise InvalidOutput("invalid_selector") from None


def rule_from_result(result: DiscoverResult, sample: PageSample) -> SourceRule | None:
    """Check a proposal against the sample it was made from."""
    if result.kind == "none":
        return None
    if result.kind == "link":
        if result.link_id not in sample.links:
            raise InvalidOutput("unknown_link")
        return SourceRule(list_url=sample.links[result.link_id])
    page = _document(sample.html)
    rows = _select(page, result.rows)
    for selector in (result.title, result.link, result.code, result.next):
        if selector:
            _select(page, selector)
    if not any((title := row.css_first(result.title)) and _text(title) for row in rows):
        raise InvalidOutput("no_rows")
    return SourceRule(
        list_url=sample.url,
        **result.model_dump(include={"rows", "title", "link", "code", "next"}),
    )
