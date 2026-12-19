import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import Connection, Engine, func, select
from sqlalchemy.exc import DataError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import Source, SourceSchedule
from app.modules.portal_access import open_access
from app.modules.source_rules import load_rules, settle_rules
from app.modules.tender_links import BANK_JATIM
from app.modules.tender_types import CheckResult
from app.modules.tenders import record_check, stored_bank_pdfs, stored_details, utc_now

CHECK_INTERVAL = timedelta(hours=6)
logger = logging.getLogger(__name__)


def enqueue_due(engine: Engine, now: datetime) -> int:
    with Session(engine) as session, session.begin():
        due = session.scalars(
            select(SourceSchedule)
            .where(SourceSchedule.next_at <= now, SourceSchedule.due_at.is_(None))
            .with_for_update(skip_locked=True)
        ).all()
        for schedule in due:
            # Coalesce downtime into one job and keep the source's recurring cadence.
            intervals = (now - schedule.next_at) // CHECK_INTERVAL
            schedule.due_at = schedule.next_at + intervals * CHECK_INTERVAL
            schedule.next_at = schedule.due_at + CHECK_INTERVAL
        return len(due)


def run_one(
    engine: Engine,
    check_portal: Callable[..., CheckResult],
    clock: Callable[[], datetime] = utc_now,
) -> bool:
    with engine.connect() as connection:
        with connection.begin():
            candidates = connection.scalars(
                select(SourceSchedule.source_id)
                .where(SourceSchedule.due_at <= clock())
                .order_by(
                    SourceSchedule.started_at.asc().nulls_first(),
                    SourceSchedule.due_at,
                    SourceSchedule.source_id,
                )
            ).all()

        for source_id in candidates:
            if _run_source(connection, source_id, check_portal, clock):
                return True
    return False


def _run_source(
    connection: Connection,
    source_id: str,
    check_portal: Callable[..., CheckResult],
    clock: Callable[[], datetime],
) -> bool:
    lock_key = int.from_bytes(UUID(source_id).bytes[:8], signed=True)
    try:
        with connection.begin():
            locked = connection.scalar(select(func.pg_try_advisory_lock(lock_key)))
    except BaseException:
        # Closing the physical connection also releases a lock granted before a disconnect.
        connection.invalidate()
        raise
    if not locked:
        return False

    try:
        # Keep the connection-level source lock while the network check runs outside a transaction.
        with Session(connection) as session, session.begin():
            schedule = session.get(SourceSchedule, source_id)
            started_at = clock()
            if (
                schedule is None
                or schedule.due_at is None
                or schedule.due_at > started_at
            ):
                return False
            source = session.get(Source, source_id)
            url = source.url
            rules = load_rules(session, source_id)
            known = stored_details(session, source_id, started_at)
            bank_pdfs = (
                stored_bank_pdfs(session, source_id) if url == BANK_JATIM else {}
            )
            schedule.started_at = started_at

        try:
            options = {}
            if access := open_access(connection.engine, source_id, clock):
                options["access"] = access
                # A vendor session may open details that were locked before.
                known = {
                    link: status
                    for link, status in known.items()
                    if status != "access_required"
                }
            if rules:
                options["rules"] = rules
            if known:
                options["known"] = known
            if bank_pdfs and "access" not in options:
                options["bank_pdfs"] = bank_pdfs
            result = check_portal(url, **options)
        except Exception:
            logger.warning("Pemeriksaan sumber %s gagal.", source_id)
            result = CheckResult(
                status="failed", items=[], reason="Pemeriksaan portal gagal dijalankan."
            )

        with Session(connection) as session, session.begin():
            schedule = session.get(SourceSchedule, source_id)
            if schedule is not None:
                checked_at = clock()
                try:
                    with session.begin_nested():
                        check = record_check(session, source_id, result, checked_at)
                        check.pages = result.pages
                        check.list_url = result.list_url
                        check.resume_url = result.resume_url
                        settle_rules(session, source_id, result, checked_at)
                except (DataError, ValueError):
                    logger.warning(
                        "Hasil pemeriksaan sumber %s tidak valid.", source_id
                    )
                    record_check(
                        session,
                        source_id,
                        CheckResult(
                            status="failed",
                            items=[],
                            reason="Data hasil pemeriksaan tidak valid.",
                        ),
                        checked_at,
                    )
                schedule.due_at = None
                schedule.started_at = None
        return True
    finally:
        # A session-level lock must be released before returning the connection to the pool.
        if not connection.invalidated:
            try:
                with connection.begin():
                    connection.execute(select(func.pg_advisory_unlock(lock_key)))
            except SQLAlchemyError:
                connection.invalidate()
                raise
