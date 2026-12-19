from datetime import date

import pymupdf
import pytest

from app.scraping import discovery
from app.scraping.discovery import discover
from app.scraping.http_types import Document

ORIGIN = "https://portal.example.org"
HEADERS = "<tr><th>Kode Tender</th><th>Nama Paket</th></tr>"
EMPTY = '<tr><td colspan="2">Tidak ada data</td></tr>'


def html(body, path="/", status=200):
    url = path if path.startswith("https://") else f"{ORIGIN}{path}"
    return Document(url, body.encode(), "text/html; charset=utf-8", status)


def table(rows="", next_link=""):
    return f"<table>{HEADERS}{rows}</table>{next_link}"


def row(code):
    return f'<tr><td>{code}</td><td><a href="/paket/{code}">Paket {code}</a></td></tr>'


def detail(code, links=""):
    return (
        f"<dl><dt>Kode</dt><dd>{code}</dd><dt>Tahap</dt><dd>Pengumuman</dd></dl>{links}"
    )


def test_linked_procurement_cards_respect_base_and_drop_csrf():
    page = html(
        """<base href="/">
        <div class="modal"><form><input type="password"></form></div>
        <a href="main/index/paket_detil/?reqId=8"><strong>Pengadaan Kertas</strong> Tahun 2026</a>
        <a href="main/index/paket_detil/?reqId=8">Metode Pengadaan: Tender</a>
        <h2><a href="/lelang/kursi">Tender Pengadaan Kursi Kantor</a></h2>
        <a href="/announcement/detail/X?_token=private">Pengadaan Jasa Kebersihan</a>
        <a href="https://other.example/lelang/x">Pengadaan Jasa Lain</a>
        <a href="/pengumuman/detail/1">Pengumuman Tender Gagal Jasa IT</a>""",
        "/main/tender",
    )
    result = discover(
        page.url, lambda url: page if url == page.url else html(detail(url[-1]), url)
    )
    assert [(i.title, i.official_url) for i in result.items] == [
        ("Pengadaan Kertas", ORIGIN + "/main/index/paket_detil/?reqId=8"),
        ("Tender Pengadaan Kursi Kantor", ORIGIN + "/lelang/kursi"),
        ("Pengadaan Jasa Kebersihan", ORIGIN + "/announcement/detail/X"),
    ]


def test_procurement_table_with_action_link():
    page = html(
        "<table><tr><th>Nomor Pengadaan</th><th>Judul Pekerjaan</th><th>Aksi</th></tr>"
        '<tr><td>K</td><td>Jasa Desain</td><td><a href="#" data-url="/detail/8">Detail</a></td></tr></table>'
    )
    result = discover(
        page.url, lambda url: page if url == page.url else html(detail("K"), url)
    )
    assert [(i.code, i.official_url) for i in result.items] == [
        ("K", ORIGIN + "/detail/8")
    ]


def next_to(href):
    return f'<a rel="next" href="{href}">Halaman berikutnya</a>'


def pdf(path, message):
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((72, 72), message)
        return Document(ORIGIN + path, document.tobytes(), "application/pdf")


class Portal:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def __call__(self, url):
        self.calls.append(url)
        assert url.startswith(ORIGIN + "/")
        path = url.removeprefix(ORIGIN)
        if path not in self.responses:
            pytest.fail(f"Laman sampel tidak tersedia: {path}")
        response = self.responses[path]
        if isinstance(response, Exception):
            raise response
        if isinstance(response, Document):
            return response
        return html(response, path)


def test_u07_finds_two_page_list_and_enriches_required_documents():
    portal = Portal(
        {
            "/berita": '<article><h1>Berita</h1><a href="/daftar">Daftar Lelang</a></article>',
            "/daftar": table(row("1"), next_to("?page=2")),
            "/daftar?page=2": table(row("2")),
            "/paket/1": detail(
                "1",
                '<a href="dokumen/jadwal">Jadwal Tender</a>'
                '<a href="dokumen/kak.pdf">Kerangka Acuan Kerja</a>',
            ),
            "/paket/2": detail("2"),
            "/paket/dokumen/jadwal": (
                "<main><dl><dt>Batas Penawaran</dt><dd>18 Desember 2026</dd></dl></main>"
            ),
            "/paket/dokumen/kak.pdf": pdf(
                "/paket/dokumen/kak.pdf", "Lingkup pekerjaan"
            ),
        }
    )

    result = discover(f"{ORIGIN}/berita", portal)

    assert result.status == "complete"
    assert result.list_url == f"{ORIGIN}/daftar"
    assert result.resume_url is None
    assert result.pages == 2
    assert [item.code for item in result.items] == ["1", "2"]
    first = result.items[0]
    assert first.official_url == f"{ORIGIN}/paket/1"
    assert first.offer_end == date(2026, 12, 18)
    assert first.evidence["offer_end"].startswith("Jadwal ·")
    schedule, kak = first.links
    assert (schedule.kind, schedule.url) == (
        "schedule",
        f"{ORIGIN}/paket/dokumen/jadwal",
    )
    assert "18 Desember 2026" in schedule.text
    assert (kak.kind, kak.text) == ("kak", "Lingkup pekerjaan")
    assert portal.calls[:2] == [f"{ORIGIN}/berita", f"{ORIGIN}/daftar"]


