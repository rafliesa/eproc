from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from app.scraping.table import DetailAccessRequired, parse_table

FIXTURES = Path(__file__).parent / "fixtures"
ORIGIN = "https://pengadaan.example.org"
LIST_URL = f"{ORIGIN}/daftar"
HEADER = "<tr><th>Kode Tender</th><th>Nama Paket</th></tr>"


def sample(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def sample_detail(url):
    details = {
        f"{ORIGIN}/tender/001": "detail-001.html",
        f"{ORIGIN}/tender/002": "detail-002.html",
    }
    return sample(details[url])


def no_request(url):
    pytest.fail(f"Unexpected detail request for {url}")


def test_u03_reads_both_packages_and_preserves_missing_hps():
    result = parse_table(sample("daftar.html"), LIST_URL, sample_detail)

    assert result.status == "complete"
    first, second = result.items
    assert first.code == "001"
    assert first.title == "Pengembangan portal layanan"
    assert first.organizer == "Universitas Contoh"
    assert first.category == "Jasa Lainnya"
    assert first.location == "Malang"
    assert first.method == "Tender"
    assert first.requirements == "Pengalaman pengembangan aplikasi"
    assert first.description == "Pembaruan layanan daring"
    assert first.hps == 81_500_000
    assert first.budget == 85_000_000
    assert first.currency == "IDR"
    assert first.official_url == f"{ORIGIN}/tender/001"
    assert first.evidence["hps"] == "Detail · Nilai HPS: Rp 81.500.000,00"
    assert second.title == "Penyediaan alat kebersihan"
    assert second.hps is None
    assert second.currency is None
    assert second.official_url == f"{ORIGIN}/tender/002"


def test_u05_preserves_conflicting_stages_and_separate_deadlines():
    first, second = parse_table(sample("daftar.html"), LIST_URL, sample_detail).items

    assert first.source_status == "Sedang Proses"
    assert first.detail_stage == "Tender Selesai"
    assert first.evidence["source_status"].startswith("Daftar ·")
    assert first.evidence["detail_stage"].startswith("Detail ·")
    assert first.registration_start == datetime(2026, 12, 16, 1, tzinfo=UTC)
    assert first.registration_end == datetime(2026, 12, 17, 3, tzinfo=UTC)
    assert type(first.offer_end) is date
    assert first.offer_end == date(2026, 12, 18)
    assert type(first.published_at) is date
    assert first.published_at == date(2026, 12, 15)
    assert second.registration_end == datetime(2026, 12, 15, 3, tzinfo=UTC)
    assert second.detail_stage == "Evaluasi Penawaran"


def test_u06_keeps_independent_portal_results_and_partial_rows():
    def unavailable_detail(url):
        if url.endswith("/002"):
            raise OSError("request failed_token=fake")
        return sample_detail(url)

    one = parse_table(sample("daftar.html"), LIST_URL, unavailable_detail)
    other_url = "https://vendor.example.net/daftar"
    other_html = (
        f"<table>{HEADER}"
        '<tr><td>XYZ</td><td><a href="/XYZ">Pengembangan portal layanan</a></td></tr>'
        "</table>"
    )
    two = parse_table(
        other_html, other_url, lambda _: "<dl><dt>Tahap</dt><dd>Pengumuman</dd></dl>"
    )
    failed = parse_table("<h1>Gangguan layanan</h1>", other_url, no_request)

    assert one.status == "partial"
    assert two.status == "complete"
    assert failed.status == "failed"
    assert failed.items == []
    assert one.items[0].title == two.items[0].title
    assert one.items[0].code != two.items[0].code
    assert one.items[0].official_url != two.items[0].official_url
    assert one.items[1].title == "Penyediaan alat kebersihan"
    assert one.items[1].detail_status == "unavailable"
    assert "fake" not in one.model_dump_json()


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ('<tr><td colspan="2">Tidak ada data</td></tr>', "complete"),
        ("", "failed"),
        ("<tr><td>Memuat data...</td></tr>", "failed"),
        ('<tr><td colspan="2">Daftar berubah</td></tr>', "failed"),
        ('<tr><td colspan="2" hidden>Tidak ada data</td></tr>', "failed"),
    ],
)
def test_empty_result_requires_explicit_confirmed_empty_table(rows, expected):
    result = parse_table(f"<table>{HEADER}{rows}</table>", LIST_URL, no_request)
    assert result.status == expected
    assert result.items == []


