"""Print queue age and stored totals as JSON, or a coverage table per source."""

import json
import sys
from datetime import datetime, timedelta

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.api.schemas import SourceList
from app.api.sources import list_sources
from app.db import get_engine
from app.models import Source, SourceSchedule, Tender, TenderCheck, TenderVersion
from app.modules.jobs import CHECK_INTERVAL
from app.modules.tenders import utc_now


def read_status(session: Session, now: datetime) -> dict:
    def count(*conditions, of=SourceSchedule) -> int:
        return session.scalar(select(func.count()).select_from(of).where(*conditions))

    oldest = session.scalar(select(func.min(SourceSchedule.due_at)))
    waiting = max(now - oldest, timedelta(0)) if oldest else timedelta(0)
    recent = session.execute(
        select(TenderCheck.status, func.count())
        .where(TenderCheck.checked_at > now - CHECK_INTERVAL)
        .where(TenderCheck.is_sample.is_(False))
        .group_by(TenderCheck.status)
    )
    return {
        "sources": count(of=Source),
        "scheduled": count(),
        "queued": count(SourceSchedule.due_at.is_not(None)),
        "running": count(SourceSchedule.started_at.is_not(None)),
        "oldest_queued_seconds": round(waiting.total_seconds()),
        "late": waiting > CHECK_INTERVAL,
        "checks_last_6h": {status: total for status, total in recent},
        "tenders": count(of=Tender),
        "tender_versions": count(of=TenderVersion),
        "database_bytes": session.scalar(
            text("SELECT pg_database_size(current_database())")
        ),
    }


def coverage_table(sources: SourceList) -> str:
    lines = [
        "| No. | Sumber | Hasil | Halaman | Paket | Terkunci | Lengkap terakhir | Keterangan |",
        "| ---: | --- | --- | ---: | ---: | ---: | --- | --- |",
    ]
    for source in sources.items:
        coverage = source.coverage
        success = coverage.last_success_at
        cells = [
            source.source_number or "",
            source.url,
            coverage.status,
            coverage.pages,
            coverage.package_count,
            coverage.locked_count,
            success.isoformat(timespec="minutes") if success else "",
            coverage.reason or "",
        ]
        lines.append(
            "| " + " | ".join(str(cell).replace("|", "%7C") for cell in cells) + " |"
        )
    return "\n".join(lines)


if __name__ == "__main__":
    if sys.argv[1:] == ["--sources"]:
        print(coverage_table(list_sources()))
    else:
        with Session(get_engine()) as session:
            print(json.dumps(read_status(session, utc_now())))
