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
from app.modules.tender_types import CheckResult
from app.modules.tenders import record_check
from tests.conftest import BACKEND

START = datetime(2026, 12, 17, tzinfo=UTC)


def add_source(engine, name, *, now=START):
    with Session(engine) as session, session.begin():
        source, _ = save_source(
            session, validate_url(f"https://{name}.example.org/"), now=now
        )
        return source.id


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


def test_workers_do_not_overlap_and_keep_other_sources_available(database):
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
            with Session(database) as session:
                assert session.get(SourceSchedule, first).started_at == now
                assert session.get(SourceSchedule, second).started_at is None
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