def test_u07_reads_procurement_article_cards_and_excludes_awards_and_cancellations():
    portal = Portal(
        {
            "/category/procurment/": (
                "<h1>Pengadaan</h1>"
                '<article><h2><a href="/layanan">Penyedia jasa keamanan</a></h2></article>'
                '<article><h2><a href="/pemenang">Pengumuman Pemenang</a></h2></article>'
                '<article><h2><a href="/batal">Pembatalan Tender</a></h2></article>'
            ),
            "/layanan": (
                "<article><h1>Penyedia jasa keamanan</h1><p>Pengadaan jasa keamanan</p>"
                '<a href="/jadwal.pdf">Jadwal</a><a href="/lingkup.pdf">KAK</a>'
                '<a href="/lampiran">Lampiran lain</a></article>'
            ),
            "/jadwal.pdf": pdf("/jadwal.pdf", "Jadwal pengadaan"),
            "/lingkup.pdf": pdf("/lingkup.pdf", "Kualifikasi penyedia"),
        }
    )

    result = discover(f"{ORIGIN}/category/procurment/", portal)

    assert result.status == "complete"
    (item,) = result.items
    assert item.title == "Penyedia jasa keamanan"
    assert item.description == "Pengadaan jasa keamanan"
    assert item.official_url == f"{ORIGIN}/layanan"
    assert [(link.kind, link.text) for link in item.links] == [
        ("schedule", "Jadwal pengadaan"),
        ("kak", "Kualifikasi penyedia"),
        ("attachment", None),
    ]
    direct = discover(f"{ORIGIN}/layanan", portal)
    assert direct.status == "complete"
    assert len(direct.items[0].links) == 3


def test_u08_renders_delayed_table_before_confirming_empty():
    noscript = Portal({"/": f'<section aria-busy="true">{table(EMPTY)}</section>'})
    browser = Portal({"/": table(EMPTY)})

    result = discover(ORIGIN + "/", noscript, browser)

    assert noscript.calls == browser.calls == [ORIGIN + "/"]
    assert (result.status, result.pages, result.items) == ("complete", 1, [])


@pytest.mark.parametrize(
    "markup",
    [
        table(),
        "<h1>Berita kantor</h1>",
        table() + '<div hidden role="status">Tidak ada tender</div>',
    ],
)
def test_u08_unknown_empty_page_fails(markup):
    result = discover(ORIGIN + "/", Portal({"/": markup}))

    assert (result.status, result.pages, result.items) == ("failed", 0, [])


@pytest.mark.parametrize("repeat", ["/", "/?page=2"])
def test_u08_detects_same_url_and_same_packages_under_a_new_url(repeat):
    portal = Portal({"/": table(row("1"), next_to(repeat)), "/paket/1": detail("1")})
    portal.responses["/?page=2"] = portal.responses["/"]

    result = discover(ORIGIN + "/", portal)

    assert (result.status, result.pages, result.resume_url) == (
        "partial",
        1,
        ORIGIN + repeat,
    )
    assert [item.code for item in result.items] == ["1"]
    assert portal.calls.count(f"{ORIGIN}/paket/1") == 1
    assert len(portal.calls) == (2 if repeat == "/" else 3)


def test_retains_items_and_resumes_at_the_page_limit(monkeypatch):
    monkeypatch.setattr(discovery, "MAX_PAGES", 1)
    portal = Portal({"/": table(row("1"), next_to("/page/2")), "/paket/1": detail("1")})

    result = discover(ORIGIN + "/", portal)

    assert (result.status, result.pages, result.resume_url) == (
        "partial",
        1,
        f"{ORIGIN}/page/2",
    )


def test_locked_detail_keeps_public_items_and_a_locked_list_requires_access():
    login = '<h1>Masuk sebagai penyedia</h1><form><input type="password"></form>'
    portal = Portal(
        {
            "/": table(row("1") + row("2")),
            "/paket/1": detail("1"),
            "/paket/2": login,
            "/login": html(login, "/login", 401),
        }
    )

    partial = discover(ORIGIN + "/", portal)
    locked = discover(ORIGIN + "/login", portal)

    assert partial.status == "partial"
    assert [item.detail_status for item in partial.items] == [
        "available",
        "access_required",
    ]
    assert (locked.status, locked.items, locked.pages) == ("access_required", [], 0)


