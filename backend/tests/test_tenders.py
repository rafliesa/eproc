from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.main import app
from app.modules.tender_types import CheckResult, TenderData
from app.modules.tenders import record_check, utc_now

NOW = datetime(2026, 12, 17, 4, tzinfo=UTC)


@pytest.fixture
def frozen_clock(monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, utc_now, lambda: NOW)


def source(client, name):
    response = client.post(
        "/api/sources", json={"url": f"https://{name}.example.org/tenders"}
    )
    assert response.status_code == 201
    return response.json()["id"]


def package(**fields):
    return TenderData.model_validate(
        {
            "code": "A-17",
            "title": "Pengadaan alat",
            "organizer": "Universitas Contoh",
            "location": "Malang",
            "source_status": "Proses",
            "official_url": "https://a.example.org/tenders/A-17",
            **fields,
        }
    )


def check(
    database,
    source_id,
    *items,
    minutes=0,
    status="complete",
    reason=None,
    is_sample=False,
):
    with Session(database) as session, session.begin():
        result = CheckResult(status=status, items=list(items), reason=reason)
        return record_check(
            session,
            source_id,
            result,
            NOW + timedelta(minutes=minutes),
            is_sample=is_sample,
        ).id


def test_contracts_with_same_title_and_unit_remain_distinct(client, database):
    from sqlalchemy import select

    from app.models import TenderObservation

    url = "https://apis.unair.ac.id/det-pengadaan"
    sid = client.post("/api/sources", json={"url": url}).json()["id"]
    items = [
        package(code=None, official_url=url, evidence={"contract": f"2026 / {amount}"})
        for amount in [1000, 2000]
    ]
    ids = [
        check(database, sid, *items),
        check(database, sid, *reversed(items), minutes=1),
    ]
    with Session(database) as session:
        first, second = [
            set(
                session.scalars(
                    select(TenderObservation.tender_id).where(
                        TenderObservation.check_id == cid
                    )
                )
            )
            for cid in ids
        ]
        assert first == second and len(first) == 2


def sealed(number):
    """Build a Laravel link token, which is different on every page load."""
    from base64 import b64encode
    from json import dumps

    return b64encode(
        dumps(
            {"iv": f"{number}", "value": "x", "mac": "y"}, separators=(",", ":")
        ).encode()
    ).decode()


def test_changing_link_tokens_do_not_create_new_tenders(client, database):
    from sqlalchemy import func, select

    from app.models import Tender, TenderVersion
    from app.modules.tenders import stored_details

    home = "https://dpt.um.ac.id/"
    sid = client.post("/api/sources", json={"url": home}).json()["id"]

    def visit(number):
        # The same package was tendered twice, on different dates.
        return [
            package(
                code=None,
                official_url=f"{home}download_pengumuman/{sealed(number + offset)}",
                source_status="Selesai",
                detail_status="available",
                evidence={"contract": f"Mulai {start}"},
                links=[
                    {
                        "kind": "attachment",
                        "title": title,
                        "url": f"{home}files/{sealed(number + offset)}",
                    }
                    for title in ("Dokumen", "Hasil")
                ],
            )
            for offset, start in enumerate(["2026-04-04", "2026-04-17"])
        ]

    check(database, sid, *visit(10))
    check(database, sid, *reversed(visit(20)), minutes=1)
    with Session(database) as session:
        assert session.scalar(select(func.count()).select_from(Tender)) == 2
        versions = session.scalars(select(TenderVersion)).all()
        assert len(versions) == 2
        assert [len(version.payload["links"]) for version in versions] == [2, 2]
        assert len(stored_details(session, sid, NOW)) == 2


def test_unpad_random_link_suffix_is_one_tender(client, database):
    from sqlalchemy import func, select

    from app.models import Tender

    home = "https://eproc.unpad.ac.id/index.php/home"
    sid = client.post("/api/sources", json={"url": home}).json()["id"]
    for minute, suffix in enumerate([0, 7, 10]):
        item = package(code=None, official_url=f"{home}/detail/McBbB261214/{suffix}")
        check(database, sid, item, minutes=minute)
    with Session(database) as session:
        assert session.scalar(select(func.count()).select_from(Tender)) == 1