@pytest.mark.parametrize(
    "href",
    [
        "javascript:alert(0)",
        "//127.0.0.1/detail",
        "https://example.net/detail",
        "https://pengadaan.example.org:8443/detail",
        "http://pengadaan.example.org/detail",
        "/detail?%73ession_id=opaque",
        "/d&#10;etail",
        "#detail",
    ],
)
def test_only_calls_loader_with_valid_same_origin_urls(href):
    html = (
        f'<table>{HEADER}<tr><td>1</td><td><a href="{href}">Paket</a></td></tr></table>'
    )

    result = parse_table(html, LIST_URL, no_request)

    assert result.status == "partial"
    assert result.items[0].official_url == LIST_URL
    assert result.items[0].detail_status == "unavailable"
    assert href not in result.model_dump_json()


def test_accepts_same_origin_explicit_default_port():
    detail_url = "https://PENGADAAN.example.org:443/tender/001"
    html = f'<table>{HEADER}<tr><td>001</td><td><a href="{detail_url}">Paket</a></td></tr></table>'

    def load_detail(url):
        assert url == detail_url
        return sample("detail-001.html")

    assert parse_table(html, LIST_URL, load_detail).status == "complete"


def test_lists_access_required_without_discarding_public_packages():
    login_html = '<h1>Masuk sebagai penyedia</h1><form><input type="password"></form>'
    full = parse_table(login_html, LIST_URL, no_request)
    partial = parse_table(sample("daftar.html"), LIST_URL, lambda _: login_html)

    assert full.status == "access_required"
    assert full.items == []
    assert partial.status == "partial"
    assert [item.detail_status for item in partial.items] == [
        "access_required",
        "access_required",
    ]


def test_loader_can_signal_detail_access_required():
    def require_account(_url):
        raise DetailAccessRequired("fake private response")

    result = parse_table(sample("daftar.html"), LIST_URL, require_account)
    assert result.status == "partial"
    assert [item.detail_status for item in result.items] == [
        "access_required",
        "access_required",
    ]
    assert "fake private response" not in result.model_dump_json()


def test_malformed_values_are_distinguished_from_missing_values():
    detail_html = """
        <dl>
          <dt>Nilai HPS</dt><dd>Rp 1.000,05</dd>
          <dt>Batas Penawaran</dt><dd>31 Februari 2026</dd>
          <dt>Akhir Pendaftaran</dt><dd>16/12/2026 08:00</dd>
          <dt>Tanggal Pengumuman</dt><dd>2026-12-15T13:00:00+07:00</dd>
        </dl>
    """
    result = parse_table(sample("daftar.html"), LIST_URL, lambda _: detail_html)

    assert result.status == "partial"
    first = result.items[0]
    assert first.hps is None
    assert first.offer_end is None
    assert first.registration_end is None
    assert first.published_at == datetime(2026, 12, 15, 6, tzinfo=UTC)
    assert first.evidence["hps"] == "Detail · Nilai HPS: Rp 1.000,05"


def test_malformed_detail_keeps_the_valid_list_value_and_evidence():
    table = """
        <table>
          <tr><th>Kode Tender</th><th>Nama Paket</th><th>HPS</th></tr>
          <tr><td>001</td><td><a href="/detail">Paket</a></td><td>Rp 2.000</td></tr>
        </table>
    """
    detail = "<dl><dt>Kode</dt><dd>001</dd><dt>HPS</dt><dd>Rp 5.000,05</dd></dl>"

    result = parse_table(table, LIST_URL, lambda _: detail)

    assert result.status == "partial"
    assert result.items[0].hps == 2_000
    assert result.items[0].evidence["hps"] == "Daftar · HPS: Rp 2.000"
