import pytest

from app.scraping.discovery import discover
from app.scraping.http_types import Document, FetchError


def read(url, html, rendered=None):
    def fetch(target):
        if target != url:
            raise FetchError("missing")
        return Document(url, html.encode(), "text/html")

    def render(target):
        assert target == url
        return Document(url, rendered.encode(), "text/html")

    return discover(url, fetch, render if rendered else None)


def test_kbi_keeps_unzoned_times_as_evidence_and_does_not_guess_deadline():
    result = read(
        "https://www.ptkbi.com/pengadaan-barang-dan-jasa",
        """<table><tr><th>No</th><th>Title</th><th>Waktu Mulai</th><th>Waktu Selesai</th><th>Status</th><th>Action</th></tr>
    <tr><td>1</td><td>Pengadaan meja kantor</td><td>2026-12-11</td><td>2026-12-15 17:00</td><td>Close</td><!-- old action --><td></td></tr></table>""",
    )
    item = result.items[0]
    assert "2026-12-15 17:00" in item.description and not item.registration_end
    assert item.source_status == "Close"
    assert result.status == "complete"


def test_kbi_does_not_claim_complete_if_action_or_missing_date():
    for end, action in [("2026-12-15", "<button>Detail</button>"), ("", "")]:
        r = read(
            "https://www.ptkbi.com/pengadaan-barang-dan-jasa",
            f"""<table><tr><th>No</th><th>Title</th><th>Waktu Mulai</th><th>Waktu Selesai</th><th>Status</th><th>Action</th></tr>
        <tr><td>1</td><td>Pengadaan meja kantor</td><td>2026-12-11</td><td>{end}</td><td>Close</td><td>{action}</td></tr></table>""",
        )
        assert r.status == "partial"


def test_unair_keeps_distinct_contracts_with_identical_titles():
    rows = "".join(
        f"<tr><td>{i}</td><td>Pengadaan meja kantor</td><td>{i}.000</td><td>Tahun Anggaran : 2026<br>Unit : Kantor A<br>Metode : Seleksi<br>Nama Pemenang : PT {i}<br>Status : Selesai</td></tr>"
        for i in (1, 2)
    )
    result = read(
        "https://apis.unair.ac.id/det-pengadaan",
        f"<table><tr><th>No</th><th>Nama Pengadaan</th><th>Harga Kontrak</th><th>Keterangan</th></tr>{rows}</table>",
    )
    assert len(result.items) == 2 and result.status == "complete"
    assert "Harga Kontrak: 1.000" in result.items[0].description


def test_pulomas_omits_asset_sales_and_scam_alerts():
    result = read(
        "https://eproc.pulomasjaya.co.id/pengumuman",
        """<a href="/pengumuman/detail/1">INFO LELANG PENJUALAN ASET</a>
    <a href="/pengumuman/detail/2">Waspada adanya penipuan mengatasnamakan panitia tender</a>
    <a href="/pengumuman/detail/3">Tender pembelian barang</a>""",
    )
    assert [i.title for i in result.items] == ["Tender pembelian barang"]


def test_pulomas_reads_outcome_from_the_actual_detail_heading():
    url = "https://eproc.pulomasjaya.co.id/pengumuman"
    page = '<a href="/pengumuman/detail/85">Pengumuman Tender Jasa Kebersihan</a>'
    detail = '<div class="panel-body"><h3>PENGUMUMAN PEMENANG TENDER JASA KEBERSIHAN</h3><p>Telah selesai.</p></div>'
    result = discover(
        url,
        lambda target: Document(
            target, (page if target == url else detail).encode(), "text/html"
        ),
    )
    assert result.items[0].detail_stage == "PENGUMUMAN PEMENANG TENDER JASA KEBERSIHAN"
    assert result.items[0].description == "Telah selesai."


