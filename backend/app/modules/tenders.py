import json
from collections import defaultdict
from datetime import UTC, date, datetime, time
from hashlib import sha256
from urllib.parse import unquote_plus, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

from sqlalchemy import Numeric, cast, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, aliased

from app.api.tender_schemas import (
    TenderAnalysisRead,
    TenderDetail,
    TenderList,
    TenderQuery,
    TenderRead,
    TenderSource,
    TenderVersionRead,
)
from app.models import (
    Analysis,
    Source,
    Tender,
    TenderAnalysis,
    TenderCheck,
    TenderObservation,
    TenderVersion,
)
from app.modules.sources import validate_url
from app.modules.tender_links import (
    BANK_JATIM,
    bank_jatim_download_caption,
    is_bank_jatim_pdf,
    is_sealed,
    stable_url,
    tender_key,
)
from app.modules.tender_types import (
    CheckResult,
    PortalDate,
    PortalLink,
    RegistrationStatus,
    TenderData,
    TenderSort,
)

JAKARTA = ZoneInfo("Asia/Jakarta")
TRACKING_QUERY_KEYS = {"fbclid", "gclid", "msclkid"}


def utc_now() -> datetime:
    return datetime.now(UTC)


def _url_key(url: str) -> str:
    parsed = urlsplit(stable_url(url))
    parameters = []
    for parameter in parsed.query.split("&"):
        key = unquote_plus(parameter.partition("=")[0]).lower()
        if not key.startswith("utm_") and key not in TRACKING_QUERY_KEYS:
            parameters.append(parameter)
    query = "&".join(parameters)
    return validate_url(urlunsplit(parsed._replace(query=query))).key


def _identity_key(code: str | None, fallback: str) -> str:
    identity = (
        f"code:{code.strip()}" if code and code.strip() else f"fallback:{fallback}"
    )
    return sha256(identity.encode()).hexdigest()


def _link_key(link: PortalLink) -> tuple[str, str, str]:
    title = link.title if is_sealed(link.url) else ""
    return link.kind, stable_url(link.url), title


def _iom_deadline_only(data: TenderData) -> bool:
    return (
        data.organizer == "IOM"
        and data.official_url.startswith("https://www.ungm.org/Public/Notice/")
        and (data.description or "").startswith("Tenggat UNGM:")
        and "\n" not in data.description
    )


def _merge_data(previous: TenderData | None, observed: TenderData) -> TenderData:
    if previous is None:
        return observed

    confirmed = {
        key: value
        for key, value in observed.model_dump(
            exclude={"evidence", "links"}, exclude_none=True
        ).items()
        if not isinstance(value, str) or value.strip()
    }
    download_caption = bank_jatim_download_caption(
        previous.official_url, previous.description
    )
    if download_caption and "description" not in confirmed:
        confirmed["description"] = None
    # The stored fields still come from the detail that an earlier check could read.
    if (
        observed.detail_status == "unavailable"
        and previous.detail_status == "available"
        and not download_caption
    ):
        confirmed.pop("detail_status")
    # UNGM repeats the deadline on the list, but only the detail has the body.
    if (
        _iom_deadline_only(observed)
        and observed.official_url == previous.official_url
        and (previous.description or "").startswith("Tenggat UNGM:")
    ):
        _, separator, body = previous.description.partition("\n")
        confirmed["description"] = (observed.description + separator + body)[:12000]
    # An inaccessible attachment must not erase a previously readable copy.
    prior = {_link_key(link): link for link in previous.links}
    for link in observed.links:
        key = _link_key(link)
        if not link.text and key in prior:
            link = link.model_copy(update={"text": prior[key].text})
        prior[key] = link
    confirmed["links"] = list(prior.values())
    # Older private values can survive the merge even after a public observation.
    confirmed["restricted"] = previous.restricted or observed.restricted
    evidence = {
        key: value
        for key, value in previous.evidence.items()
        if key not in confirmed or getattr(previous, key) == confirmed[key]
    }
    evidence.update(observed.evidence)
    return previous.model_copy(update={**confirmed, "evidence": evidence})