def test_search_filters_order_and_unknown_values(client, database, frozen_clock):
    left = source(client, "a")
    right = source(client, "b")
    check(
        database,
        left,
        package(
            hps=3_750_000_000,
            budget=4_000_000_000,
            registration_start="2026-12-15",
            registration_end="2026-12-24T00:00:00+07:00",
        ),
        package(
            code="A-18",
            title="Perawatan gedung",
            official_url="https://a.example.org/A-18",
            registration_end="2026-12-19",
        ),
    )
    check(
        database,
        right,
        package(
            code="B-01",
            title="Pengadaan kursi",
            organizer="Kampus lain",
            location="Bandung",
            official_url="https://b.example.org/B-01",
        ),
        minutes=60,
    )
    rows = client.get(
        "/api/tenders", params={"q": "UNIVERSITAS", "sort": "deadline"}
    ).json()
    assert rows["total"] == 2
    assert [row["code"] for row in rows["items"]] == ["A-18", "A-17"]
    assert rows["items"][0]["hps"] is None
    filtered = client.get(
        "/api/tenders",
        params={
            "source_id": left,
            "organizer": "contoh",
            "location": "mal",
            "min_hps": 3_000_000_000,
            "max_hps": 4_000_000_000,
            "status": "open",
        },
    ).json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["registration_end"] == "2026-12-24T00:00:00+07:00"
    assert filtered["items"][0]["hps"] == 3_750_000_000
    assert filtered["items"][0]["budget"] == 4_000_000_000
    assert filtered["items"][0]["official_url"].endswith("/A-17")
    assert client.get("/api/tenders", params={"q": "a-18"}).json()["total"] == 1
    assert client.get("/api/tenders", params={"q": "%"}).json()["total"] == 0
    assert (
        client.get("/api/tenders", params={"sort": "newest"}).json()["items"][0]["code"]
        == "B-01"
    )
    assert (
        client.get("/api/tenders", params={"sort": "hps_desc"}).json()["items"][0][
            "code"
        ]
        == "A-17"
    )
    page = client.get(
        "/api/tenders", params={"sort": "title", "page": 2, "page_size": 1}
    ).json()
    assert (page["page"], page["page_size"], page["total"]) == (2, 1, 3)
    assert page["items"][0]["code"] == "B-01"
    assert (
        client.get("/api/tenders", params={"min_hps": 2, "max_hps": 1}).status_code
        == 422
    )
    assert client.get("/api/tenders", params={"page": 0}).status_code == 422
    assert client.get(f"/api/tenders/{uuid4()}").status_code == 404


def test_identical_checks_and_deadline_change_preserve_versions(
    client, database, frozen_clock
):
    source_id = source(client, "a")
    initial = package(registration_start="2026-12-11", registration_end="2026-12-16")
    check(database, source_id, initial, minutes=-180)
    first_id = client.get("/api/tenders").json()["items"][0]["id"]
    same = initial.model_copy(
        update={"official_url": initial.official_url + "?utm_source=label"}
    )
    check(database, source_id, same, minutes=-120)
    extended = initial.model_copy(update={"registration_end": date(2026, 12, 22)})
    latest = check(database, source_id, extended, minutes=-60)
    assert check(database, source_id, extended, minutes=-60) == latest
    current = client.get(f"/api/tenders/{first_id}").json()
    assert client.get("/api/tenders").json()["total"] == 1
    assert current["check_count"] == 3
    assert current["registration_status"] == "open"
    assert [version["registration_end"] for version in current["versions"]] == [
        "2026-12-22",
        "2026-12-16",
    ]


def test_registration_status_uses_detail_wib_and_separate_offer_date(
    client, database, frozen_clock
):
    source_id = source(client, "a")
    check(
        database,
        source_id,
        package(
            detail_stage="Selesai",
            registration_start="2026-12-12",
            registration_end="2026-12-19",
        ),
        package(
            code="A-18",
            source_status="Evaluasi",
            registration_end="2026-12-17T10:00:00+07:00",
            offer_end="2026-12-23",
        ),
        package(
            code="A-19", source_status="Pendaftaran", registration_end="2026-12-17"
        ),
        package(code="A-20", source_status="Pendaftaran"),
        package(code="A-21", source_status="Dibatalkan"),
        package(
            code="A-22", registration_start="2026-12-18", registration_end="2026-12-26"
        ),
    )
    rows = {row["code"]: row for row in client.get("/api/tenders").json()["items"]}
    assert [rows[f"A-{index}"]["registration_status"] for index in range(17, 23)] == [
        "closed",
        "closed",
        "unknown",
        "unknown",
        "cancelled",
        "upcoming",
    ]
    assert rows["A-17"]["source_status"] == "Proses"
    assert rows["A-17"]["detail_stage"] == "Selesai"
    assert rows["A-17"]["status_reason"]
    assert rows["A-18"]["offer_end"] == "2026-12-23"


