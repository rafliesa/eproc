from app.scraping import runner
from app.scraping.http_types import Document, FetchError

SOURCE = "http://example.org/news"
LIST = "https://example.org/tenders"
HTML = b"""<table><thead><tr><th>Kode Tender</th><th>Nama Paket</th></tr></thead>
<tbody><tr><td>ABC</td><td><a href="/details">Pengadaan neon</a></td></tr></tbody></table>"""


def test_effective_list_after_tls_upgrade(monkeypatch):
    calls = []

    def fetch(url):
        calls.append(url)
        if url == SOURCE:
            return Document(LIST, HTML, "text/html")
        if url == "https://example.org/details":
            return Document(
                url,
                b"<table><tr><th>Nilai HPS</th><td>Rp 500000</td></tr></table>",
                "text/html",
            )
        raise AssertionError(url)

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: fetch)
    monkeypatch.setattr(runner, "MIN_INTERVAL", 0)
    result = runner.check_portal(SOURCE)
    assert calls == [SOURCE, "https://example.org/details"]
    assert result.status == "complete"
    assert result.list_url == LIST
    assert result.items[0].hps == 500_000


def test_no_raw_network_diagnostic_or_retry_outside_budget(monkeypatch):
    def reject(url):
        raise FetchError("details that should stay internal")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: reject)
    result = runner.check_portal(SOURCE)
    assert result.status == "failed"
    assert "internal" not in result.reason
    monkeypatch.setattr(runner, "MAX_REQUESTS", 0)
    monkeypatch.setattr(runner, "SafeFetcher", lambda _: lambda _url: 1 / 0)
    assert runner.check_portal(SOURCE).status == "failed"
