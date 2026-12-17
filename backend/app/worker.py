"""Consume source checks from the PostgreSQL queue."""

import logging
from time import sleep

from sqlalchemy.exc import SQLAlchemyError

from app.db import get_engine
from app.modules.jobs import run_one


def main() -> None:
    from app.scraping.runner import check_portal

    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    engine = get_engine()
    while True:
        try:
            if run_one(engine, check_portal):
                continue
        except SQLAlchemyError:
            logger.warning("Antrean pemeriksaan tidak dapat diakses.")
        sleep(3)


if __name__ == "__main__":
    main()
