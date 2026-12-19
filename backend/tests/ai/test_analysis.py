"""U-14: limits, outages, recovery and reuse of valid results."""

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.providers import (
    AISettings,
    Completion,
    Pricing,
    ProviderError,
    SimulatedProvider,
)
from app.api import ai as routes
from app.models import AIUsage, Analysis, TenderVersion
from app.modules import tenders
from app.modules.analysis import link_tenders, run_analysis
from app.modules.sources import save_source, validate_url
from app.modules.tender_types import CheckResult, TenderData
from app.modules.tenders import record_check

START = datetime(2026, 12, 17, 3, tzinfo=UTC)
PRICE = Pricing(Decimal("0.3"), Decimal("0.006"), Decimal("1.2"), Decimal(18000))


class FakeProvider:
    name = "deepseek"
    model = "uji"
    external = True

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.requests = []

    def complete(self, system, user, max_tokens):
        self.requests.append(user)
        outcome = self.outcomes.pop(0) if self.outcomes else None
        if isinstance(outcome, Exception):
            raise outcome
        text = outcome or json.dumps(
            {
                "schema_version": 1,
                "task": "relevance",
                "level": "high",
                "reason": "Sesuai layanan papan nama.",
                "evidence_ids": ["t1", "p2"],
                "unknowns": [],
            }
        )
        return Completion(text, 900, 0, 100)


def settings(provider, budget=50_000):
    return AISettings(provider, PRICE, Decimal(budget))


def save(engine, at=START, **values):
    item = {
        "code": "A-1",
        "title": "Papan nama cabang",
        "source_status": "Pengumuman",
        "official_url": "https://papan.example.org/a",
    } | values
    with Session(engine) as session, session.begin():
        source, _ = save_source(session, validate_url("https://papan.example.org/"))
        record_check(
            session,
            source.id,
            CheckResult(status="complete", items=[TenderData(**item)]),
            at,
        )
        link_tenders(session, at)


def count(engine, model):
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(model))


def first(client):
    return client.get("/api/tenders").json()["items"][0]


def test_discovery_only_never_sends_tender_relevance(database):
    provider = FakeProvider()
    save(database)
    config = AISettings(provider, PRICE, Decimal(500), discovery_only=True)
    assert run_analysis(database, config, clock=lambda: START) == "idle"
    assert not provider.requests
    assert count(database, AIUsage) == 0


def test_result_is_reused_until_relevant_text_changes(client, database):
    provider = FakeProvider()
    save(database, hps=1000)
    assert first(client)["analysis"]["status"] == "pending"
    assert run_analysis(database, settings(provider), clock=lambda: START) == "done"
    assert run_analysis(database, settings(provider), clock=lambda: START) == "idle"
    analysis = first(client)["analysis"]
    assert analysis["level"] == "high"
    assert analysis["evidence"][0] == "Papan nama cabang"
    assert analysis["evidence"][1].startswith("Identitas visual")
    assert analysis["simulated"] is False

    later = START + timedelta(hours=6)
    save(database, later, hps=2000)
    assert count(database, TenderVersion) == 2
    assert count(database, Analysis) == 1
    assert first(client)["analysis"] == analysis
    assert run_analysis(database, settings(provider), clock=lambda: later) == "idle"

    save(database, later + timedelta(hours=6), title="Papan nama kantor pusat")
    later += timedelta(hours=6)
    assert run_analysis(database, settings(provider), clock=lambda: later) == "done"
    assert len(provider.requests) == 2


def test_budget_pauses_before_the_call_and_resumes_next_month(
    client, database, monkeypatch
):
    provider = FakeProvider()
    save(database)
    limited = settings(provider, budget=1)
    assert run_analysis(database, limited, clock=lambda: START) == "paused"
    assert provider.requests == []
    assert count(database, AIUsage) == 0
    monkeypatch.setattr(routes, "load_settings", lambda: limited)
    status = client.get("/api/ai").json()
    assert status["problem"] == "budget"
    assert status["pending"] == 1
    # Tenders and search are still available.
    assert first(client)["title"] == "Papan nama cabang"

    with Session(database) as session, session.begin():
        session.add(
            AIUsage(
                analysis_key="lama",
                started_at=START,
                provider="deepseek",
                model="uji",
                outcome="ok",
                cost_idr=49_999,
                estimated=False,
            )
        )
    normal = settings(provider)
    assert run_analysis(database, normal, clock=lambda: START) == "paused"
    january = datetime(2027, 1, 1, 0, 30, tzinfo=tenders.JAKARTA)
    assert run_analysis(database, normal, clock=lambda: january) == "done"


