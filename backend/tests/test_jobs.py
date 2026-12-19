from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Event
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Source, SourceSchedule, TenderCheck
from app.modules.jobs import CHECK_INTERVAL, enqueue_due, run_one
from app.modules.sources import save_source, validate_url
from app.modules.tender_types import CheckResult, TenderData
from app.modules.tenders import record_check
from tests.conftest import BACKEND

START = datetime(2026, 12, 17, tzinfo=UTC)


def add_source(engine, name, *, now=START):
    with Session(engine) as session, session.begin():
        source, _ = save_source(
            session, validate_url(f"https://{name}.example.org/"), now=now
        )
        return source.id


def test_automatic_start_imports_workbook_and_keeps_manual_sources(database):
    from app.autofetch import prepare

    manual = add_source(database, "manual")
    prepare(database)
    prepare(database)
    with Session(database) as session:
        ids = session.scalars(select(SourceSchedule.source_id)).all()
        assert len(ids) == 55
        assert manual in ids
        assert session.scalar(select(func.count()).select_from(Source)) == 55


def test_four_scheduled_checks_over_24h_with_one_failing_portal(database):
    source_ids = [add_source(database, name) for name in ["first", "second", "failure"]]

    def check(url):
        if "failure." in url:
            raise ConnectionError("Portal temporarily unavailable")
        return CheckResult(status="complete", items=[], pages=1)

    for minute in range(0, 24 * 60, 15):
        instant = START + timedelta(minutes=minute)
        enqueue_due(database, instant)
        assert enqueue_due(database, instant) == 0
        while run_one(database, check, lambda: instant):
            pass

    with Session(database) as session:
        for index, source_id in enumerate(source_ids):
            checks = session.scalars(
                select(TenderCheck)
                .where(TenderCheck.source_id == source_id)
                .order_by(TenderCheck.checked_at)
            ).all()
            assert len(checks) == 4
            assert checks[0].checked_at == START
            assert checks[1].checked_at >= START + CHECK_INTERVAL
            assert checks[2].checked_at - checks[1].checked_at == CHECK_INTERVAL
            assert checks[3].checked_at - checks[2].checked_at == CHECK_INTERVAL
            expected = "failed" if index == 2 else "complete"
            assert {check.status for check in checks} == {expected}


def test_bank_jatim_scheduled_check_uses_the_stored_public_pdf(database, monkeypatch):
    from app.models import TenderVersion
    from app.modules.tender_links import BANK_JATIM, BANK_JATIM_FILES
    from app.scraping import discovery, runner
    from app.scraping.http_types import Document

    article = BANK_JATIM + "/pengadaan-lift"
    pdf = BANK_JATIM_FILES + "lift.pdf"
    item = TenderData(
        title="Pengadaan Lift Bank Jatim",
        official_url=article,
        source_status="",
        detail_status="unavailable",
        links=[{"kind": "attachment", "title": "Pengumuman", "url": pdf}],
    )
    with Session(database) as session, session.begin():
        source, _ = save_source(session, validate_url(BANK_JATIM), now=START)
        record_check(
            session,
            source.id,
            CheckResult(status="partial", items=[item]),
            START - CHECK_INTERVAL,
        )

    def fetch(url):
        if url == pdf:
            return Document(url, b"%PDF-test", "application/pdf")
        body = (
            f'<a href="{article}">{item.title}</a>'.encode()
            if url == BANK_JATIM
            else b""
        )
        return Document(url, body, "text/html")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: fetch)
    monkeypatch.setattr(
        discovery, "_pdf_text", lambda *_: ("Uraian pengadaan lift", True)
    )
    assert run_one(database, runner.check_portal, lambda: START)
    with Session(database) as session:
        latest = session.scalar(
            select(TenderVersion.payload).order_by(TenderVersion.observed_at.desc())
        )
        assert latest["detail_status"] == "available"
        assert latest["links"][0]["text"] == "Uraian pengadaan lift"


def test_workers_do_not_overlap_and_keep_other_sources_available(client, database):
    first = add_source(database, "first")
    second = add_source(database, "second", now=START + timedelta(seconds=1))
    now = START + timedelta(seconds=2)
    running = Event()
    release = Event()

    def slow_check(url):
        assert url == "https://first.example.org/"
        running.set()
        assert release.wait(8)
        return CheckResult(status="complete", items=[])

    def other_check(url):
        assert url == "https://second.example.org/"
        return CheckResult(status="complete", items=[])

    with ThreadPoolExecutor(max_workers=1) as workers:
        work = workers.submit(run_one, database, slow_check, lambda: now)
        try:
            assert running.wait(8)
            coverage = {
                item["id"]: item["coverage"]
                for item in client.get("/api/sources").json()["items"]
            }
            assert coverage[first]["status"] == "running"
            assert coverage[second]["status"] == "queued"
            assert run_one(database, other_check, lambda: now)
            assert not run_one(database, other_check, lambda: now)
            assert enqueue_due(database, now + CHECK_INTERVAL * 2) == 1
            assert not run_one(database, other_check, lambda: now)
        finally:
            release.set()
        assert work.result(timeout=8)

    with Session(database) as session:
        assert session.scalar(select(func.count()).select_from(TenderCheck)) == 2