def test_large_list_rotates_detail_requests_without_reordering_results(monkeypatch):
    from app.scraping import table

    monkeypatch.setattr(table, "time", lambda: 6 * 3600, raising=False)
    html = (
        "<table><tr><th>Kode</th><th>Nama Paket</th></tr>"
        + "".join(
            f'<tr><td>{i}</td><td><a href="/detail/{i}">Paket {i}</a></td></tr>'
            for i in range(100)
        )
        + "</table>"
    )
    calls = []

    def load(url):
        calls.append(url.split("/")[-1])
        return "<dl><dt>Lokasi</dt><dd>Padang</dd></dl>"

    result = table.parse_table(html, "https://siepbj.unp.ac.id/site/home", load)
    assert calls[:21] == [*map(str, range(20)), "40"]
    assert [i.title for i in result.items] == [f"Paket {i}" for i in range(100)]


def test_um_rows_keep_their_start_date_and_stored_details(monkeypatch):
    from app.modules.tender_links import tender_key
    from app.scraping import table

    home = "https://dpt.um.ac.id/"
    monkeypatch.setattr(table, "time", lambda: 0)
    visits = []

    def fetch(url):
        if url != home:
            visits.append(url)
            html = "<dl><dt>Nama Paket</dt><dd>Judul lain</dd><dt>Lokasi</dt><dd>Malang</dd></dl>"
            return Document(url, html.encode(), "text/html")
        rows = "".join(
            f"<tr><td>2026-08-{n:02}</td><td>Pengadaan Server</td><td>Rp9.000.000</td><td>Selesai</td>"
            f'<td><a href="{home}download_pengumuman/eyJpdiI6{len(visits)}x{n}">Pengumuman</a></td></tr>'
            for n in range(1, 21)
        )
        head = "<tr><td>Mulai</td><td>Nama Paket</td><td>Nilai HPS</td><td>Status</td><td>Aksi</td></tr>"
        return Document(url, f"<table>{head}{rows}</table>".encode(), "text/html")

    first = discover(home, fetch)
    assert len(visits) == 20
    assert {item.title for item in first.items} == {"Pengadaan Server"}
    marks = [item.evidence["contract"] for item in first.items]
    assert marks == [f"Mulai 2026-08-{n:02}" for n in range(1, 21)]
    known = {
        tender_key(
            item.official_url, item.title, item.evidence["contract"]
        ): "available"
        for item in first.items
    }
    assert len(known) == 20
    visits.append("later visit")
    discover(home, fetch, known=known)
    assert 5 <= len(visits) - 21 < 12


def test_embassy_includes_sam_review_notices_only_on_official_host():
    result = read(
        "https://id.usembassy.gov/",
        '<a href="https://sam.gov/opp/123/review">RFQ PR12345678 Cars</a>'
        '<a href="https://sam.gov.example.org/opp/123/review">RFQ PR99999999 Cars</a>',
    )
    assert [item.code for item in result.items] == ["PR12345678"]
    assert result.status == "partial"


def test_uns_last_registration_date_is_read():
    home = "https://quotation.integrasi.uns.ac.id/"
    html = f"""<table><tr><th>No</th><th>Nama Paket</th><th>HPS</th><th>Terakhir Pendaftaran</th><th>Status</th></tr>
    <tr><td>1</td><td><a href="{home}riwayat/list/eyJpdiI6abc">Pengadaan Aset</a></td><td>953.900.000</td><td>15 Okt 2026</td><td>Proses</td></tr></table>"""
    result = discover(home, lambda url: Document(url, html.encode(), "text/html"))
    assert str(result.items[0].registration_end) == "2026-10-15"


def test_stored_details_are_skipped_until_their_refresh_turn(monkeypatch):
    from app.scraping import table

    monkeypatch.setattr(table, "time", lambda: 6 * 3600)
    home = "https://siepbj.unp.ac.id/site/home"
    html = (
        "<table><tr><th>Kode</th><th>Nama Paket</th></tr>"
        + "".join(
            f'<tr><td>{i}</td><td><a href="/detail/{i}">Paket {i}</a></td></tr>'
            for i in range(40)
        )
        + "</table>"
    )
    calls = []

    def fetch(url):
        if url == home:
            return Document(url, html.encode(), "text/html")
        calls.append(int(url.split("/")[-1]))
        return Document(url, b"<dl><dt>Lokasi</dt><dd>Padang</dd></dl>", "text/html")

    known = {f"https://siepbj.unp.ac.id/detail/{i}": "available" for i in range(30)}
    result = discover(home, fetch, known=known)
    assert calls[:10] == [0, 1, 2, 3, 4, *range(30, 35)]
    assert any(5 <= index < 30 for index in calls[10:13])
    assert [index for index in calls if index >= 30] == list(range(30, 40))
    assert [item.title for item in result.items] == [f"Paket {i}" for i in range(40)]
    assert result.status == "complete"

    known["https://siepbj.unp.ac.id/detail/7"] = "access_required"
    monkeypatch.setattr(table, "REFRESH_CYCLES", 10**9)
    result = discover(home, fetch, known=known)
    assert result.status == "partial"
    assert result.items[7].detail_status == "access_required"


