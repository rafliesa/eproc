"""Store versioned source rules and replace one only after a successful check."""

from datetime import datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.ai.contract import DiscoverResult, Result
from app.models import Analysis, SourceRuleVersion, SourceSchedule
from app.modules.analysis import enqueue
from app.modules.tender_types import CheckResult, PageSample
from app.scraping.rules import (
    RuleCandidate,
    SourceRule,
    discover_request,
    rule_from_result,
)

MAX_PROPOSALS = 3
PROPOSAL_PERIOD = timedelta(days=7)


def load_rules(session: Session, source_id: str) -> list[RuleCandidate]:
    """Return the working rule first, followed by an untested proposal."""
    stored = session.scalars(
        select(SourceRuleVersion)
        .where(
            SourceRuleVersion.source_id == source_id,
            SourceRuleVersion.status.in_(("active", "candidate")),
        )
        .order_by(SourceRuleVersion.status, SourceRuleVersion.version.desc())
    )
    return [
        RuleCandidate(
            row.id, SourceRule.model_validate(row.rule), row.status == "active"
        )
        for row in stored
    ]


def settle_rules(
    session: Session, source_id: str, result: CheckResult, now: datetime
) -> None:
    if result.rejected_rules:
        # An active rule stays available. A failed check may only be temporary.
        session.execute(
            update(SourceRuleVersion)
            .where(
                SourceRuleVersion.id.in_(result.rejected_rules),
                SourceRuleVersion.status == "candidate",
            )
            .values(status="rejected", checked_at=now)
        )
    if result.rule_id is not None:
        used = session.get(SourceRuleVersion, result.rule_id)
        if used is not None and used.status == "candidate":
            session.execute(
                update(SourceRuleVersion)
                .where(
                    SourceRuleVersion.source_id == source_id,
                    SourceRuleVersion.status == "active",
                )
                .values(status="retired")
            )
            used.status = "active"
        if used is not None:
            used.checked_at = now
    if result.sample is not None:
        request_proposal(session, source_id, result.sample, now)


def request_proposal(
    session: Session, source_id: str, sample: PageSample, now: datetime
) -> None:
    waiting = session.scalar(
        select(func.count()).where(
            SourceRuleVersion.source_id == source_id,
            SourceRuleVersion.status == "candidate",
        )
    )
    recent = session.scalar(
        select(func.count()).where(
            Analysis.source_id == source_id,
            Analysis.created_at > now - PROPOSAL_PERIOD,
        )
    )
    if waiting or recent >= MAX_PROPOSALS:
        return
    enqueue(
        session,
        discover_request(sample),
        now,
        source_id=source_id,
        context=sample.model_dump(include={"url", "links"}),
    )


def accept_result(
    session: Session, analysis: Analysis, result: Result, now: datetime
) -> None:
    """Turn a valid proposal into a candidate and check the source again soon."""
    if not isinstance(result, DiscoverResult):
        return
    sample = PageSample(
        html=analysis.input["evidence"][0]["text"], **(analysis.context or {})
    )
    rule = rule_from_result(result, sample)
    if rule is None:
        return
    version = session.scalar(
        select(func.coalesce(func.max(SourceRuleVersion.version), 0)).where(
            SourceRuleVersion.source_id == analysis.source_id
        )
    )
    session.add(
        SourceRuleVersion(
            source_id=analysis.source_id,
            version=version + 1,
            status="candidate",
            rule=rule.model_dump(),
            created_at=now,
        )
    )
    schedule = session.get(SourceSchedule, analysis.source_id, with_for_update=True)
    if schedule is not None:
        if schedule.started_at is not None:
            schedule.next_at = now
        elif schedule.due_at is None or schedule.due_at > now:
            schedule.due_at = now
