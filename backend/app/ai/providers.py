"""Adapters that translate one neutral prompt into a provider's own format."""

import json
import os
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal, Protocol

import httpx

FailureKind = Literal["transient", "quota", "auth", "rejected"]
TIMEOUT = httpx.Timeout(60, connect=10)


class ProviderError(Exception):
    """A safe failure category. Provider messages may repeat private input."""

    def __init__(self, kind: FailureKind, *, billed: bool = False):
        super().__init__(kind)
        self.kind = kind
        # True when the provider may have produced tokens that were never reported.
        self.billed = billed


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int
    cached_tokens: int
    output_tokens: int


class Provider(Protocol):
    name: str
    model: str
    external: bool

    def complete(self, system: str, user: str, max_tokens: int) -> Completion: ...


@dataclass(frozen=True)
class Pricing:
    """USD per million tokens and the configured rupiah rate."""

    input: Decimal
    cached: Decimal
    output: Decimal
    usd_idr: Decimal

    def cost(
        self, input_tokens: int, cached_tokens: int, output_tokens: int
    ) -> Decimal:
        usd = (
            (input_tokens - cached_tokens) * self.input
            + cached_tokens * self.cached
            + output_tokens * self.output
        ) / 1_000_000
        return (usd * self.usd_idr).quantize(Decimal("0.0001"))


class SimulatedProvider:
    """A deterministic local stand-in. It neither costs money nor judges quality."""

    name = "simulation"
    model = "keyword-v1"
    external = False
    GENERIC = {"dan", "and", "pekerjaan", "pengurusan", "pemasangan", "perbaikan"} | {
        "ruang",
        "luar",
        "konstruksi",
        "cabang",
        "lahan",
    }

    def complete(self, system: str, user: str, max_tokens: int) -> Completion:
        request = json.loads(user)
        answer = {"schema_version": 1, "task": request["task"]}
        if request["task"] == "discover":
            answer |= {"kind": "none"}
        else:
            answer |= self._relevance(request["evidence"])
        return Completion(json.dumps(answer), 0, 0, 0)

    def _relevance(self, evidence: list[dict]) -> dict:
        def words(text: str) -> set[str]:
            return set(re.findall(r"[a-z]{3,}", text.lower())) - self.GENERIC

        package = [item for item in evidence if item["id"].startswith("t")]
        content = words(" ".join(item["text"] for item in package))
        matches = {
            item["id"]: sorted(content & words(item["text"]))
            for item in evidence
            if item["id"].startswith("p")
        }
        best = max(matches, key=lambda key: len(matches[key]), default=None)
        found = matches.get(best) or []
        level = "low" if not found else "medium" if len(found) == 1 else "high"
        if "konsultansi" in content:
            level = "low"
        reason = (
            f"Simulasi menemukan kata yang sama dengan layanan: {', '.join(found)}."
            if found
            else "Simulasi tidak menemukan kata yang sama dengan layanan perusahaan."
        )
        return {
            "level": level,
            "reason": reason,
            "evidence_ids": [package[0]["id"], *([best] if found else [])],
            "unknowns": [],
        }


class DeepSeekProvider:
    name = "deepseek"
    external = True

    def __init__(
        self,
        api_key: str,
        model: str = "deepseek-flash",
        base_url: str = "https://api.deepseek.com",
        transport: httpx.BaseTransport | None = None,
    ):
        self.model = model
        self._client = httpx.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=TIMEOUT,
            transport=transport,
        )

    def complete(self, system: str, user: str, max_tokens: int) -> Completion:
        try:
            response = self._client.post(
                "/chat/completions",
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "response_format": {"type": "json_object"},
                    # Thinking is on by default and would be billed as output.
                    "thinking": {"type": "disabled"},
                    "max_tokens": max_tokens,
                    "temperature": 0,
                },
            )
        except (httpx.ConnectError, httpx.ConnectTimeout):
            raise ProviderError("transient") from None
        except httpx.HTTPError:
            raise ProviderError("transient", billed=True) from None
        if response.status_code != 200:
            kind: FailureKind = {401: "auth", 403: "auth", 402: "quota"}.get(
                response.status_code,
                "transient"
                if response.status_code in {408, 429} or response.status_code >= 500
                else "rejected",
            )
            raise ProviderError(kind, billed=response.status_code == 504)
        try:
            body = response.json()
            usage = body["usage"]
            return Completion(
                # Truncated or filtered answers fail contract validation later.
                text=body["choices"][0]["message"]["content"] or "",
                input_tokens=int(usage["prompt_tokens"]),
                cached_tokens=int(usage.get("prompt_cache_hit_tokens") or 0),
                output_tokens=int(usage["completion_tokens"]),
            )
        except (ValueError, KeyError, IndexError, TypeError):
            raise ProviderError("transient", billed=True) from None


@dataclass(frozen=True)
class AISettings:
    provider: Provider | None
    pricing: Pricing | None
    budget_idr: Decimal
    problem: str | None = None
    discovery_only: bool = False


def _decimal(name: str) -> Decimal | None:
    try:
        value = Decimal(os.environ.get(name, ""))
    except InvalidOperation:
        return None
    return value if value.is_finite() and value >= 0 else None


def load_settings() -> AISettings:
    """Read provider configuration. Paid calls need a key, prices and a budget."""
    name = os.environ.get("AI_PROVIDER", "").strip().lower()
    budget = _decimal("AI_MONTHLY_BUDGET_IDR") or Decimal(0)
    if not name:
        return AISettings(None, None, budget, "disabled")
    if name == "simulation":
        return AISettings(SimulatedProvider(), None, budget)
    if name != "deepseek":
        return AISettings(None, None, budget, "unknown_provider")
    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not key:
        return AISettings(None, None, budget, "missing_key")
    prices = [
        _decimal(field)
        for field in (
            "AI_PRICE_INPUT_USD",
            "AI_PRICE_CACHED_USD",
            "AI_PRICE_OUTPUT_USD",
            "AI_USD_IDR",
        )
    ]
    if any(price is None for price in prices) or not prices[-1]:
        return AISettings(None, None, budget, "missing_price")
    if not budget:
        return AISettings(None, None, budget, "missing_budget")
    provider = DeepSeekProvider(
        key,
        os.environ.get("AI_MODEL") or "deepseek-flash",
        os.environ.get("AI_BASE_URL") or "https://api.deepseek.com",
    )
    return AISettings(
        provider,
        Pricing(*prices),
        budget,
        discovery_only=os.getenv("AI_DISCOVERY_ONLY", "").lower() == "true",
    )