def test_u10_blocks_unsafe_source_and_every_off_origin_link():
    portal = Portal(
        {
            "/": table(row("1"), next_to("https://external.example/page/2")),
            "/paket/1": detail(
                "1",
                '<a href="https://external.example/kak.pdf">KAK</a>'
                '<a href="//127.0.0.1/jadwal.pdf">Jadwal</a>'
                '<a href="/kak?token=synthetic-secret">Kerangka Acuan Kerja</a>',
            ),
        }
    )

    invalid = discover("http://127.0.0.1/private", portal)
    result = discover(ORIGIN + "/", portal)

    assert invalid.status == "failed"
    assert result.status == "partial"
    assert result.items[0].links == []
    assert "synthetic-secret" not in result.model_dump_json()
    assert portal.calls == [ORIGIN + "/", f"{ORIGIN}/paket/1"]


def test_u10_discards_unsafe_final_destination_and_sanitizes_transport_errors():
    portal = Portal(
        {
            "/redirect": html(table(EMPTY), "https://127.0.0.1/internal"),
            "/": table(row("1"), next_to("/failed")),
            "/paket/1": detail("1"),
            "/failed": RuntimeError("authorization=synthetic-secret"),
        }
    )

    redirect = discover(f"{ORIGIN}/redirect", portal)
    partial = discover(ORIGIN + "/", portal)

    assert redirect.status == "failed"
    assert "127.0.0.1" not in redirect.model_dump_json()
    assert (partial.status, partial.resume_url) == ("partial", f"{ORIGIN}/failed")
    assert "synthetic-secret" not in partial.model_dump_json()


def test_phc_reuses_only_successful_ocr_for_identical_public_bytes(
    monkeypatch, tmp_path
):
    from app.scraping import discovery

    monkeypatch.setattr(discovery, "OCR_DATA", tmp_path)
    (tmp_path / "ind.traineddata").touch()
    answers = iter([None, "first", "changed"])
    monkeypatch.setattr(discovery, "_ocr_page", lambda *_: next(answers))
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        scan = page.get_pixmap().tobytes("jpeg")
        page.insert_text((30, 30), "new notice")
        updated = page.get_pixmap().tobytes("jpeg")
    assert discovery._phc_text(scan, 0) is None
    assert discovery._phc_text(scan, 0) == "first"
    assert discovery._phc_text(scan, 0) == "first"
    assert discovery._phc_text(updated, 0) == "changed"


def test_ocr_fallback_reads_only_image_pages_with_local_model(monkeypatch, tmp_path):
    from time import monotonic

    from app.scraping import discovery

    monkeypatch.setattr(discovery, "OCR_DATA", tmp_path, raising=False)
    with pymupdf.open() as pdf_doc:
        pdf_doc.new_page().insert_text((30, 30), "Native text")
        pdf_doc.new_page().draw_rect((30, 30, 60, 60))
        body = pdf_doc.tobytes()
    calls = []

    def ocr(page, **kw):
        calls.append(page.number)
        page.insert_text((30, 30), "Pengumuman Pengadaan Barang dan Jasa Tahun 2026")
        return page.get_textpage()

    monkeypatch.setattr(pymupdf.Page, "get_textpage_ocr", ocr)
    assert discovery._pdf_text(body, monotonic() + 5)[1] is False
    (tmp_path / "ind.traineddata").touch()
    text, complete = discovery._pdf_text(body, monotonic() + 5)
    assert complete and "Pengumuman" in text and "OCR" in text and calls == [1]


def test_corrupt_or_truncated_pdf_retains_link_and_reports_partial(monkeypatch):
    monkeypatch.setattr(discovery, "MAX_TEXT", 10)
    portal = Portal(
        {
            "/": table(row("1")),
            "/paket/1": detail(
                "1", '<a href="/kak.pdf">KAK</a><a href="/jadwal.pdf">Jadwal</a>'
            ),
            "/kak.pdf": pdf("/kak.pdf", "Lingkup pekerjaan"),
            "/jadwal.pdf": Document(
                f"{ORIGIN}/jadwal.pdf", b"%PDF-broken", "application/pdf"
            ),
        }
    )

    result = discover(ORIGIN + "/", portal)

    assert result.status == "partial"
    assert [(link.kind, link.text) for link in result.items[0].links] == [
        ("kak", "Lingkup pe"),
        ("schedule", None),
    ]