def test_detail_update_is_seen_even_with_a_large_unread_backlog(monkeypatch):
    from zlib import crc32

    from app.scraping import table

    home = "https://tenders.example.org/"
    updated = home + "detail/85"
    cycle = crc32(updated.encode()) % table.REFRESH_CYCLES
    monkeypatch.setattr(table, "time", lambda: cycle * table.CYCLE_SECONDS)
    rows = "".join(
        f'<tr><td>{n}</td><td><a href="/detail/{n}">Paket {n}</a></td></tr>'
        for n in range(100)
    )
    html = f"<table><tr><th>Kode</th><th>Nama Paket</th></tr>{rows}</table>"
    remaining = 11

    def load(url):
        nonlocal remaining
        remaining -= 1
        if remaining < 0:
            raise FetchError("request_limit")
        location = "Bandung" if url == updated else "Jakarta"
        return f"<dl><dt>Lokasi</dt><dd>{location}</dd></dl>"

    result = table.parse_table(
        html, home, load, lambda urls: table.plan_details(urls, {updated: "available"})
    )
    assert len(result.items) == 100 and result.status == "partial"
    assert result.items[85].location == "Bandung"


def test_pal_jaya_disregards_old_controls_only_after_all_rows_match():
    url = "https://eproc.paljaya.com/main/index/tender"

    def check(total):
        html = f'<a href="/main/index/paket_detil/?eid=1">Pengadaan komputer</a><a href="javascript:void(0);">›</a>Menampilkan 1 ke 1 dari {total}'
        return discover(
            url,
            lambda target: Document(
                target,
                (
                    html
                    if target == url
                    else "<dl><dt>Lokasi</dt><dd>Jakarta</dd></dl>"
                ).encode(),
                "text/html",
            ),
        )

    assert check(1).status == "complete"
    assert check(2).status == "partial"


def test_pelni_reads_public_overview_only_and_keeps_tax_note():
    url = "https://procurement.pelni.co.id/welcome/lelang"
    page = """<table><tr><th>Nomor Pengadaan</th><th>Judul Pekerjaan</th><th>Aksi</th></tr>
    <tr><td>A1</td><td>Server</td><td><button data-url="/welcome/lelang_login">Daftar</button>
    <button data-url="/welcome/lelang_overview/abc">Lihat</button></td></tr></table>"""
    detail = """<table><tr><td>Deskripsi Pekerjaan</td><td>Pasang server</td></tr>
    <tr><td>HPS</td><td>249.750.000,- (sudah termasuk PPN)</td></tr></table>"""

    def fetch(target):
        assert target in (url, url + "_overview/abc")
        return Document(
            target, (page if target == url else detail).encode(), "text/html"
        )

    item = discover(url, fetch).items[0]
    assert item.description == "Pasang server" and item.hps == 249750000
    assert "termasuk PPN" in item.evidence["hps"]


def test_unair_inline_detail_keeps_hps_separate_from_contract():
    result = read(
        "https://apis.unair.ac.id/det-pengadaan",
        """<table><tr><th>Nama Pengadaan</th><th>Harga Kontrak</th><th>Keterangan</th></tr>
    <tr><td>Pengadaan meja kantor</td><td>10.000</td><td>Unit : Direktorat A<br>Metode : Seleksi<br>HPS : 15.000<br>Status : Selesai</td></tr></table>""",
    )
    i = result.items[0]
    assert (i.organizer, i.method, i.hps, i.source_status) == (
        "Direktorat A",
        "Seleksi",
        15000,
        "Selesai",
    )