def _fingerprint(data: TenderData, url_key: str) -> str:
    substantive = data.model_dump(exclude={"evidence"})
    for field, value in substantive.items():
        if isinstance(value, datetime):
            substantive[field] = value.astimezone(UTC).isoformat()
        elif isinstance(value, date):
            substantive[field] = value.isoformat()
        elif isinstance(value, str):
            substantive[field] = " ".join(value.split())
    if data.links:
        for entry in substantive["links"]:
            entry["url"] = stable_url(entry["url"])
        substantive["links"].sort(
            key=lambda entry: (entry["kind"], entry["url"], entry["title"])
        )
    else:
        # Keep the fingerprints of existing records without attachments stable.
        substantive.pop("links")
    if not data.restricted:
        substantive.pop("restricted")
    substantive["official_url"] = url_key
    return sha256(json.dumps(substantive, sort_keys=True).encode()).hexdigest()


def record_check(
    session: Session,
    source_id: str,
    result: CheckResult,
    checked_at: datetime,
    is_sample: bool = False,
) -> TenderCheck:
    if checked_at.utcoffset() is None:
        raise ValueError("Waktu pemeriksaan memerlukan zona waktu.")

    # Serialize identity and version changes for one source in the caller's transaction.
    source = session.scalar(
        select(Source).where(Source.id == source_id).with_for_update()
    )
    if source is None:
        raise ValueError("Sumber tender tidak ditemukan.")

    existing = session.scalar(
        select(TenderCheck).where(
            TenderCheck.source_id == source_id,
            TenderCheck.is_sample == is_sample,
            TenderCheck.checked_at == checked_at,
        )
    )
    if existing is not None:
        return existing

    check = TenderCheck(
        source_id=source_id,
        is_sample=is_sample,
        checked_at=checked_at,
        status=result.status,
        reason=result.reason,
        locked_count=sum(
            item.detail_status == "access_required" for item in result.items
        ),
    )
    session.add(check)
    session.flush()
    if result.status == "failed" or not result.items:
        return check

    tenders = session.scalars(
        select(Tender).where(
            Tender.source_id == source_id, Tender.is_sample == is_sample
        )
    ).all()
    by_identity = {tender.identity_key: tender for tender in tenders}
    by_url: dict[str, set[str]] = defaultdict(set)
    for tender in tenders:
        by_url[tender.url_key].add(tender.identity_key)

    # Distinct official codes may share a fallback list URL when details are locked.
    list_url_key = _url_key(result.list_url or source.url)
    candidates = [(item, _url_key(item.official_url)) for item in result.items]
    for item, url_key in candidates:
        if item.code and item.code.strip():
            by_url[url_key].add(_identity_key(item.code, url_key))

    previous_observations = {
        tender_id: observed_at
        for tender_id, observed_at in session.execute(
            select(TenderObservation.tender_id, func.max(TenderCheck.checked_at))
            .join(TenderCheck, TenderCheck.id == TenderObservation.check_id)
            .where(
                TenderCheck.source_id == source_id, TenderCheck.is_sample == is_sample
            )
            .group_by(TenderObservation.tender_id)
        )
    }
    latest = _latest_versions().subquery()
    versions = {
        version.tender_id: version
        for version in session.scalars(
            select(aliased(TenderVersion, latest))
            .join(Tender, Tender.id == latest.c.tender_id)
            .where(Tender.source_id == source_id, Tender.is_sample == is_sample)
        )
    }

    updates: dict[str, tuple[Tender, TenderData]] = {}
    observed_ids: set[str] = set()
    for item, url_key in candidates:
        fallback = url_key
        shared = url_key == list_url_key or is_sealed(item.official_url)
        if shared:
            fallback = json.dumps(
                [
                    " ".join(item.title.casefold().split()),
                    (item.organizer or "").strip().casefold(),
                    item.published_at.isoformat() if item.published_at else None,
                    *(
                        [item.evidence["contract"]]
                        if item.evidence.get("contract")
                        else []
                    ),
                ]
            )
        code = item.code.strip() if item.code else None
        provisional = _identity_key(None, fallback)
        identity = _identity_key(code, fallback)
        tender = by_identity.get(identity)
        if tender is None:
            matches = set() if shared else by_url[url_key] - {provisional}
            if code and matches == {identity}:
                tender = by_identity.get(provisional)
            elif not code and len(matches) == 1:
                tender = by_identity.get(next(iter(matches)))
            if tender is None:
                tender = Tender(
                    source_id=source_id,
                    is_sample=is_sample,
                    identity_key=identity,
                    url_key=url_key,
                )
                session.add(tender)
                session.flush()
                by_identity[identity] = tender
                by_url[url_key].add(identity)

        observed_ids.add(tender.id)
        if (
            tender.id in previous_observations
            and previous_observations[tender.id] > checked_at
        ):
            continue

        if code and tender.identity_key == provisional:
            del by_identity[provisional]
            by_url[url_key].discard(provisional)
            tender.identity_key = identity
            by_identity[identity] = tender

        if tender.id in updates:
            previous = updates[tender.id][1]
        else:
            prior_version = versions.get(tender.id)
            previous = (
                TenderData.model_validate(prior_version.payload)
                if prior_version
                else None
            )
        updates[tender.id] = tender, _merge_data(previous, item)

    for tender, data in updates.values():
        url_key = _url_key(data.official_url)
        tender.url_key = url_key
        fingerprint = _fingerprint(data, url_key)
        prior_version = versions.get(tender.id)
        if prior_version is None or prior_version.fingerprint != fingerprint:
            session.add(
                TenderVersion(
                    tender_id=tender.id,
                    observed_at=checked_at,
                    fingerprint=fingerprint,
                    payload=data.model_dump(mode="json"),
                )
            )
    for tender_id in observed_ids:
        session.add(TenderObservation(tender_id=tender_id, check_id=check.id))
    session.flush()
    return check