def test_partial_and_failed_checks_keep_values_and_keep_samples_isolated(
    client, database, frozen_clock
):
    left = source(client, "a")
    right = source(client, "b")
    empty = source(client, "c")
    source(client, "unchecked")
    opened = package(
        hps=850_000_000,
        registration_start="2026-12-07",
        registration_end="2026-12-19",
        evidence={"hps": "Detail · Rp850.000.000"},
    )
    check(database, left, opened, minutes=-120)
    check(database, right, package(code="B-17"), minutes=-120)
    check(database, empty, status="failed", reason="Koneksi gagal.")
    check(
        database,
        left,
        package(detail_status="unavailable"),
        minutes=-60,
        status="partial",
        reason="Detail gagal.",
    )
    check(database, left, status="failed", reason="Koneksi gagal.")
    check(
        database,
        left,
        opened.model_copy(update={"hps": 55}),
        minutes=60,
        is_sample=True,
    )
    response = client.get("/api/tenders").json()
    assert response["total"] == 3
    rows = {(row["source_id"], row["is_sample"]): row for row in response["items"]}
    kept = rows[(left, False)]
    assert kept["hps"] == 850_000_000
    assert kept["evidence"]["hps"] == "Detail · Rp850.000.000"
    assert kept["registration_status"] == "open"
    assert kept["detail_status"] == "unavailable"
    assert kept["check_status"] == "failed"
    assert kept["check_reason"] == "Koneksi gagal."
    assert kept["observed_at"] != kept["checked_at"]
    assert rows[(right, False)]["check_status"] == "complete"
    assert rows[(left, True)]["hps"] == 55
    assert rows[(left, True)]["check_status"] == "complete"
    sources = {item["id"]: item for item in response["sources"]}
    assert set(sources) == {left, right, empty}
    assert sources[left]["check_status"] == "failed"
    assert sources[left]["is_sample"] is False


def test_budget_limited_check_keeps_a_detail_that_was_already_read(
    client, database, frozen_clock
):
    from app.modules.tenders import stored_details

    sid = source(client, "a")
    read = package(detail_status="available", location="Malang")
    still_open = package(
        code="B-18",
        official_url="https://a.example.org/tenders/B-18",
        detail_status="available",
        registration_start="2026-12-07",
        registration_end="2026-12-19",
    )
    locked = package(
        code="C-19",
        official_url="https://a.example.org/tenders/C-19",
        detail_status="access_required",
    )
    check(database, sid, read, still_open, locked, minutes=-60)
    check(
        database,
        sid,
        read.model_copy(update={"detail_status": "unavailable", "location": None}),
        minutes=-30,
        status="partial",
    )
    rows = {row["code"]: row for row in client.get("/api/tenders").json()["items"]}
    assert rows["A-17"]["detail_status"] == "available"
    assert rows["A-17"]["location"] == "Malang"
    with Session(database) as session:
        # Open tenders are always read again because their schedule can still move.
        assert stored_details(session, sid, NOW) == {
            read.official_url: "available",
            locked.official_url: "access_required",
        }


def test_bank_jatim_download_caption_is_rechecked_and_not_preserved(client, database):
    from app.modules.tenders import stored_details

    home = "https://www.bankjatim.co.id/id/informasi/lelang-pengadaan"
    sid = client.post("/api/sources", json={"url": home}).json()["id"]
    item = package(
        official_url=f"{home}/pengadaan-alat",
        description="Kategori : Download",
        detail_status="available",
    )
    check(database, sid, item)
    with Session(database) as session:
        assert stored_details(session, sid, NOW) == {}
    check(
        database,
        sid,
        item.model_copy(update={"description": None, "detail_status": "unavailable"}),
        minutes=1,
    )
    [latest] = client.get("/api/tenders").json()["items"]
    assert latest["detail_status"] == "unavailable"
    assert latest["description"] is None


def test_portal_date_requires_explicit_precision_and_offset():
    assert package(registration_end="2026-12-17").registration_end == date(2026, 12, 17)
    offset_midnight = package(
        registration_end="2026-12-17T00:00:00+07:00"
    ).registration_end
    assert isinstance(offset_midnight, datetime)
    assert offset_midnight.utcoffset() == timedelta(hours=7)
    for invalid in ("2026-12-17T00:00:00", 1_766_014_800):
        with pytest.raises(ValidationError):
            package(registration_end=invalid)


def test_list_url_fallback_and_out_of_order_results(client, database, frozen_clock):
    source_id = source(client, "a")
    list_url = "https://a.example.org/tenders"
    first = package(code=None, title="Perawatan lift", official_url=list_url)
    second = package(code=None, title="Perawatan atap", official_url=list_url)
    check(database, source_id, first, second, minutes=-120)
    check(database, source_id, first, second, minutes=-90)
    check(database, source_id, first.model_copy(update={"hps": 200}), minutes=-15)
    check(database, source_id, first.model_copy(update={"hps": 100}), minutes=-30)
    rows = client.get("/api/tenders").json()["items"]
    assert sorted(row["title"] for row in rows) == ["Perawatan atap", "Perawatan lift"]
    current = next(row for row in rows if row["title"] == "Perawatan lift")
    assert current["hps"] == 200
    detail = client.get(f"/api/tenders/{current['id']}").json()
    assert detail["check_count"] == 4
    assert [version["hps"] for version in detail["versions"]] == [200, None]