def test_ui_preserves_card_fields_when_detail_temporarily_unavailable():
    result = read(
        "https://eproc.ui.ac.id/main/index/tender",
        """<a href="/main/index/paket_detil/?eid=2"><small>No. Paket: UI/2</small><strong>Perawatan gedung kampus</strong><small>Harga Perkiraan Sendiri IDR 444.275.780</small><small>Metode Pengadaan: Tender Cepat</small><small>Lokasi Pekerjaan: Depok</small></a>""",
    )
    item = result.items[0]
    assert (item.code, item.hps, item.method, item.location) == (
        "UI/2",
        444275780,
        "Tender Cepat",
        "Depok",
    )
    assert result.status == "partial"


def test_ungm_page_heading_is_not_a_procurement_notice():
    result = read(
        "https://www.ungm.org/Public/Notice",
        "<main><h1>Procurement opportunities</h1><p>Search the opportunities published by participating organizations on this global procurement portal.</p></main>",
    )
    assert not result.items and result.status == "failed"


def test_carousel_is_not_pagination_and_insecure_next_uses_same_host_tls():
    from app.scraping.discovery import _document, _next_link

    page = _document(
        '<div class="carousel"><a class="carousel-control" href="#slides">Next</a></div><a href="http://example.org/?page=2" rel="next">Next</a>'
    )
    assert _next_link(page, "https://example.org/") == (
        True,
        "https://example.org/?page=2",
    )


def test_ui_public_schedule_with_optional_modal_uses_explicit_timezone():
    url = "https://eproc.ui.ac.id/main/index/tender"
    page = '<a href="/main/index/paket_detil/?eid=14">Pengadaan Kertas</a>'
    detail = """<div class="modal"><form><input type="password"></form></div>
        <table><tr><td>Pendaftaran dan Download Dokumen Pengadaan</td>
        <td>17 Desember 2026, 08:00 WIB s.d 22 Desember 2026, 10:00 WIB</td></tr></table>"""
    result = discover(
        url,
        lambda target: Document(
            target, (page if target == url else detail).encode(), "text/html"
        ),
    )
    assert result.items[0].registration_end.isoformat() == "2026-12-22T03:00:00+00:00"


def test_indented_details_and_separate_colon_and_inline_labels():
    url = "https://example.org/"
    page = """<table><tr><th>Kode</th><th>Nama Paket</th></tr>
    <tr><td>K-1</td><td><a href="/item">Printer</a></td></tr></table>"""
    detail = """<table><tr><th>Jenis Pekerjaan :</th>\n <td>Barang</td></tr>
    <tr><td>Lingkup Pekerjaan</td> <td>:</td> <td>Pemasangan printer</td></tr>
    <tr><td><small>Metode Pengadaan</small> <br>Seleksi</td></tr></table>
    <div class="form-group"><label>Unit Kerja</label> <div>Kantor Pusat</div></div>"""
    result = discover(
        url,
        lambda target: Document(
            target, (page if target == url else detail).encode(), "text/html"
        ),
    )
    item = result.items[0]
    assert (item.category, item.description, item.method, item.organizer) == (
        "Barang",
        "Pemasangan printer",
        "Seleksi",
        "Kantor Pusat",
    )


def test_bank_jatim_auction_paths_exclude_vehicle_sales():
    result = read(
        "https://www.bankjatim.co.id/id/informasi/lelang-pengadaan",
        '<a href="/id/informasi/lelang-pengadaan/gedung">Pemborongan Renovasi Gedung</a>'
        '<a href="/id/informasi/lelang-pengadaan/mobil">Pengumuman Lelang Bekas Kendaraan Dinas</a>',
    )
    assert [item.title for item in result.items] == ["Pemborongan Renovasi Gedung"]


def test_gateway_challenge_is_not_treated_as_a_listing_or_sent_to_ai():
    result = read(
        "https://example.org/",
        '<script src="/_Incapsula_Resource?x=1"></script><body></body>',
    )
    assert result.status == "access_required"
    assert result.sample is None


def test_ut_reports_empty_only_when_the_final_table_is_empty():
    result = read(
        "https://promiseterbuka.ut.ac.id/pengumuman",
        "<main>Pengumuman</main>",
        '<table><tr><td colspan="5">Tidak ada data Belum ada data yang tersedia untuk ditampilkan saat ini</td></tr></table>',
    )
    assert result.status == "complete"
    assert not result.items