def _stored_payloads(session: Session, source_id: str):
    return session.scalars(
        select(TenderVersion.payload)
        .join(Tender, Tender.id == TenderVersion.tender_id)
        .where(Tender.source_id == source_id, Tender.is_sample.is_(False))
        .ext(distinct_on(TenderVersion.tender_id))
        .order_by(TenderVersion.tender_id, TenderVersion.observed_at.desc())
    )


def stored_bank_pdfs(session: Session, source_id: str) -> dict[str, str]:
    """Find unread public PDFs observed on the bank's own articles."""
    pdfs = {}
    for payload in _stored_payloads(session, source_id):
        data = TenderData.model_validate(payload)
        if (
            data.restricted
            or data.detail_status == "access_required"
            or not data.official_url.startswith(BANK_JATIM + "/")
        ):
            continue
        for link in data.links:
            if (
                link.kind == "attachment"
                and not link.text
                and is_bank_jatim_pdf(link.url)
            ):
                pdfs[data.official_url] = link.url
                break
    return pdfs


def stored_details(session: Session, source_id: str, now: datetime) -> dict[str, str]:
    """Map tenders to a settled detail outcome, leaving out those that may change."""
    found = defaultdict(set)
    for payload in _stored_payloads(session, source_id):
        data = TenderData.model_validate(payload)
        if bank_jatim_download_caption(data.official_url, data.description):
            continue
        if _iom_deadline_only(data):
            # Older checks sometimes retained only the list deadline.
            continue
        state, _ = registration_state(data, now)
        active = state in {"open", "upcoming"}
        key = tender_key(data.official_url, data.title, data.evidence.get("contract"))
        found[key].add(None if active else data.detail_status)
    return {
        key: status
        for key, (status, *others) in found.items()
        if not others and status in {"available", "access_required"}
    }


def _latest_versions():
    ranked = select(
        TenderVersion,
        func.row_number()
        .over(
            partition_by=TenderVersion.tender_id,
            order_by=TenderVersion.observed_at.desc(),
        )
        .label("version_rank"),
    ).subquery()
    return select(aliased(TenderVersion, ranked)).where(ranked.c.version_rank == 1)


def _as_instant(value: PortalDate) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.combine(value, time.min, tzinfo=JAKARTA)


