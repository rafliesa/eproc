"""U-13: two provider formats produce the same validated internal result."""

import json
from decimal import Decimal

import httpx
import pytest

from app.ai.contract import (
    AnalysisRequest,
    Evidence,
    InvalidOutput,
    instructions,
    request_key,
    validate_result,
)
from app.ai.providers import (
    DeepSeekProvider,
    Pricing,
    ProviderError,
    SimulatedProvider,
    load_settings,
)
from app.ai.redact import redact

REQUEST = AnalysisRequest(
    task="relevance",
    evidence=[
        Evidence(id="t1", text="Pembuatan dan pemasangan papan nama cabang"),
        Evidence(id="p1", text="Perusahaan menyediakan papan nama dan signage"),
    ],
)
VALID = {
    "schema_version": 1,
    "task": "relevance",
    "level": "high",
    "reason": "Pekerjaan mencakup pembuatan papan nama sesuai layanan perusahaan.",
    "evidence_ids": ["t1", "p1"],
    "unknowns": ["Spesifikasi bahan belum tersedia"],
}


def reply(content, status=200, usage=True):
    body = {
        "choices": [{"finish_reason": "stop", "message": {"content": content}}],
        "usage": {
            "prompt_tokens": 1000,
            "prompt_cache_hit_tokens": 400,
            "prompt_cache_miss_tokens": 600,
            "completion_tokens": 100,
        },
    }
    if not usage:
        del body["usage"]
    return httpx.Response(status, json=body)


def deepseek(handler):
    return DeepSeekProvider("kunci-uji", transport=httpx.MockTransport(handler))


def ask(provider):
    return provider.complete(instructions(REQUEST.task), REQUEST.model_dump_json(), 600)


def test_two_formats_share_one_result_shape():
    seen = []

    def handler(request):
        seen.append(request)
        return reply(json.dumps(VALID))

    results = []
    for provider in (SimulatedProvider(), deepseek(handler)):
        results.append(validate_result(REQUEST, ask(provider).text))
    assert {type(result) for result in results} == {type(results[0])}
    assert [result.level for result in results] == ["high", "high"]
    assert [set(result.evidence_ids) for result in results] == [{"t1", "p1"}] * 2

    [request] = seen
    assert str(request.url) == "https://api.deepseek.com/chat/completions"
    assert request.headers["authorization"] == "Bearer kunci-uji"
    body = json.loads(request.content)
    assert body["thinking"] == {"type": "disabled"}
    assert body["response_format"] == {"type": "json_object"}
    assert json.loads(body["messages"][1]["content"]) == REQUEST.model_dump()


@pytest.mark.parametrize(
    "change",
    [
        {"evidence_ids": ["t1", "p9"]},
        {"evidence_ids": ["p1"]},
        {"evidence_ids": ["t1"]},
        {"evidence_ids": []},
        {"level": "sangat tinggi"},
        {"schema_version": 2},
        {"task": "discover"},
        {"reason": ""},
        {"reason": "Daftar di https://palsu.example.org sekarang."},
        {"registration_end": "2027-01-01"},
    ],
)
def test_rejects_false_references_foreign_versions_and_extra_fields(change):
    with pytest.raises(InvalidOutput):
        validate_result(REQUEST, json.dumps(VALID | change))


@pytest.mark.parametrize("text", ["", "   ", "Tentu, ini hasilnya", '{"level": "hi'])
def test_rejects_broken_output(text):
    with pytest.raises(InvalidOutput):
        validate_result(REQUEST, text)


@pytest.mark.parametrize(
    ("status", "kind"),
    [
        (401, "auth"),
        (402, "quota"),
        (429, "transient"),
        (500, "transient"),
        (503, "transient"),
        (400, "rejected"),
        (422, "rejected"),
    ],
)
def test_error_categories_never_expose_provider_text(status, kind):
    provider = deepseek(lambda _: httpx.Response(status, text="isi privat"))
    with pytest.raises(ProviderError) as failure:
        ask(provider)
    assert failure.value.kind == kind
    assert str(failure.value) == kind
    assert failure.value.billed is False


def test_timeout_and_missing_usage_may_have_been_billed():
    def slow(request):
        raise httpx.ReadTimeout("terlambat", request=request)

    for handler in (slow, lambda _: reply("{}", usage=False)):
        with pytest.raises(ProviderError) as failure:
            ask(deepseek(handler))
        assert failure.value.kind == "transient"
        assert failure.value.billed is True


def test_cost_uses_cached_price():
    price = Pricing(Decimal("0.3"), Decimal("0.006"), Decimal("1.2"), Decimal(18000))
    assert price.cost(1_000_000, 0, 0) == 5400
    assert price.cost(1_000_000, 1_000_000, 0) == 108
    assert price.cost(0, 0, 1_000_000) == 21600


def test_key_depends_on_input_and_scope_only():
    assert request_key(REQUEST) == request_key(REQUEST.model_copy())
    assert request_key(REQUEST) != request_key(REQUEST, "lokal")


def test_paid_provider_needs_key_prices_and_budget(monkeypatch):
    names = {
        "AI_PROVIDER": "deepseek",
        "DEEPSEEK_API_KEY": "kunci-uji",
        "AI_PRICE_INPUT_USD": "0.3",
        "AI_PRICE_CACHED_USD": "0.006",
        "AI_PRICE_OUTPUT_USD": "1.2",
        "AI_USD_IDR": "18000",
        "AI_MONTHLY_BUDGET_IDR": "50000",
    }
    for name in [*names, "AI_MODEL", "AI_BASE_URL"]:
        monkeypatch.delenv(name, raising=False)
    assert load_settings().problem == "disabled"
    expected = ["missing_key", "missing_price", "missing_price", "missing_price"]
    expected += ["missing_price", "missing_budget", None]
    for (name, value), problem in zip(names.items(), expected, strict=True):
        monkeypatch.setenv(name, value)
        settings = load_settings()
        assert settings.problem == problem
        assert (settings.provider is None) == (problem is not None)
    assert settings.provider.model == "deepseek-flash"
    monkeypatch.setenv("AI_PRICE_INPUT_USD", "NaN")
    assert load_settings().problem == "missing_price"


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("Hubungi budi@example.org", "budi"),
        ("WA 0812-3456-7890 segera", "3456"),
        ("Telp +62 812 3456 7890", "3456"),
        ("NIK 3173012345678901", "3173012345678901"),
        ("NPWP 01.234.567.8-901.000", "234.567"),
        ("password: rahasia123", "rahasia123"),
        ('"api_key" = "abc"; api_key="abcd efgh"', "efgh"),
        ("Authorization: Bearer abcdefghijkl", "abcdefghijkl"),
        ("sk-abcdef1234567890", "abcdef"),
        ("eyJhbGciOi.eyJzdWIiOi.c2lnbmF0", "eyJ"),
        ("https://example.org/a?sid=xyz", "xyz"),
        ("a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6", "a1b2"),
    ],
)
def test_redaction(text, secret):
    assert secret not in redact(text)


def test_redaction_keeps_tender_facts():
    text = (
        "Papan nama 3 x 2 meter, HPS Rp 285.000.000, kode 2026/PL/001, 18 Desember 2026"
    )
    assert redact(text) == text