def test_ut_empty_state_requires_final_render():
    result = read(
        "https://promiseterbuka.ut.ac.id/pengumuman",
        "<div>Pengumuman</div>",
        "<main>Pengumuman Cari Tidak ada data yang tersedia untuk ditampilkan saat ini</main>",
    )
    assert result.status == "complete"
    assert not result.items


def test_ancol_renders_header_and_rows_in_separate_tables():
    result = read(
        "https://eproc.ancol.com/eProc/tenderannouncement",
        "<table><tr><th>No. Rfq</th><th>Subyek Pekerjaan</th></tr></table>"
        '<table id="tbToDo"><tr><td>RFQ-1</td><td>Jasa Cetak</td></tr></table>',
    )
    assert [item.code for item in result.items] == ["RFQ-1"]


def test_procurement_category_uses_card_title_and_filters_failed_tender():
    result = read(
        "https://tamanmini.com/category/procurment/",
        '<h2 class="wpex-card-title"><a href="/a">Jasa Keamanan</a></h2>'
        '<h2 class="wpex-card-title"><a href="/b">Tender Gagal</a></h2>',
    )
    assert [item.title for item in result.items] == ["Jasa Keamanan"]


def test_unj_account_code_is_not_a_unique_tender_identifier():
    result = read(
        "https://epbj-sinanda.unj.ac.id/paket",
        "<table><tr><th>Kode</th><th>Nama Paket</th></tr>"
        '<tr><td>4481.DBA</td><td><a href="/detail-paket/1">Buku</a></td></tr>'
        '<tr><td>4481.DBA</td><td><a href="/detail-paket/2">Lampu</a></td></tr></table>',
    )
    assert [item.title for item in result.items] == ["Buku", "Lampu"]


def test_lrt_dynamic_card_is_read_before_following_menu():
    result = read(
        "https://eproc.lrtjakarta.co.id/procurement",
        '<a href="/other">Pengadaan</a>',
        '<div role="status">Loading...</div><a href="/procurement/detail-procurement/abc">Tahap 1<p class="card-text">Pengadaan Lift Stasiun</p></a>',
    )
    assert [item.title for item in result.items] == ["Pengadaan Lift Stasiun"]


def test_dynamic_table_takes_priority_over_navigation_and_skips_cloned_header():
    header = "<tr><th>Kode RUP</th><th>Nama Paket</th><th>Status</th></tr>"
    result = read(
        "https://example.org/",
        '<a href="/other">Pengadaan</a><table>' + header + "</table>",
        "<table>"
        + header
        + header
        + "<tr><td>R-1</td><td>Printer</td><td>Aktif</td></tr></table>",
    )
    assert [item.code for item in result.items] == ["R-1"]


@pytest.mark.parametrize(
    ("host", "markup", "count"),
    [
        (
            "www.ptsmi.co.id",
            '<div class="list-box"><div class="mid"><p class="poppin">Jasa Survei</p><a class="link" href="/survei">Baca</a></div></div>',
            1,
        ),
        (
            "phc.co.id",
            '<a href="/news-room/procurement/p01">Pengadaan Alat Kesehatan</a>',
            1,
        ),
        (
            "smart.gep.com",
            '<a href="//smart.gep.com//Sourcing/Rfx?dd=1">Pekerjaan Pipa</a>',
            1,
        ),
        (
            "id.usembassy.gov",
            '<a href="https://sam.gov/workspace/contract/opp/1/view">RFQ PR12345678 Cars (O=12/01/2026 C=12/20/2026)</a>',
            1,
        ),
        (
            "www.ptkbi.com",
            "<table><tr><th>Title</th><th>Waktu Mulai</th><th>Status</th></tr><tr><td>Laptop Baru</td><td>2026-12-12</td><td>Close</td></tr><tr><td>Printer Baru</td><td>2026-12-12</td><td>Close</td></tr></table>",
            2,
        ),
    ],
)
def test_special_list_formats(host, markup, count):
    result = read("https://" + host + "/", markup)
    assert result.status == "partial"
    assert len(result.items) == count
    assert all(
        item.official_url.startswith("https://" + host + "/") for item in result.items
    )