def registration_state(
    data: TenderData, now: datetime
) -> tuple[RegistrationStatus, str]:
    start, end = data.registration_start, data.registration_end
    today = now.astimezone(JAKARTA).date()
    stage = (data.detail_stage or data.source_status).casefold().strip()

    if any(
        term in stage for term in ("dibatalkan", "pembatalan", "cancelled", "canceled")
    ):
        return "cancelled", "Portal menyatakan tender dibatalkan."

    if isinstance(end, datetime):
        expired = now >= end
    else:
        expired = end is not None and today > end
    if expired:
        return "closed", "Batas pendaftaran telah lewat."

    completed = stage in (
        "selesai",
        "tender selesai",
        "lelang selesai",
        "pekerjaan selesai",
        "closed",
        "close",
        "tender gagal",
        "completed",
    )
    completed = completed or any(
        term in stage
        for term in (
            "pendaftaran ditutup",
            "pendaftaran selesai",
            "pendaftaran berakhir",
            "evaluasi",
            "penetapan pemenang",
            "pengumuman pemenang",
            "pengumuman tender gagal",
            "masa sanggah",
        )
    )
    if completed and (end is None or data.detail_stage):
        return "closed", "Tahap resmi menunjukkan pendaftaran telah berakhir."
    if completed:
        return "unknown", "Tahap resmi dan jadwal pendaftaran berbeda."

    if start is not None and end is not None and _as_instant(start) > _as_instant(end):
        if (
            isinstance(end, datetime)
            or _as_instant(start).astimezone(JAKARTA).date() != end
        ):
            return "unknown", "Jadwal awal dan akhir pendaftaran bertentangan."
    if start is not None and now < _as_instant(start):
        return "upcoming", "Pendaftaran belum dimulai."
    if isinstance(end, date) and not isinstance(end, datetime) and today == end:
        return "unknown", "Portal hanya mencantumkan tanggal akhir pendaftaran."
    if start is not None and end is not None:
        return "open", "Jadwal resmi menunjukkan pendaftaran sedang berlangsung."
    if stage in (
        "pendaftaran dibuka",
        "pendaftaran terbuka",
        "registration open",
    ):
        return "open", "Portal menyatakan pendaftaran dibuka."
    if stage in ("belum dibuka", "pendaftaran belum dibuka"):
        return "upcoming", "Portal menyatakan pendaftaran belum dibuka."
    return "unknown", "Jadwal pendaftaran belum diketahui."


def _latest_checks(session: Session) -> dict[tuple[str, bool], TenderCheck]:
    ranked = select(
        TenderCheck,
        func.row_number()
        .over(
            partition_by=(TenderCheck.source_id, TenderCheck.is_sample),
            order_by=TenderCheck.checked_at.desc(),
        )
        .label("check_rank"),
    ).subquery()
    checks = session.scalars(
        select(aliased(TenderCheck, ranked)).where(ranked.c.check_rank == 1)
    )
    return {(check.source_id, check.is_sample): check for check in checks}


def _observation_summary():
    return (
        select(
            TenderObservation.tender_id,
            func.max(TenderCheck.checked_at).label("observed_at"),
            func.count().label("check_count"),
        )
        .join(TenderCheck, TenderCheck.id == TenderObservation.check_id)
        .group_by(TenderObservation.tender_id)
        .subquery()
    )


def _tender_read(
    tender: Tender,
    source: Source,
    observed_at: datetime,
    payload: dict,
    check: TenderCheck,
    now: datetime,
    analysis: Analysis | None = None,
) -> TenderRead:
    data = TenderData.model_validate(payload)
    status, reason = registration_state(data, now)
    return TenderRead(
        **data.model_dump(),
        id=tender.id,
        source_id=source.id,
        source_url=source.url,
        is_sample=tender.is_sample,
        registration_status=status,
        status_reason=reason,
        checked_at=check.checked_at,
        check_status=check.status,
        check_reason=check.reason,
        observed_at=observed_at,
        analysis=_analysis_read(analysis) if analysis else None,
    )


def _analysis_read(analysis: Analysis) -> TenderAnalysisRead:
    read = TenderAnalysisRead(status=analysis.status, local_only=analysis.local_only)
    if analysis.result is not None:
        result = analysis.result
        evidence = {item["id"]: item["text"] for item in analysis.input["evidence"]}
        read.level = result["level"]
        read.reason = result["reason"]
        read.unknowns = result["unknowns"]
        read.evidence = [evidence[key] for key in result["evidence_ids"]]
        read.assessed_at = analysis.completed_at
        read.simulated = analysis.provider == "simulation"
    return read


def _sort_key(tender: TenderRead, sort: TenderSort) -> tuple:
    if sort == "title":
        return tender.title.casefold(), tender.id
    if sort == "newest":
        published_at = (
            _as_instant(tender.published_at)
            if tender.published_at
            else tender.observed_at
        )
        return -published_at.timestamp(), tender.id
    if sort == "hps_desc":
        return tender.hps is None, -(tender.hps or 0), tender.id
    level = tender.analysis.level if tender.analysis else None
    rank = {"high": 0, "medium": 1, "low": 3}.get(level or "unknown", 2)
    return (
        rank if sort == "relevance" else 0,
        tender.registration_end is None,
        _as_instant(tender.registration_end)
        if tender.registration_end
        else datetime.max.replace(tzinfo=UTC),
        tender.id,
    )


