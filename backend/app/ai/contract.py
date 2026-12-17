"""Provider-neutral task contracts. Every provider answer is validated here."""

import json
import re
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

SCHEMA_VERSION = 1
PROMPT_VERSION = {"relevance": 1, "discover": 1}
MAX_OUTPUT = 600
HERE = Path(__file__).parent
URL = re.compile(r"https?://|www\.", re.I)

Task = Literal["relevance", "discover"]
Level = Literal["high", "medium", "low", "unknown"]
Selector = Annotated[
    str, Field(min_length=1, max_length=200, pattern=r"^[^\x00-\x1f]+$")
]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class InvalidOutput(ValueError):
    """The answer does not satisfy the contract. Its content is not kept."""


class Evidence(Strict):
    id: str
    text: str


class AnalysisRequest(Strict):
    schema_version: Literal[1] = SCHEMA_VERSION
    task: Task
    evidence: list[Evidence]
    language: Literal["id"] = "id"


class RelevanceResult(Strict):
    schema_version: Literal[1]
    task: Literal["relevance"]
    level: Level
    reason: Annotated[str, Field(min_length=1, max_length=600)]
    evidence_ids: Annotated[list[str], Field(min_length=1, max_length=12)]
    unknowns: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=300)]], Field(max_length=8)
    ]


class DiscoverResult(Strict):
    schema_version: Literal[1]
    task: Literal["discover"]
    kind: Literal["list", "link", "none"]
    link_id: str | None = None
    rows: Selector | None = None
    title: Selector | None = None
    link: Selector | None = None
    code: Selector | None = None
    next: Selector | None = None

    @model_validator(mode="after")
    def complete(self):
        if self.kind == "list" and not (self.rows and self.title and self.link):
            raise ValueError("list needs rows, title and link")
        if self.kind == "link" and not self.link_id:
            raise ValueError("link needs link_id")
        return self


Result = RelevanceResult | DiscoverResult


@lru_cache
def company_profile() -> dict:
    return json.loads((HERE / "profile.json").read_text(encoding="utf-8"))


@lru_cache
def instructions(task: Task) -> str:
    name = f"{task}.v{PROMPT_VERSION[task]}.txt"
    return (HERE / "prompts" / name).read_text(encoding="utf-8")


def request_key(request: AnalysisRequest, scope: str = "") -> str:
    """Identify a result by input and versions. The provider is deliberately absent."""
    identity = [
        request.model_dump(),
        PROMPT_VERSION[request.task],
        company_profile()["version"] if request.task == "relevance" else None,
        scope,
    ]
    return sha256(
        json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def validate_result(request: AnalysisRequest, text: str) -> Result:
    model = RelevanceResult if request.task == "relevance" else DiscoverResult
    try:
        result = model.model_validate_json(text)
    except ValidationError:
        raise InvalidOutput("invalid_schema") from None
    if isinstance(result, RelevanceResult):
        known = {item.id for item in request.evidence}
        cited = set(result.evidence_ids)
        if not cited <= known or not any(item.startswith("t") for item in cited):
            raise InvalidOutput("invalid_evidence")
        if result.level in {"high", "medium"} and not any(
            item.startswith("p") for item in cited
        ):
            raise InvalidOutput("invalid_evidence")
        if any(URL.search(value) for value in [result.reason, *result.unknowns]):
            raise InvalidOutput("unexpected_link")
    return result
