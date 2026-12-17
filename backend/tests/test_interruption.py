"""U-18: a worker process that dies while saving must leave nothing half written."""

import os
import signal
import subprocess
import sys
from datetime import timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    SourceSchedule,
    Tender,
    TenderCheck,
    TenderObservation,
    TenderVersion,
)
from app.modules.jobs import enqueue_due, run_one
from app.modules.tender_types import CheckResult, TenderData
from tests.conftest import BACKEND
from tests.test_jobs import START, add_source

# Runs in its own process and stops with every row flushed but not committed, or
# right after the commit, depending on the first argument.
WORKER = """
import os, sys, time
from datetime import datetime
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from app.models import TenderCheck
from app.modules.jobs import run_one
from tests.test_interruption import found

moment, schema, now = sys.argv[1:]
engine = create_engine(
    os.environ["TEST_DATABASE_URL"],
    connect_args={"options": f"-csearch_path={schema}"},
)
saving = False

@event.listens_for(Session, "after_flush")
def flushed(session, context):
    global saving
    saving = saving or any(isinstance(row, TenderCheck) for row in session.new)

@event.listens_for(Session, moment)
def stop(session):
    if saving and not session.in_nested_transaction():
        print("saving", flush=True)
        time.sleep(60)

run_one(engine, lambda url: found(2), lambda: datetime.fromisoformat(now))
"""


def found(day: int) -> CheckResult:
    return CheckResult(
        status="complete",
        pages=1,
        items=[
            TenderData(
                title=f"Papan nama {number}",
                source_status="Pendaftaran",
                code=f"K-{number}",
                official_url=f"https://portal.example.org/{number}",
                hps=1_000_000 * day,
            )
            for number in range(20)
        ],
    )


def totals(engine) -> list[int]:
    with Session(engine) as session:
        return [
            session.scalar(select(func.count()).select_from(model))
            for model in (Tender, TenderVersion, TenderObservation, TenderCheck)
        ]


@pytest.mark.parametrize(
    ("moment", "after_kill"),
    [("before_commit", [20, 20, 20, 1]), ("after_commit", [20, 40, 40, 2])],
)
def test_killed_worker_resumes_without_partial_or_repeated_data(
    database, moment, after_kill
):
    source_id = add_source(database, "portal")
    assert run_one(database, lambda url: found(1), lambda: START)
    assert totals(database) == [20, 20, 20, 1]
    later = START + timedelta(hours=7)
    assert enqueue_due(database, later) == 1

    with database.connect() as connection:
        schema = connection.scalar(select(func.current_schema()))
    worker = subprocess.Popen(
        [sys.executable, "-c", WORKER, moment, schema, later.isoformat()],
        cwd=BACKEND,
        env=os.environ | {"PYTHONPATH": str(BACKEND)},
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert worker.stdout.readline() == "saving\n"
    finally:
        worker.send_signal(signal.SIGKILL)
        worker.wait()
        worker.stdout.close()

    assert totals(database) == after_kill
    recovered = later + timedelta(minutes=1)
    # PostgreSQL frees the dead process's lock as soon as it notices the closed socket.
    while run_one(database, lambda url: found(2), lambda: recovered):
        pass
    assert totals(database) == [20, 40, 40, 2]
    with Session(database) as session:
        schedule = session.get(SourceSchedule, source_id)
        assert (schedule.due_at, schedule.started_at) == (None, None)
