"""Local end-to-end worker test. HTTP responses are injected below the crawler."""

from datetime import UTC, datetime, timedelta

from app.modules.jobs import enqueue_due, run_one
from app.scraping import runner
from app.scraping.http_types import Document, FetchError


def test_added_portal_picks_up_new_rows_and_changes_after_layout_update(
    database, client, monkeypatch
):
    home = "https://new-supplier.example.org/"
    pages = {
        home: '<a href="/opportunities">Open tenders</a>',
        home
        + "opportunities": "<table><tr><th>Tender ID</th><th>Tender title</th></tr>"
        '<tr><td>T1</td><td><a href="/a">Laptop</a></td></tr></table>',
        home + "a": "<dl><dt>Location</dt><dd>Jakarta</dd></dl>",
    }

    def fetch(url):
        return Document(url, pages[url].encode(), "text/html")

    monkeypatch.setattr(runner, "SafeFetcher", lambda url: fetch)
    monkeypatch.setattr(runner, "MIN_INTERVAL", 0)
    registered = client.post("/api/sources", json={"url": home})
    assert registered.status_code == 201
    assert (
        client.get("/api/sources").json()["items"][0]["coverage"]["status"] == "queued"
    )
    now = datetime.now(UTC)
    assert run_one(database, runner.check_portal, lambda: now)
    [first] = client.get("/api/tenders").json()["items"]
    assert first["location"] == "Jakarta"

    pages[home + "opportunities"] = (
        "<table><tr><th>Nama Paket</th><th>Kode Paket</th></tr>"
        '<tr><td><a href="/b">Printer</a></td><td>T2</td></tr>'
        '<tr><td><a href="/a">Laptop</a></td><td>T1</td></tr></table>'
    )
    pages[home + "a"] = "<dl><dt>Lokasi</dt><dd>Bandung</dd></dl>"
    pages[home + "b"] = "<dl><dt>Lokasi</dt><dd>Solo</dd></dl>"
    later = now + timedelta(hours=7)
    assert enqueue_due(database, later) == 1
    assert run_one(database, runner.check_portal, lambda: later)
    results = client.get("/api/tenders").json()["items"]
    assert len(results) == 2
    by_code = {item["code"]: item for item in results}
    assert by_code["T1"]["id"] == first["id"]
    assert by_code["T1"]["location"] == "Bandung"
    assert by_code["T2"]["location"] == "Solo"


def test_registered_news_url_becomes_searchable_and_survives_failure(
    database, client, monkeypatch
):
    origin = "https://portal.example.org"
    source = origin + "/berita"
    listing = origin + "/list"
    detail = origin + "/info"
    documents = {
        source: '<a href="/list">Daftar Lelang</a>',
        listing: """<table><tr><th>Kode Tender</th><th>Nama Paket</th></tr>
            <tr><td>K20</td><td><a href="/info">Papan nama</a></td></tr>
            </table>""",
        detail: """<dl><dt>Nilai HPS</dt><dd>Rp 3000000</dd></dl>
            <a href="/jadwal">Jadwal Tender</a>""",
        origin
        + "/jadwal": "<main><dl><dt>Batas Penawaran</dt><dd>18 Desember 2026</dd></dl></main>",
    }

    def fetch(url):
        if url not in documents:
            raise FetchError("unsafe_address")
        return Document(url, documents[url].encode(), "text/html")

    monkeypatch.setattr(runner, "SafeFetcher", lambda url: fetch)
    monkeypatch.setattr(runner, "MIN_INTERVAL", 0)
    registered = client.post("/api/sources", json={"url": source}).json()
    now = datetime.now(UTC)
    assert run_one(database, runner.check_portal, lambda: now)
    stored = client.get("/api/sources").json()["items"][0]
    assert stored["url"] == source
    assert stored["coverage"]["list_url"] == listing
    assert stored["coverage"]["status"] == "complete"
    assert stored["coverage"]["package_count"] == 1
    package = client.get(
        "/api/tenders", params={"source_id": registered["id"], "q": "papan"}
    ).json()["items"][0]
    assert package["official_url"] == detail
    assert package["hps"] == 3000000
    assert package["offer_end"] == "2026-12-18"
    assert package["links"][0]["kind"] == "schedule"
    documents.clear()
    later = now + timedelta(hours=7)
    assert enqueue_due(database, later) == 1
    assert run_one(database, runner.check_portal, lambda: later)
    retained = client.get("/api/tenders/" + package["id"]).json()
    assert retained["check_status"] == "failed"
    assert retained["hps"] == 3000000
    assert retained["check_count"] == 1
    assert (
        client.get("/api/sources").json()["items"][0]["coverage"]["last_success_at"]
        == stored["coverage"]["checked_at"]
    )
