"""Consume source checks and AI analyses from the PostgreSQL queues."""

import logging
from threading import Thread
from time import sleep

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.ai.providers import AISettings, load_settings
from app.db import get_engine
from app.modules.analysis import link_tenders, run_analysis
from app.modules.jobs import run_one
from app.modules.source_rules import accept_result
from app.modules.tenders import utc_now

IDLE_SECONDS = 10
PAUSE_SECONDS = 600
logger = logging.getLogger(__name__)


def analyse(engine: Engine, settings: AISettings) -> float:
    """Work through due analyses and return how long to wait before the next pass."""
    linked = 0
    if not settings.discovery_only:
        with Session(engine) as session, session.begin():
            linked = link_tenders(session, utc_now())
    for _ in range(50):
        outcome = run_analysis(engine, settings, accept_result)
        if outcome == "paused":
            return PAUSE_SECONDS
        if outcome == "idle":
            return 0 if linked else IDLE_SECONDS
    return 0


def analyse_forever(engine: Engine, settings: AISettings) -> None:
    # A separate thread keeps a slow or unavailable provider away from source checks.
    while True:
        try:
            pause = analyse(engine, settings)
        except Exception as error:
            logger.warning("Analisis terhenti sementara: %s.", type(error).__name__)
            pause = 60
        sleep(pause)


def main() -> None:
    from app.scraping.runner import check_portal

    logging.basicConfig(level=logging.INFO)
    # Request lines name the provider address and add nothing useful here.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    engine = get_engine()
    settings = load_settings()
    if settings.provider is None:
        logger.info("Analisis AI tidak aktif: %s.", settings.problem)
    else:
        Thread(target=analyse_forever, args=(engine, settings), daemon=True).start()
    while True:
        try:
            if run_one(engine, check_portal):
                continue
        except SQLAlchemyError:
            logger.warning("Antrean pemeriksaan tidak dapat diakses.")
        sleep(3)


if __name__ == "__main__":
    main()