def test_outage_quota_and_recovery(client, database, monkeypatch):
    provider = FakeProvider(
        ProviderError("quota"),
        ProviderError("transient", billed=True),
        ProviderError("transient"),
    )
    save(database)
    config = settings(provider)
    assert run_analysis(database, config, clock=lambda: START) == "paused"
    assert run_analysis(database, config, clock=lambda: START) == "retry"
    assert run_analysis(database, config, clock=lambda: START) == "idle"
    minute = START + timedelta(minutes=1)
    assert run_analysis(database, config, clock=lambda: minute) == "retry"
    assert run_analysis(database, config, clock=lambda: minute) == "idle"
    recovered = minute + timedelta(minutes=5)
    assert run_analysis(database, config, clock=lambda: recovered) == "done"
    assert first(client)["analysis"]["level"] == "high"

    with Session(database) as session:
        usage = session.scalars(select(AIUsage).order_by(AIUsage.started_at)).all()
        outcomes = {(row.outcome, row.estimated, row.cost_idr > 0) for row in usage}
    # An unreported timeout keeps its estimate instead of counting as free.
    assert outcomes == {
        ("quota", False, False),
        ("transient", True, True),
        ("transient", False, False),
        ("ok", False, True),
    }
    monkeypatch.setattr(routes, "load_settings", lambda: config)
    app_status = client.get("/api/ai").json()
    assert app_status["calls"] == 4
    assert app_status["problem"] is None
    assert 0 < app_status["estimated_idr"] < app_status["spent_idr"]


def test_invalid_output_fails_without_changing_official_data(client, database):
    false_reference = json.dumps(
        {
            "schema_version": 1,
            "task": "relevance",
            "level": "high",
            "reason": "Palsu",
            "evidence_ids": ["t9"],
            "unknowns": [],
        }
    )
    provider = FakeProvider("rusak", false_reference)
    save(database)
    before = first(client) | {"analysis": None}
    run_analysis(database, settings(provider), clock=lambda: START)
    later = START + timedelta(hours=1)
    run_analysis(database, settings(provider), clock=lambda: later)
    after = first(client)
    assert after["analysis"]["status"] == "failed"
    assert after["analysis"]["level"] is None
    assert after | {"analysis": None} == before

    assert client.post(f"/api/tenders/{after['id']}/analysis").status_code == 202
    assert first(client)["analysis"]["status"] == "pending"
    assert run_analysis(database, settings(provider)) == "done"
    missing = "/api/tenders/7b5da3b3-b236-4310-976a-b385dd590ebf/analysis"
    assert client.post(missing).status_code == 404


def test_interrupted_call_keeps_its_reservation_and_is_retried(database):
    class Stopped(BaseException):
        pass

    class Interrupted(FakeProvider):
        def complete(self, *args):
            raise Stopped

    save(database)
    with pytest.raises(Stopped):
        run_analysis(database, settings(Interrupted()), clock=lambda: START)
    with Session(database) as session:
        assert session.scalar(select(AIUsage)).cost_idr > 0
    soon = START + timedelta(minutes=1)
    later = START + timedelta(minutes=6)
    provider = FakeProvider()
    assert run_analysis(database, settings(provider), clock=lambda: soon) == "idle"
    assert run_analysis(database, settings(provider), clock=lambda: later) == "done"


def test_restricted_tender_is_only_assessed_locally(client, database, monkeypatch):
    save(database, restricted=True, description="Detail dari akun vendor")
    provider = FakeProvider()
    assert run_analysis(database, settings(provider), clock=lambda: START) == "idle"
    assert provider.requests == []
    assert first(client)["analysis"]["local_only"] is True
    local = AISettings(SimulatedProvider(), None, Decimal(0))
    assert run_analysis(database, local, clock=lambda: START) == "done"
    assert first(client)["analysis"]["simulated"] is True


def test_request_excludes_secrets_and_sorts_by_relevance(client, database):
    save(database, description="Kirim ke admin@example.org, token=abc123rahasia")
    save(
        database,
        START + timedelta(seconds=1),
        code="B-1",
        title="Reagen",
        official_url="https://papan.example.org/b",
    )
    local = AISettings(SimulatedProvider(), None, Decimal(0))
    provider = FakeProvider()
    soon = START + timedelta(minutes=1)
    run_analysis(database, settings(provider), clock=lambda: soon)
    run_analysis(database, settings(provider), clock=lambda: soon)
    assert len(provider.requests) == 2
    assert not any("admin@" in text or "abc123" in text for text in provider.requests)
    with Session(database) as session, session.begin():
        session.execute(
            Analysis.__table__.update().values(status="pending", result=None)
        )
    while (
        run_analysis(database, local, clock=lambda: START + timedelta(hours=1))
        == "done"
    ):
        pass
    items = client.get("/api/tenders", params={"sort": "relevance"}).json()["items"]
    assert [item["analysis"]["level"] for item in items] == ["high", "low"]


def test_status_never_contains_the_key(client, database, monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "deepseek")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "kunci-sangat-rahasia")
    monkeypatch.delenv("AI_PRICE_INPUT_USD", raising=False)
    response = client.get("/api/ai")
    assert response.json()["problem"] == "missing_price"
    assert "kunci-sangat-rahasia" not in response.text
