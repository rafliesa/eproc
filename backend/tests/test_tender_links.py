from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.modules.sources import save_source, validate_url
from app.modules.tender_types import CheckResult, PortalLink, TenderData
from app.modules.tenders import record_check

BASE = "https://example.org/news"
KAK = "https://example.org/details/kak.pdf"


def test_opaque_ids_on_unrelated_portals_are_preserved():
    from app.modules.tender_links import stable_url

    url = "https://example.org/notice/eyJpdiI6abc"
    assert stable_url(url) == url


def test_attachment_and_cursor_urls_must_be_public():
    with pytest.raises(ValidationError):
        PortalLink(kind="kak", title="Kerangka acuan", url="http://localhost/x")
    with pytest.raises(ValidationError):
        CheckResult(status="partial", items=[], resume_url=BASE + "?token=x")


def test_partial_recheck_retains_attachment_and_text(database, client):
    now = datetime(2026, 12, 17, tzinfo=UTC)
    with Session(database) as session, session.begin():
        source, _ = save_source(session, validate_url(BASE))
        kak = PortalLink(kind="kak", title="Kerangka acuan", url=KAK, text="Papan nama")
        schedule = PortalLink(kind="schedule", title="Jadwal", url=BASE + "/schedule")
        for i, links in enumerate(
            [
                [kak, schedule],
                [kak.model_copy(update={"text": None})],
                [],
                [schedule, kak],
                [kak.model_copy(update={"text": "Papan dan neon"})],
            ]
        ):
            item = TenderData(
                code="B",
                title="Neon",
                source_status="Proses",
                official_url=BASE + "/B",
                links=links,
            )
            record_check(
                session,
                source.id,
                CheckResult(status="partial", items=[item]),
                now + timedelta(hours=i),
            )
    result = client.get("/api/tenders").json()["items"][0]
    detail = client.get("/api/tenders/" + result["id"]).json()
    assert detail["check_count"] == 5
    new, original = detail["versions"]
    assert original["links"][0]["text"] == "Papan nama"
    assert new["links"][0]["text"] == "Papan dan neon"
    assert new["links"][1]["kind"] == "schedule"
