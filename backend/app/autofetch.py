"""Start the local portal monitor with the workbook and any manual sources."""

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app import worker
from app.db import get_engine
from app.modules.jobs import enqueue_due
from app.modules.sources import WorkbookReadError, read_workbook, save_source
from app.modules.tenders import utc_now

logger = logging.getLogger(__name__)


def prepare(engine: Engine) -> None:
    try:
        rows, errors = read_workbook()
    except WorkbookReadError:
        logger.warning("Excel tidak terbaca. Memakai sumber yang sudah tersimpan.")
    else:
        with Session(engine) as session, session.begin():
            for number, url in rows:
                save_source(session, url, number)
        logger.info("%d URL valid, %d sel dilewati.", len(rows), len(errors))
    enqueue_due(engine, utc_now())


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    engine = get_engine()
    prepare(engine)
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(lambda: enqueue_due(engine, utc_now()), "interval", seconds=30)
    scheduler.start()
    try:
        worker.main()
    finally:
        scheduler.shutdown()


if __name__ == "__main__":
    main()
