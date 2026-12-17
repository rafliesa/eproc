from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import AwareDatetime, BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.contract import company_profile
from app.ai.providers import load_settings
from app.api.session import AUTH_RESPONSE, require_login
from app.api.sources import STORAGE_RESPONSE
from app.db import get_engine
from app.models import AIUsage, Analysis
from app.modules.analysis import analysis_counts, month_start, spent_this_month
from app.modules.tenders import utc_now

router = APIRouter(
    prefix="/api/ai",
    tags=["AI"],
    dependencies=[Depends(require_login)],
    responses={**AUTH_RESPONSE, 503: STORAGE_RESPONSE},
)

Problem = Literal[
    "disabled",
    "unknown_provider",
    "missing_key",
    "missing_price",
    "missing_budget",
    "budget",
    "quota",
    "auth",
    "transient",
]


class Service(BaseModel):
    id: str
    name: str
    text: str


class AIStatus(BaseModel):
    provider: str | None
    model: str | None
    external: bool
    # Why queued analyses are waiting, if they are.
    problem: Problem | None
    month_start: AwareDatetime
    budget_idr: float
    spent_idr: float
    # The part of spent_idr whose real cost the provider has not reported.
    estimated_idr: float
    calls: int
    pending: int
    private: int
    failed: int
    done: int
    profile_version: int
    services: list[Service]


@router.get("", response_model=AIStatus)
def ai_status(now: Annotated[datetime, Depends(utc_now)]) -> AIStatus:
    """Show configuration state and spending without revealing the API key."""
    settings = load_settings()
    start = month_start(now)
    with Session(get_engine()) as session:
        counts = analysis_counts(session)
        estimated, calls = session.execute(
            select(
                func.coalesce(func.sum(AIUsage.cost_idr).filter(AIUsage.estimated), 0),
                func.count(),
            ).where(AIUsage.started_at >= start)
        ).one()
        problem = settings.problem or session.scalar(
            select(Analysis.reason)
            .where(
                Analysis.status == "pending",
                Analysis.local_only.is_(False),
                Analysis.reason.in_(("budget", "quota", "auth", "transient")),
            )
            .order_by(Analysis.next_at)
            .limit(1)
        )
        spent = spent_this_month(session, now)
    provider = settings.provider
    profile = company_profile()
    return AIStatus(
        provider=provider.name if provider else None,
        model=provider.model if provider else None,
        external=bool(provider and provider.external),
        problem=problem,
        month_start=start,
        budget_idr=settings.budget_idr,
        spent_idr=spent,
        estimated_idr=estimated,
        calls=calls,
        profile_version=profile["version"],
        services=profile["services"],
        **counts,
    )
