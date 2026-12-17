from datetime import timedelta

from sqlalchemy.orm import Session

from app.modules.jobs import run_one
from app.modules.tender_types import CheckResult
from app.status import read_status
from tests.test_jobs import START, add_source


def test_status_reports_oldest_waiting_source_and_recent_results(database):
    add_source(database, "satu")
    add_source(database, "dua")
    run_one(
        database, lambda url: CheckResult(status="complete", items=[]), lambda: START
    )

    with Session(database) as session:
        status = read_status(session, START + timedelta(hours=1))
        assert (status["sources"], status["queued"], status["running"]) == (2, 1, 0)
        assert status["oldest_queued_seconds"] == 3600
        assert status["checks_last_6h"] == {"complete": 1}
        assert not status["late"]
        assert read_status(session, START + timedelta(hours=7))["late"]
