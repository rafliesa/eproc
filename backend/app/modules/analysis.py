"""Analysis queue with reusable results and a monthly spending limit."""

import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal

from sqlalchemy import Engine, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.ai.contract import (
    MAX_OUTPUT,
    AnalysisRequest,
    Evidence,
    InvalidOutput,
    Result,
    company_profile,
    instructions,
    request_key,
    validate_result,
)
from app.ai.providers import AISettings, Completion, ProviderError
from app.ai.redact import redact
from app.models import (
    AIUsage,
    Analysis,
    Tender,
    TenderAnalysis,
    TenderCheck,
    TenderVersion,
)
from app.modules.tender_types import TenderData
from app.modules.tenders import JAKARTA, utc_now

LEASE = timedelta(minutes=5)
BACKOFF = [timedelta(minutes=minutes) for minutes in (1, 5, 30, 120, 360)]
MAX_REJECTIONS = 2
MAX_DESCRIPTION = 3000
BUDGET_LOCK = 0x6570726F63
logger = logging.getLogger(__name__)
Outcome = Literal["idle", "done", "retry", "paused"]


def relevance_request(data: TenderData) -> AnalysisRequest:
    package = {
        "t1": data.title,
        "t2": data.category,
        "t3": (data.description or "")[:MAX_DESCRIPTION],
    }
    evidence = [
        Evidence(id=key, text=" ".join(redact(value).split()))
        for key, value in package.items()
        if value and value.strip()
    ]
    evidence += [
        Evidence(id=service["id"], text=f"{service['name']}: {service['text']}")
        for service in company_profile()["services"]
    ]
    return AnalysisRequest(task="relevance", evidence=evidence)


def enqueue(
    session: Session,
    request: AnalysisRequest,
    now: datetime,
    *,
    local_only: bool = False,
    source_id: str | None = None,
    context: dict | None = None,
) -> str:
    key = request_key(request, f"{source_id or ''}:{local_only}")
    session.execute(
        insert(Analysis)
        .values(
            key=key,
            task=request.task,
            source_id=source_id,
            input=request.model_dump(),
            context=context,
            local_only=local_only,
            status="pending",
            created_at=now,
            next_at=now,
        )
        .on_conflict_do_nothing(index_elements=[Analysis.key])
    )
    return key


def link_tenders(
    session: Session, now: datetime, *, samples: bool = False, limit: int = 200
) -> int:
    """Attach an analysis to each tender whose current version has none.

    Reading stored versions also recovers tenders saved while AI was unavailable.
    """
    latest = (
        select(TenderVersion.id)
        .where(TenderVersion.tender_id == Tender.id)
        .order_by(TenderVersion.observed_at.desc())
        .limit(1)
        .correlate(Tender)
        .scalar_subquery()
    )
    rows = session.execute(
        select(Tender.id, TenderVersion.id, TenderVersion.payload)
        .join(TenderVersion, TenderVersion.id == latest)
        .outerjoin(TenderAnalysis, TenderAnalysis.tender_id == Tender.id)
        .where(
            Tender.is_sample == samples,
            TenderAnalysis.version_id.is_distinct_from(TenderVersion.id),
        )
        .limit(limit)
    ).all()
    for tender_id, version_id, payload in rows:
        data = TenderData.model_validate(payload)
        key = enqueue(session, relevance_request(data), now, local_only=data.restricted)
        values = {"version_id": version_id, "key": key}
        session.execute(
            insert(TenderAnalysis)
            .values(tender_id=tender_id, **values)
            .on_conflict_do_update(
                index_elements=[TenderAnalysis.tender_id], set_=values
            )
        )
    return len(rows)


def month_start(now: datetime) -> datetime:
    return now.astimezone(JAKARTA).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )


def spent_this_month(session: Session, now: datetime) -> Decimal:
    return session.scalar(
        select(func.coalesce(func.sum(AIUsage.cost_idr), 0)).where(
            AIUsage.started_at >= month_start(now)
        )
    )