def test_interrupted_worker_recovers_same_job_and_coalesces_missed_intervals(database):
    source_id = add_source(database, "recover")

    def interrupted(_url):
        raise SystemExit

    with pytest.raises(SystemExit):
        run_one(database, interrupted, lambda: START)

    delayed = START + timedelta(days=2)
    with Session(database) as session:
        schedule = session.get(SourceSchedule, source_id)
        first_periodic_at = schedule.next_at
        assert schedule.due_at == schedule.started_at == START
        assert session.scalar(select(func.count()).select_from(TenderCheck)) == 0

    assert enqueue_due(database, delayed) == 0
    result = CheckResult(status="complete", items=[])
    assert run_one(database, lambda _: result, lambda: delayed)
    assert not run_one(database, lambda _: result, lambda: delayed)
    assert enqueue_due(database, delayed) == 1
    assert enqueue_due(database, delayed) == 0
    with Session(database) as session:
        schedule = session.get(SourceSchedule, source_id)
        assert schedule.due_at <= delayed < schedule.next_at
        assert schedule.next_at - schedule.due_at == CHECK_INTERVAL
        assert (schedule.due_at - first_periodic_at) % CHECK_INTERVAL == timedelta(0)
        assert schedule.started_at is None
        assert session.scalar(select(func.count()).select_from(TenderCheck)) == 1


def test_coverage_counts_real_packages_and_retains_prior_success(client, database):
    source_id = add_source(database, "coverage")
    result = CheckResult(
        status="complete",
        pages=2,
        list_url="https://coverage.example.org/list",
        items=[
            TenderData(
                title="Pengadaan contoh",
                official_url="https://coverage.example.org/detail/1",
                source_status="Diumumkan",
            )
        ],
    )
    with Session(database) as session, session.begin():
        record_check(
            session, source_id, result, START + timedelta(days=1), is_sample=True
        )

    def coverage():
        return client.get("/api/sources").json()["items"][0]["coverage"]

    assert coverage()["checked_at"] is None
    assert run_one(database, lambda _: result, lambda: START)
    assert coverage() == {
        "status": "complete",
        "checked_at": "2026-12-17T00:00:00Z",
        "last_success_at": "2026-12-17T00:00:00Z",
        "next_check_at": coverage()["next_check_at"],
        "reason": None,
        "pages": 2,
        "package_count": 1,
        "locked_count": 0,
        "list_url": "https://coverage.example.org/list",
        "resume_url": None,
    }
    next_check = datetime.fromisoformat(coverage()["next_check_at"])
    assert enqueue_due(database, next_check) == 1
    assert coverage()["status"] == "queued"
    result = CheckResult(
        status="partial",
        pages=1,
        list_url="https://coverage.example.org/list",
        resume_url="https://coverage.example.org/list?page=2",
        items=result.items * 2,
        reason="Halaman berikutnya tidak tersedia.",
    )
    assert run_one(database, lambda _: result, lambda: next_check)
    assert coverage()["status"] == "partial"
    assert coverage()["reason"] == result.reason
    assert coverage()["resume_url"] == result.resume_url
    assert coverage()["package_count"] == 1
    assert coverage()["last_success_at"] == "2026-12-17T00:00:00Z"
    assert (
        datetime.fromisoformat(coverage()["next_check_at"])
        == next_check + CHECK_INTERVAL
    )


def test_invalid_result_is_recorded_as_failure(database):
    source_id = add_source(database, "invalid")
    result = CheckResult(
        status="complete",
        items=[],
        list_url="https://invalid.example.org/list",
        reason="Invalid string\x00",
    )
    assert run_one(database, lambda _: result, lambda: START)

    with Session(database) as session:
        check = session.scalar(select(TenderCheck))
        assert check.status == "failed"
        assert check.reason == "Data hasil pemeriksaan tidak valid."
        assert session.get(SourceSchedule, source_id).due_at is None


def test_storage_failure_keeps_job_pending_without_starving_other_jobs(database):
    first = add_source(database, "first")
    second = add_source(database, "second", now=START + timedelta(seconds=1))
    now = START + timedelta(seconds=2)
    with database.begin() as connection:
        connection.execute(
            text(
                "ALTER TABLE tender_checks ADD CONSTRAINT test_storage_failure "
                f"CHECK (source_id != '{UUID(first)}'::uuid)"
            )
        )

    def check(_):
        return CheckResult(status="complete", items=[])

    with pytest.raises(IntegrityError):
        run_one(database, check, lambda: now)
    assert run_one(database, check, lambda: now)
    with Session(database) as session:
        assert session.scalar(select(TenderCheck.source_id)) == second
        assert session.get(SourceSchedule, first).due_at == START
        assert session.get(SourceSchedule, second).due_at is None

    with database.begin() as connection:
        connection.execute(
            text("ALTER TABLE tender_checks DROP CONSTRAINT test_storage_failure")
        )
    assert run_one(database, check, lambda: now)


def test_migration_backfills_existing_source_preserving_real_checks(database):
    source_id = add_source(database, "existing")
    with Session(database) as session, session.begin():
        record_check(
            session, source_id, CheckResult(status="complete", items=[]), START
        )
    config = Config(BACKEND / "alembic.ini")
    with database.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "0002")
        command.upgrade(config, "head")

    with Session(database) as session:
        assert session.get(Source, source_id) is not None
        schedule = session.get(SourceSchedule, source_id)
        assert schedule.started_at is None
        assert schedule.next_at - schedule.due_at == CHECK_INTERVAL
        assert session.scalar(select(TenderCheck.checked_at)) == START


def test_sample_only_source_is_unscheduled_until_registered(client, database):
    url = validate_url("https://example.org/list")
    with Session(database) as session, session.begin():
        source, _ = save_source(session, url, queue_check=False)
        record_check(
            session,
            source.id,
            CheckResult(status="complete", items=[]),
            START,
            is_sample=True,
        )

    [item] = client.get("/api/sources").json()["items"]
    assert item["coverage"]["status"] == "unscheduled"
    assert item["coverage"]["checked_at"] is None
    first = client.post("/api/sources", json={"url": url.original})
    assert first.status_code == 200
    assert first.json()["id"] == item["id"]
    [item] = client.get("/api/sources").json()["items"]
    assert item["coverage"]["status"] == "queued"