def search_tenders(session: Session, query: TenderQuery, now: datetime) -> TenderList:
    latest = _latest_versions().subquery()
    observations = _observation_summary()
    statement = (
        select(Tender, Source, observations.c.observed_at, latest.c.payload, Analysis)
        .join(Source, Source.id == Tender.source_id)
        .join(latest, latest.c.tender_id == Tender.id)
        .join(observations, observations.c.tender_id == Tender.id)
        .outerjoin(TenderAnalysis, TenderAnalysis.tender_id == Tender.id)
        .outerjoin(Analysis, Analysis.key == TenderAnalysis.key)
    )
    if query.q and query.q.strip():
        term = query.q.strip()
        statement = statement.where(
            latest.c.payload["title"].astext.icontains(term, autoescape=True)
            | latest.c.payload["code"].astext.icontains(term, autoescape=True)
            | latest.c.payload["organizer"].astext.icontains(term, autoescape=True)
        )
    if query.source_id is not None:
        statement = statement.where(Tender.source_id == str(query.source_id))
    if query.organizer and query.organizer.strip():
        statement = statement.where(
            latest.c.payload["organizer"].astext.icontains(
                query.organizer.strip(), autoescape=True
            )
        )
    if query.location and query.location.strip():
        statement = statement.where(
            latest.c.payload["location"].astext.icontains(
                query.location.strip(), autoescape=True
            )
        )
    hps = cast(latest.c.payload["hps"].astext, Numeric)
    if query.min_hps is not None:
        statement = statement.where(hps >= query.min_hps)
    if query.max_hps is not None:
        statement = statement.where(hps <= query.max_hps)

    checks = _latest_checks(session)
    candidates = [
        _tender_read(
            tender,
            source,
            observed_at,
            payload,
            checks[(source.id, tender.is_sample)],
            now,
            analysis,
        )
        for tender, source, observed_at, payload, analysis in session.execute(statement)
    ]
    if query.status is not None:
        candidates = [
            candidate
            for candidate in candidates
            if candidate.registration_status == query.status
        ]
    candidates.sort(key=lambda tender: _sort_key(tender, query.sort))
    start = (query.page - 1) * query.page_size

    sources = []
    for source in session.scalars(select(Source).order_by(Source.url, Source.id)):
        check = checks.get((source.id, False)) or checks.get((source.id, True))
        if check is not None:
            sources.append(
                TenderSource(
                    id=source.id,
                    url=source.url,
                    checked_at=check.checked_at,
                    check_status=check.status,
                    check_reason=check.reason,
                    is_sample=check.is_sample,
                )
            )
    return TenderList(
        items=candidates[start : start + query.page_size],
        total=len(candidates),
        page=query.page,
        page_size=query.page_size,
        sources=sources,
    )


def fetch_tender(
    session: Session, tender_id: str, now: datetime
) -> TenderDetail | None:
    tender = session.get(Tender, tender_id)
    if tender is None:
        return None
    source = session.get(Source, tender.source_id)
    assert source is not None
    check = session.scalar(
        select(TenderCheck)
        .where(
            TenderCheck.source_id == source.id,
            TenderCheck.is_sample == tender.is_sample,
        )
        .order_by(TenderCheck.checked_at.desc())
        .limit(1)
    )
    observations = _observation_summary()
    observed_at, check_count = session.execute(
        select(observations.c.observed_at, observations.c.check_count).where(
            observations.c.tender_id == tender.id
        )
    ).one()
    versions = [
        TenderVersionRead(
            **version.payload, id=version.id, observed_at=version.observed_at
        )
        for version in session.scalars(
            select(TenderVersion)
            .where(TenderVersion.tender_id == tender.id)
            .order_by(TenderVersion.observed_at.desc())
        )
    ]
    assert check is not None
    current = _tender_read(
        tender,
        source,
        observed_at,
        versions[0].model_dump(exclude={"id", "observed_at"}),
        check,
        now,
        session.scalar(
            select(Analysis)
            .join(TenderAnalysis, TenderAnalysis.key == Analysis.key)
            .where(TenderAnalysis.tender_id == tender.id)
        ),
    )
    return TenderDetail(
        **current.model_dump(), versions=versions, check_count=check_count
    )