def _claim(
    session: Session, settings: AISettings, now: datetime
) -> tuple[str, str, AnalysisRequest] | None | Literal["budget"]:
    provider = settings.provider
    # Reserve under one lock so parallel workers cannot exceed the limit together.
    session.execute(select(func.pg_advisory_xact_lock(BUDGET_LOCK)))
    statement = (
        select(Analysis)
        .where(Analysis.status == "pending", Analysis.next_at <= now)
        .order_by((Analysis.task == "discover").desc(), Analysis.next_at, Analysis.key)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if provider.external:
        statement = statement.where(Analysis.local_only.is_(False))
    if settings.discovery_only:
        # Don't pay for obsolete samples when a new parser already recovered the list.
        latest = (
            select(TenderCheck.status)
            .where(
                TenderCheck.source_id == Analysis.source_id,
                TenderCheck.is_sample.is_(False),
            )
            .order_by(TenderCheck.checked_at.desc())
            .limit(1)
            .scalar_subquery()
        )
        statement = statement.where(Analysis.task == "discover", latest == "failed")
    analysis = session.scalar(statement)
    if analysis is None:
        return None
    request = AnalysisRequest.model_validate(analysis.input)
    estimate = Decimal(0)
    if provider.external:
        # One token is at least one byte, so the byte count is a safe upper bound.
        size = len(instructions(request.task).encode()) + len(
            request.model_dump_json().encode()
        )
        estimate = settings.pricing.cost(size + 64, 0, MAX_OUTPUT)
        if spent_this_month(session, now) + estimate > settings.budget_idr:
            analysis.reason = "budget"
            return "budget"
    usage = AIUsage(
        analysis_key=analysis.key,
        started_at=now,
        provider=provider.name,
        model=provider.model,
        outcome="reserved",
        cost_idr=estimate,
        estimated=provider.external,
    )
    session.add(usage)
    session.flush()
    analysis.attempts += 1
    analysis.next_at = now + LEASE
    return analysis.key, usage.id, request


def run_analysis(
    engine: Engine,
    settings: AISettings,
    on_result: Callable[[Session, Analysis, Result, datetime], None] | None = None,
    clock: Callable[[], datetime] = utc_now,
) -> Outcome:
    """Process one queued analysis without holding a transaction during the call."""
    provider = settings.provider
    if provider is None:
        return "paused"
    with Session(engine) as session, session.begin():
        claim = _claim(session, settings, clock())
    if claim is None:
        return "idle"
    if claim == "budget":
        return "paused"
    key, usage_id, request = claim

    completion: Completion | None = None
    result: Result | None = None
    failure = None
    billed = False
    try:
        completion = provider.complete(
            instructions(request.task), request.model_dump_json(), MAX_OUTPUT
        )
        result = validate_result(request, completion.text)
    except ProviderError as error:
        failure, billed = error.kind, error.billed
    except InvalidOutput:
        failure = "invalid_output"

    now = clock()
    with Session(engine) as session, session.begin():
        usage = session.get(AIUsage, usage_id)
        usage.outcome = failure or "ok"
        if completion is not None:
            tokens = (
                completion.input_tokens,
                completion.cached_tokens,
                completion.output_tokens,
            )
            usage.input_tokens, usage.cached_tokens, usage.output_tokens = tokens
            if settings.pricing:
                usage.cost_idr = settings.pricing.cost(*tokens)
            usage.estimated = False
        elif not billed:
            usage.cost_idr = Decimal(0)
            usage.estimated = False

        analysis = session.get(Analysis, key, with_for_update=True)
        if analysis is None or analysis.status != "pending":
            return "done"
        if result is not None and on_result is not None:
            try:
                with session.begin_nested():
                    on_result(session, analysis, result, now)
            except InvalidOutput:
                result, failure = None, "invalid_output"
                usage.outcome = failure
        analysis.reason = failure
        if result is not None:
            analysis.status = "done"
            analysis.result = result.model_dump()
            analysis.provider = provider.name
            analysis.model = provider.model
            analysis.completed_at = now
            return "done"
        logger.warning("Analisis %s belum berhasil: %s.", key[:12], failure)
        if failure == "invalid_output":
            analysis.rejections += 1
            analysis.next_at = now + BACKOFF[0]
            if analysis.rejections >= MAX_REJECTIONS:
                analysis.status = "failed"
            return "retry"
        if failure == "rejected":
            analysis.status = "failed"
            return "retry"
        if failure in {"quota", "auth"}:
            analysis.attempts -= 1
            analysis.next_at = now
            return "paused"
        analysis.next_at = now + BACKOFF[min(analysis.attempts, len(BACKOFF)) - 1]
        return "retry"


def retry_analysis(session: Session, tender_id: str, now: datetime) -> bool:
    """Queue the current input again after an explicit request from the user."""
    key = session.scalar(
        select(TenderAnalysis.key).where(TenderAnalysis.tender_id == tender_id)
    )
    if key is None:
        return False
    session.execute(
        update(Analysis)
        .where(Analysis.key == key, Analysis.status != "pending")
        .values(
            status="pending",
            result=None,
            reason=None,
            attempts=0,
            rejections=0,
            next_at=now,
            completed_at=None,
        )
    )
    return True


def analysis_counts(session: Session) -> dict[str, int]:
    counts = session.execute(
        select(
            func.count().filter(
                Analysis.status == "pending", Analysis.local_only.is_(False)
            ),
            func.count().filter(
                Analysis.status == "pending", Analysis.local_only.is_(True)
            ),
            func.count().filter(Analysis.status == "failed"),
            func.count().filter(Analysis.status == "done"),
        )
    ).one()
    return dict(zip(("pending", "private", "failed", "done"), counts, strict=True))
