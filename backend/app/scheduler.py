"""Enqueue due source checks with APScheduler."""

import logging

from apscheduler.schedulers.blocking import BlockingScheduler

from app.db import get_engine
from app.modules.jobs import enqueue_due
from app.modules.tenders import utc_now


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    scheduler = BlockingScheduler(timezone="UTC")

    def tick() -> None:
        enqueue_due(get_engine(), utc_now())

    scheduler.add_job(
        tick, "interval", seconds=30, next_run_time=utc_now(), coalesce=True
    )
    scheduler.start()


if __name__ == "__main__":
    main()
