import pytest

from app.scraping import runner
from app.scraping.http_types import Document, FetchError

SOURCE = "http://example.org/news"
LIST = "https://example.org/tenders"
HTML = b"""<table><thead><tr><th>Kode Tender</th><th>Nama Paket</th></tr></thead>
<tbody><tr><td>ABC</td><td><a href="/details">Pengadaan neon</a></td></tr></tbody></table>"""


def test_ungm_requests_extra_rows_to_detect_truncated_results(monkeypatch):
    import json

    class Public:
        def check_resource(self, method, url):
            pass

        def resource(self, method, url, body, headers):
            query = json.loads(body)
            assert query["PageSize"] == 15 and not query["Countries"]
            start = query["PageIndex"] * 15
            html = "".join(
                f'<div class="notice-table" data-noticeid="{i}"></div>'
                for i in range(start, start + 15)
            )
            return Document(url, html.encode(), "text/html")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: Public())
    session = runner.CrawlSession("https://www.ungm.org/Public/Notice")
    result = session.resource(
        "POST",
        "https://www.ungm.org/Public/Notice/Search",
        b'{"PageIndex":0,"PageSize":15,"Countries":[]}',
        {},
    )
    assert result.text.count("data-noticeid") == 30


def test_iom_fallback_uses_new_session_and_filters_country_and_agency(monkeypatch):
    import json

    from app.scraping import feeds

    calls = []

    class Public:
        def __init__(self, url):
            calls.append(url)

        def __call__(self, url):
            return Document(url, b"", "text/html", 403 if url == feeds.IOM else 200)

        def check_resource(self, *args):
            pass

        def resource(self, method, url, body, headers):
            q = json.loads(body)
            assert q["Countries"] == [2387] and q["Agencies"] == [2795]
            html = "".join(
                f'<div class="notice-table" data-noticeid="{n}"><div class="tableCell resultTitle"><a href="/Public/Notice/{n}"><span class="ungm-title">Medical supplies</span></a></div><div class="tableCell deadline">04-Nov-2026 18:00 (GMT 7.00)</div><div class="tableCell">20-Oct-2026</div><div class="tableCell resultAgency">{agency}</div><div class="tableCell">RFQ</div><div class="tableCell">1234</div><div class="tableCell">{country}</div></div>'
                for n, agency, country in [
                    (11, "IOM", "Indonesia"),
                    (12, "IOM", "Uganda"),
                    (13, "WHO", "Indonesia"),
                ]
            )
            return Document(url, b"" if q["IsActive"] else html.encode(), "text/html")

    def render(url, fetch, resource):
        return resource(
            "POST",
            "https://www.ungm.org/Public/Notice/Search",
            b'{"Agencies":[2795],"PageIndex":0,"PageSize":15,"IsActive":true}',
            {},
        )

    monkeypatch.setattr(runner, "SafeFetcher", Public)
    monkeypatch.setattr(runner, "render_page", render)
    result = runner.check_portal(feeds.IOM)
    assert calls == [feeds.IOM, feeds.IOM_UNGM]
    assert result.status == "partial" and len(result.items) == 1
    assert result.items[0].source_status == "Closed" and result.items[
        0
    ].official_url.endswith("/11")


def bi_page(first, last, total):
    rows = "".join(
        f'<tr><td>15 Des 2026</td><td><a href="/id/layanan/lelang-jasa-barang/announcement/Pages/{n}.aspx">Pengadaan {n}</a></td>'
        "<td>23 Des 2026</td><td>Open</td><td>9</td></tr>"
        for n in range(first, last + 1)
    )
    return f"""<form action="./default.aspx"><input type="hidden" name="__VIEWSTATE" value="v{first}">
    <input type="hidden" name="__EVENTTARGET" value=""><input type="submit" name="cari" value="Cari">
    <select name="a$ctl00$ddlPageSize"><option value="10" selected>10</option><option value="100">100</option></select>
    <table><tr><th>Tanggal Pengumuman</th><th>Nama Perkerjaan</th><th>Batas Akhir Pendaftaran</th><th>Status</th><th>Hits</th></tr>{rows}</table>
    <div class="paging-info"><p>Menampilkan {first}–{last} dari {total} data</p></div>
    <span class="pagination"><input type="image" class="next" name="a$ctl00$DataPagerListViewArticle$ctl02$ctl00"></span></form>"""


def test_bi_follows_public_postbacks_until_every_row_is_listed():
    from urllib.parse import parse_qs

    from app.scraping import feeds

    sent = []

    def resource(method, url, body, headers):
        assert method == "POST" and url == feeds.BI
        form = parse_qs(body.decode(), keep_blank_values=True)
        assert "cari" not in form
        assert form["a$ctl00$ddlPageSize"] == ["100"]
        sent.append((form["__VIEWSTATE"][0], form["__EVENTTARGET"][0]))
        if len(sent) == 1:
            return Document(url, bi_page(1, 100, 130).encode(), "text/html")
        assert "a$ctl00$DataPagerListViewArticle$ctl02$ctl00.x" in form
        return Document(url, bi_page(101, 130, 130).encode(), "text/html")

    initial = Document(feeds.BI, bi_page(1, 10, 130).encode(), "text/html")
    page = feeds.expand_bi(initial, resource)
    assert sent == [("v1", "a$ctl00$ddlPageSize"), ("v1", "")]
    detail = b"<dl><dt>Lokasi</dt><dd>Jakarta</dd></dl>"
    result = runner.discover(
        feeds.BI,
        lambda url: page if url == feeds.BI else Document(url, detail, "text/html"),
    )
    assert len(result.items) == 130 and result.status == "complete"
    assert str(result.items[0].registration_end) == "2026-12-23"


def test_bi_keeps_a_partial_list_when_a_later_page_fails():
    from app.scraping import feeds

    replies = iter([bi_page(1, 100, 130)])

    def resource(method, url, body, headers):
        if reply := next(replies, None):
            return Document(url, reply.encode(), "text/html")
        raise FetchError("fetch_timeout")

    initial = Document(feeds.BI, bi_page(1, 10, 130).encode(), "text/html")
    page = feeds.expand_bi(initial, resource)
    detail = b"<dl><dt>Lokasi</dt><dd>Jakarta</dd></dl>"
    result = runner.discover(
        feeds.BI,
        lambda url: page if url == feeds.BI else Document(url, detail, "text/html"),
    )
    assert len(result.items) == 100 and result.status == "partial"


def test_civd_reads_every_public_page_and_does_not_guess_a_deadline():
    from app.scraping import feeds

    def card(n):
        return f"""<div class="card-body"><h5 class="card-title">CS{n} : Jasa Katering</h5>
        <small class="card-subtitle"><span>Undangan Prakualifikasi</span> Tayang hingga 22 Des 2026, Oleh <strong><i>PT MEDCO</i></strong></small>
        <p class="card-text">Jasa katering {n}<p class="tipe"><span><b>Golongan Usaha</b>: Besar</span>
        <span><b>Jenis Pengadaan </b>: Jasa</span><span class="field"><b>Bidang Usaha </b>: KATERING (KBLI 2025);</span></p>
        <a class="download-btn" data-name="Undangan {n}.pdf" data-file-id="x">Attachment</a></p></div>"""

    calls = []

    def resource(method, url, body, headers):
        calls.append((method, url, body))
        if method == "POST" and b"type=3" in body:
            return Document(url, card(99).encode(), "text/html")
        second = "d-1789-p=2" in url
        pager = (
            '<div class="pagebanner">8 items was found, displays 1 to 6 data.</div>'
            '<a title="Next" href="https://civd.skkmigas.go.id/ajax/search/tnd.jwebs?type=1&amp;keyword=&amp;d-1789-p=2">2</a>'
        )
        rows = range(7, 9) if second else range(1, 7)
        html = "".join(map(card, rows)) + ("" if second else pager)
        return Document(url, html.encode(), "text/html")

    result = feeds.civd_announcements(resource)
    assert [item.title for item in result.items][:2] == [
        "CS1 : Jasa Katering",
        "CS2 : Jasa Katering",
    ]
    assert len(result.items) == 9 and result.pages == 3
    item = result.items[0]
    assert (item.organizer, item.category) == ("PT MEDCO", "Jasa")
    assert item.requirements == "Golongan usaha Besar. KATERING (KBLI 2025);"
    assert "Tayang hingga 22 Des 2026" in item.description
    assert "Undangan 1.pdf" in item.description
    assert item.registration_end is None
    assert result.status == "partial" and "lampiran" in result.reason.casefold()


def test_ut_rejected_api_prevents_false_empty(monkeypatch):
    class Public:
        def check_resource(self, method, url):
            pass

        def resource(self, method, url, *args):
            return Document(
                url,
                b"<title>Request Rejected</title>The requested URL was rejected.",
                "text/html",
            )

        def __call__(self, url):
            return Document(url, b"<main>Pengumuman</main>", "text/html")

    def render(url, fetch, resource):
        resource("GET", "https://promiseterbuka.ut.ac.id/api/sidapet", None, {})
        return Document(
            url,
            b"<table><tr><td>Belum ada data yang tersedia untuk ditampilkan saat ini</td></tr></table>",
            "text/html",
        )

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: Public())
    monkeypatch.setattr(runner, "render_page", render)
    assert (
        runner.check_portal("https://promiseterbuka.ut.ac.id/pengumuman").status
        == "access_required"
    )


def test_lamong_pager_accepts_hyphenated_container():
    from app.scraping import feeds

    url = "https://eproc.lamongenergi.co.id/"
    pager = b"""<a onclick="$.post('paket_json/home/', {'page':14,'content':'area-paket-lelang','show':14,'array_serialized':'a:1:{}'}, function(data){})">&rsaquo;</a>"""

    def resource(method, target, body, headers):
        assert target == url + "paket_json/home/"
        return Document(
            target,
            b'<a href="app/index/paket_lelang_detil/?eid=3">Halaman 2</a>',
            "text/html",
        )

    assert (
        "Halaman 2"
        in feeds.expand_cards(Document(url, pager, "text/html"), resource).text
    )


def test_ui_pager_reaches_sixth_fragment():
    from urllib.parse import parse_qs

    from app.scraping import feeds

    url = "https://eproc.ui.ac.id/main/index/tender"

    def fragment(offset):
        link = f'<a href="main/index/paket_detil/?eid={offset}">Paket {offset}</a>'
        if offset < 25:
            link += f"""<a onclick="$.post('paket_json/tender/', {{'page': {offset + 5}, 'content':'tbodyPaketLelang','show':5,'array_serialized':'abc'}}, function(){{}})">&rsaquo;</a>"""
        return Document(url, link.encode(), "text/html")

    doc = feeds.expand_cards(
        fragment(0), lambda m, u, b, h: fragment(int(parse_qs(b)[b"page"][0]))
    )
    assert "Paket 25" in doc.text


def test_ui_pager_uses_only_known_public_post_and_stops_on_repeat():
    from app.scraping import feeds

    url = "https://eproc.ui.ac.id/main/index/tender"
    pager = b"""<a href="javascript:void(0);" onclick="$.post('paket_json/tender/', {'page' : 5, 'content' : 'tbodyPaketLelang', 'show' : 5, 'array_serialized' : 'a:1:{}' }, function(data){})">&rsaquo;</a>"""

    offsets = []

    def resource(method, target, body, headers):
        from urllib.parse import parse_qs

        offset = parse_qs(body)[b"page"][0]
        offsets.append(offset)
        assert (
            method == "POST"
            and target.rstrip("/") == "https://eproc.ui.ac.id/paket_json/tender"
        )
        return Document(
            target,
            b'<a href="main/index/paket_detil/?eid=3">Pengadaan kedua</a>'
            + pager.replace(b"tender/", b"tender").replace(
                b"'page' : 5", b"'page' : 10"
            ),
            "text/html",
        )

    doc = feeds.expand_cards(
        Document(url, b"<main>Daftar</main>" + pager, "text/html"), resource
    )
    assert doc.text.count("Pengadaan kedua") == 1
    assert offsets == [b"5", b"10"]


def test_next_chunk_retries_only_transient_same_origin_get(monkeypatch):
    class Public:
        def check_resource(self, method, url):
            pass

        def resource(self, *args):
            raise FetchError("network_failed")

        def __call__(self, url):
            return Document(url, b"loaded", "application/javascript")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: Public())
    session = runner.CrawlSession(LIST)
    doc = session.resource(
        "GET", "https://example.org/_next/static/chunks/page.js", None, {}
    )
    assert doc.body == b"loaded" and session.remaining == runner.MAX_REQUESTS - 2


def test_ancol_complete_only_when_all_announcements_and_dates_present():
    import json

    from app.scraping import feeds

    row = {
        "ptm_number": "A1",
        "ptm_subject_of_work": "Jasa Cetak",
        "ptm_district": "Unit A",
        "q_info": "Kertas",
        "ptp_klasifikasi_peserta": "Kecil",
        "ptp_reg_opening_date": "/Date(1797555600000)/",
        "ptp_reg_closing_date": "/Date(1797915600000)/",
        "statusCaption": "Open",
    }

    def resource(method, url, body, headers):
        return Document(
            url,
            json.dumps({"Status": 0, "totalcount": 1, "result": [row]}).encode(),
            "application/json",
        )

    result = feeds.ancol_announcements(resource)
    assert (
        result.status == "complete"
        and result.items[0].registration_end.timestamp() == 1797915600
    )
    row["ptp_reg_closing_date"] = "?"
    assert feeds.ancol_announcements(resource).status == "partial"


def test_pelindo_checks_beyond_short_page_and_reports_missing_rows(monkeypatch):
    import json

    calls = []

    class Public:
        def check_resource(self, method, url):
            pass

        def resource(self, method, url, body, headers):
            calls.append(url)
            n = len(calls)
            assert f"pageNumber={n}&pageSize=10&" in url
            rows = [
                dict(
                    nama="Pemeliharaan dermaga",
                    tracking_number=f"PMH-{i}",
                    lokasi="Jakarta",
                    bidang="Sipil",
                )
                for i in range((n - 1) * 10, min(n * 10, 18))
            ]
            return Document(
                url,
                json.dumps(
                    dict(
                        PageNumber=n if rows else 0,
                        TotalItems=29 if rows else 0,
                        Data=rows,
                    )
                ).encode(),
                "application/json",
            )

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: Public())
    home = "https://p-eproc.pelindo.co.id/pages/tender-umum"
    s = runner.CrawlSession(home)
    s.initial = Document(home, b"<main></main>", "text/html")
    s.resource(
        "GET",
        "https://pelindo-hub.pelindo.co.id/prod/api/eproc/portal/TenderUmum?pageNumber=1&pageSize=10&tahun=2026",
        None,
        {},
    )
    assert s.public_result.items[0].location == "Jakarta"
    assert len(calls) == 3 and len(s.public_result.items) == 18
    assert (
        s.public_result.status == "partial" and "18 dari 29" in s.public_result.reason
    )


def test_ntb_filters_awards_and_reads_article_text_from_public_feed():
    import json

    from app.scraping import feeds

    def resource(method, url, body, headers):
        assert url.startswith(
            "https://admin.bankntbsyariah.co.id/api/news-post-by-menu/lelang-pengadaan?"
        )
        page = 1 if url.endswith("page=1") else 2
        article = {
            "title": "Tender Alat Kantor",
            "slug": "alat-kantor",
            "date": "26 Oktober 2026",
            "content": "<p>Pengiriman ke kantor cabang Mataram</p>",
        }
        rows = (
            [dict(article, title="Pengumuman Pemenang Tender")]
            if page == 1
            else [article]
        )
        return Document(
            url,
            json.dumps(
                {"data": {"current_page": page, "last_page": 2, "data": rows}}
            ).encode(),
            "application/json",
        )

    result = feeds.ntb_announcements(resource)
    assert result.pages == 2 and len(result.items) == 1
    assert str(result.items[0].published_at) == "2026-10-26"
    assert result.items[0].description == "Pengiriman ke kantor cabang Mataram"


def test_mrt_follows_archive_to_reported_end_and_keeps_stage():
    import json
    from urllib.parse import parse_qs

    from app.scraping import feeds

    initial = Document(
        feeds.MRT, b'<meta name="csrf-token" content="test">', "text/html"
    )

    def resource(method, url, body, headers):
        page = int(parse_qs(body)[b"page"][0])
        assert page <= 6
        html = f'<a href="/announcement/detail/{page}"><div class="pi-card-title">Pengadaan rel</div><div class="sec-content">01 Dec 2026 - 15 Dec 2026</div><div class="sec-content">Submission Proposal</div></a>'
        return Document(
            url, json.dumps(dict(html=html, maxpage=6)).encode(), "text/html"
        )

    result = feeds.mrt_announcements(initial, resource)
    assert result.pages == 6 and len(result.items) == 6
    assert "Submission Proposal" in result.items[-1].description


def test_mrt_reads_public_cards_strips_tokens_and_keeps_first_page_on_error():
    import json

    from app.scraping import feeds

    home = "https://eproc.jakartamrt.co.id/announcement"
    initial = Document(home, b'<meta name="csrf-token" content="sample">', "text/html")

    def resource(method, url, body, headers):
        assert url == home + "/getProc" and method == "POST"
        if b"page=2" in body:
            raise FetchError("fetch_timeout")
        html = '<a href="/announcement/detail/123?_token=sample"><div class="pi-card-title">Pekerjaan Rel</div><span class="badge">On Going</span><div class="sec-content">17 Dec 2026 - 19 Dec 2026</div></a>'
        return Document(
            url,
            json.dumps({"html": html, "count": 99, "maxpage": 3}).encode(),
            "text/html",
        )

    result = feeds.mrt_announcements(initial, resource)
    assert result.status == "partial" and result.pages == 1 and len(result.items) == 1
    assert result.items[0].official_url == home + "/detail/123"
    assert str(result.items[0].registration_end) == "2026-12-19"
    assert "sample" not in result.model_dump_json(exclude_none=True)


def test_kai_uses_public_paging_and_separate_codes_for_matching_titles():
    import json
    from urllib.parse import parse_qs

    from app.scraping import feeds

    def resource(method, url, body, headers):
        assert method == "POST" and url.endswith(
            "getListPengadaanOnlinePagging.promise?id=1"
        )
        offset = int(parse_qs(body)[b"start"][0])
        row = {
            "njdl": "Pembelian Mesin",
            "nisi": "Kantor Pusat",
            "ntglAwl": 1797354000000,
            "inisialisasi": {"pnoP": f"P{offset}", "pket": "Pengadaan untuk stasiun"},
        }
        if offset:
            row["inisialisasi"].update(prksNo="RKS/12/T/2026", phps="1234567.00")
        return Document(
            url,
            json.dumps({"iTotalDisplayRecords": 2, "aaData": [row]}).encode(),
            "application/json",
        )

    result = feeds.kai_announcements(resource)
    assert result.pages == 2 and result.status == "partial"
    assert [i.code for i in result.items] == ["P0", "P1"]
    assert result.items[0].description == "Pengadaan untuk stasiun"
    assert "RKS/12/T/2026" in result.items[1].description
    assert "HPS: 1234567.00" in result.items[1].description
    assert result.items[1].hps is None  # The response does not specify a currency.


def test_service_unavailable_with_retry_after_skips_immediate_retry(monkeypatch):
    calls = []

    def fetch(url):
        calls.append(url)
        raise FetchError("http_503_retry_after")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: fetch)
    result = runner.check_portal(LIST)
    assert calls == [LIST]
    assert result.status == "failed" and "HTTP 503" in result.reason


def test_blank_page_is_requested_once_more(monkeypatch):
    replies = [b"", HTML]
    calls = []

    def fetch(url):
        calls.append(url)
        return Document(url, replies.pop(0), "text/html")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: fetch)
    monkeypatch.setattr(runner, "sleep", lambda _: None)
    assert runner.CrawlSession(LIST).fetch(LIST).body == HTML
    assert calls == [LIST, LIST]


def test_bank_jatim_moves_on_from_blank_detail_and_still_retries_list(monkeypatch):
    home = "https://www.bankjatim.co.id/id/informasi/lelang-pengadaan"
    calls = []

    def fetch(url):
        calls.append(url)
        return Document(url, b"", "text/html")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: fetch)
    monkeypatch.setattr(runner, "sleep", lambda _: None)
    session = runner.CrawlSession(home)
    detail = f"{home}/pengadaan-lift"
    session.fetch(home)
    session.fetch(detail)
    assert calls == [home, home, detail]


def test_bank_jatim_reads_public_pdf_instead_of_download_caption(monkeypatch):
    from app.scraping import discovery

    home = "https://www.bankjatim.co.id/id/informasi/lelang-pengadaan"
    article = f"{home}/pengadaan-lift"
    pdf = "https://www.bankjatim.co.id/files/pengumuman/lift.pdf"
    pages = {
        home: f'<a href="{article}">Pengadaan Lift Bank Jatim</a>',
        article: f'<article><p>Kategori : Download</p><a href="{pdf}">Download</a></article>',
    }
    monkeypatch.setattr(
        discovery, "_pdf_text", lambda *_: ("Syarat peserta tender", True)
    )

    def fetch(url):
        if url == pdf:
            return Document(url, b"%PDF-test", "application/pdf")
        return Document(url, pages[url].encode(), "text/html")

    (item,) = runner.discover(home, fetch).items
    assert (item.description, item.detail_status) == (
        "Syarat peserta tender",
        "available",
    )
    assert [(link.url, link.text) for link in item.links] == [(pdf, item.description)]

    pages[article] = "<article><p>Kategori : Download</p></article>"
    (item,) = runner.discover(home, fetch).items
    assert item.description is None and item.detail_status == "unavailable"


def test_bank_jatim_uses_stored_pdf_only_when_public_article_is_blank(monkeypatch):
    from app.scraping import discovery

    home = "https://www.bankjatim.co.id/id/informasi/lelang-pengadaan"
    article = f"{home}/pengadaan-lift"
    pdf = "https://www.bankjatim.co.id/files/pengumuman/lift.pdf"
    listing = f'<a href="{article}">Pengadaan Lift Bank Jatim</a>'.encode()
    monkeypatch.setattr(
        discovery, "_pdf_text", lambda *_: ("Syarat peserta tender", True)
    )
    opened = []

    def check(status, saved_pdf):
        def fetch(url):
            opened.append(url)
            if url == pdf:
                return Document(url, b"%PDF-test", "application/pdf")
            return Document(
                url,
                listing if url == home else b"",
                "text/html",
                200 if url == home else status,
            )

        result = runner.discover(home, fetch, bank_pdfs={article: saved_pdf})
        return result.items[0]

    item = check(200, pdf)
    assert (
        item.detail_status == "available"
        and item.description == "Syarat peserta tender"
    )
    assert [(link.url, link.text) for link in item.links] == [(pdf, item.description)]
    opened.clear()
    assert check(403, pdf).detail_status == "access_required"
    assert (
        check(200, "https://example.org/files/pengumuman/lift.pdf").detail_status
        == "unavailable"
    )
    assert pdf not in opened and all(url.startswith(home) for url in opened)


def test_bank_jatim_prioritizes_unread_public_pdfs_in_a_bounded_batch(monkeypatch):
    from app.scraping import discovery, table

    home = "https://www.bankjatim.co.id/id/informasi/lelang-pengadaan"
    articles = [f"{home}/paket-{n}" for n in range(16)]
    pdfs = {
        url: f"https://www.bankjatim.co.id/files/pengumuman/paket-{n}.pdf"
        for n, url in enumerate(articles[5:], 5)
    }
    markup = "".join(
        f'<a href="{url}">Pengadaan perangkat kantor {n}</a>'
        for n, url in enumerate(articles)
    ).encode()
    calls = []
    monkeypatch.setattr(table, "time", lambda: 0)
    monkeypatch.setattr(
        discovery, "_pdf_text", lambda *_: ("Isi pengumuman tender", True)
    )

    def fetch(url):
        calls.append(url)
        if url == home:
            return Document(url, markup, "text/html")
        if url in pdfs.values():
            return Document(url, b"%PDF-test", "application/pdf")
        raise FetchError("fetch_timeout")

    result = runner.discover(home, fetch, bank_pdfs=pdfs)
    assert calls[1:9] == list(pdfs.values())[:8]
    assert calls[9:14] == articles[:5]
    assert [
        item.official_url for item in result.items if item.detail_status == "available"
    ] == articles[5:13]
    assert len(result.items) == 16 and result.status == "partial"


def test_bank_jatim_rotates_unread_details_even_when_budget_is_small(monkeypatch):
    from app.scraping import table

    home = "https://www.bankjatim.co.id/id/informasi/lelang-pengadaan"
    markup = "".join(
        f'<a href="{home}/paket-{n}">Pengadaan perangkat kantor {n}</a>'
        for n in range(35)
    ).encode()
    monkeypatch.setattr(table, "time", lambda: table.CYCLE_SECONDS)
    opened = []

    def fetch(url):
        if url == home:
            return Document(url, markup, "text/html")
        if len(opened) < 6:
            opened.append(url)
        raise FetchError("fetch_timeout")

    result = runner.discover(home, fetch)
    assert opened == [f"{home}/paket-{n}" for n in [0, 1, 2, 3, 4, 15]]
    assert len(result.items) == 35 and result.status == "partial"


def test_article_list_is_not_cut_at_forty():
    home = "https://www.bankjatim.co.id/id/informasi/lelang-pengadaan"
    html = "".join(
        f'<a href="{home}/paket-{n}">Pengadaan perangkat kantor {n}</a>'
        for n in range(60)
    )

    def fetch(url):
        if url == home:
            return Document(url, html.encode(), "text/html")
        raise FetchError("fetch_timeout")

    result = runner.discover(home, fetch)
    assert len(result.items) == 60 and result.status == "partial"


def test_iom_details_leave_out_contact_persons():
    from app.scraping import feeds

    row = """<div class="notice-table" data-noticeid="11"><div class="tableCell resultTitle">
    <a href="/Public/Notice/11"><span class="ungm-title">Medical supplies</span></a></div>
    <div class="tableCell deadline">04-Nov-2026 18:00 (GMT 7.00)</div><div class="tableCell">20-Oct-2026</div>
    <div class="tableCell resultAgency">IOM</div><div class="tableCell">RFQ</div>
    <div class="tableCell">1234</div><div class="tableCell">Indonesia</div></div>"""
    [item] = feeds.iom_rows(Document(feeds.IOM_UNGM, row.encode(), "text/html"), False)
    detail = """<div class="ungm-list-item"><div class="title">Description</div><div>Medical supplies for Medan</div></div>
    <div class="ungm-list-item"><div class="title">Contacts</div><div>First name: Budi</div></div>"""
    feeds.read_iom_details(
        [item], lambda url: Document(url, detail.encode(), "text/html"), {}
    )
    assert item.detail_status == "available"
    assert "04-Nov-2026 18:00" in item.description
    assert "for Medan" in item.description and "Budi" not in item.description
    from app.modules.tenders import _merge_data

    [later] = feeds.iom_rows(Document(feeds.IOM_UNGM, row.encode(), "text/html"), False)
    feeds.read_iom_details([later], None, {item.official_url: "available"})
    assert _merge_data(item, later).description == item.description


def test_mrt_marks_login_only_details_after_sampling():
    import json

    from app.scraping import feeds

    initial = Document(
        feeds.MRT, b'<meta name="csrf-token" content="test">', "text/html"
    )

    def resource(method, url, body, headers):
        html = "".join(
            f'<a href="/announcement/detail/{n}"><div class="pi-card-title">Pengadaan rel {n}</div></a>'
            for n in range(9)
        )
        return Document(
            url, json.dumps({"html": html, "maxpage": 1}).encode(), "text/html"
        )

    opened = []

    def fetch(url):
        opened.append(url)
        return Document(
            url, b"Silahkan login untuk melihat detail pengadaan", "text/html"
        )

    result = feeds.mrt_announcements(initial, resource, fetch)
    assert len(opened) == 3
    assert {item.detail_status for item in result.items} == {"access_required"}
    assert "login" in result.reason


def test_bank_jatim_public_archive_after_empty_front_page(monkeypatch):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    home = "https://www.bankjatim.co.id/id/informasi/lelang-pengadaan"
    archive = home + "/archive/" + str(datetime.now(ZoneInfo("Asia/Jakarta")).year)

    def fetch(target):
        if target == home:
            return Document(home, b"", "text/html")
        if target == archive:
            return Document(
                target,
                b'<a href="/id/informasi/lelang-pengadaan/gedung">Pemborongan Renovasi Gedung</a>',
                "text/html",
            )
        return Document(
            target, b"<dl><dt>Lokasi</dt><dd>Surabaya</dd></dl>", "text/html"
        )

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: fetch)
    monkeypatch.setattr(runner, "render_page", lambda url, *_: fetch(url))
    result = runner.check_portal(home)
    assert (
        result.status == "partial"
        and result.list_url == archive
        and len(result.items) == 1
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://phc.co.id/images/pengadaan.jpg",
        "https://phc.co.id/news-room/procurement/tender",
    ],
)
def test_phc_retries_transient_scan_timeout_once(monkeypatch, url):
    calls = []

    def fetch(target):
        calls.append(target)
        if len(calls) == 1:
            raise FetchError("fetch_timeout")
        return Document(target, b"jpeg", "image/jpeg")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: fetch)
    session = runner.CrawlSession("https://phc.co.id/news-room/procurement")
    assert session.fetch(url).body == b"jpeg" and calls == [url, url]


def test_service_unavailable_retried_once_and_reported(monkeypatch):
    calls = []

    def fetch(url):
        calls.append(url)
        raise FetchError("http_503")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: fetch)
    monkeypatch.setattr(runner, "sleep", lambda _: None)
    result = runner.check_portal(LIST)
    assert calls == [LIST, LIST] and "503" in result.reason


def test_initial_timeout_recovered_once_within_budget(monkeypatch):
    calls = []

    def fetch(url):
        calls.append(url)
        if len(calls) == 1:
            raise FetchError("fetch_timeout")
        return Document(url, HTML.replace(b"/details", b"#"), "text/html")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: fetch)
    monkeypatch.setattr(runner, "MIN_INTERVAL", 0)
    result = runner.check_portal(SOURCE)
    assert calls == [SOURCE, SOURCE]
    assert result.items[0].code == "ABC"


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


def test_antam_requires_both_empty_indicators_on_public_exchange(monkeypatch):
    official = "https://eproc.antam.com/escmextranet/eprocannounce.aspx"
    page = b'<span id="lblPQEmpty">Data tidak ada</span>'

    def fetch(target):
        assert target == official
        return Document(target, page, "text/html")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: fetch)
    monkeypatch.setattr(runner, "render_page", lambda url, *_: fetch(url))
    url = "https://www.antam.com/id/e-procurement"
    assert runner.check_portal(url).status == "failed"
    page += b'<span id="lblRegEmpty">Data tidak ada</span>'
    result = runner.check_portal(url)
    assert (
        result.status == "complete" and result.list_url == official and not result.items
    )


def test_vale_confirms_empty_only_with_explicit_zero_and_empty_list(monkeypatch):
    class Public:
        def __call__(self, url):
            return Document(url, b"<html></html>", "text/html")

        def check_resource(self, method, url):
            assert method == "POST" and url.endswith("/announcement/ByIsOpen")

        def resource(self, method, url, body, headers):
            return Document(url, b'{"List":[],"Count":0}', "application/json")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: Public())
    monkeypatch.setattr(runner, "render_page", lambda url, *_: Public()(url))
    result = runner.check_portal(
        "https://eproc.valeindonesia.co.id/#/pengumuman-pengadaan-client"
    )
    assert result.status == "complete" and result.pages == 1 and not result.items


def test_pln_preserves_non_khs_rows_if_second_list_times_out(monkeypatch):
    class Public:
        def __call__(self, url):
            return Document(url, b"<html></html>", "text/html")

        def check_resource(self, method, url):
            assert method == "GET"

        def resource(self, method, url, body, headers):
            if "alldatakhs" in url:
                raise FetchError("fetch_timeout")
            return Document(
                url,
                b'{"recordsFiltered":"1","data":{"pengumumanPengadaanList":[{"noPengadaan":"A1","namaPengadaan":"Trafo"}]}}',
                "application/json",
            )

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: Public())
    monkeypatch.setattr(runner, "render_page", lambda url, *_: Public()(url))
    result = runner.check_portal("https://eproc.pln.co.id/portal/homepage")
    assert result.status == "partial" and [item.code for item in result.items] == ["A1"]


def test_pln_retains_public_contract_terms_and_publication_day():
    import json

    from app.scraping import feeds

    row = dict(
        noPengadaan="PLN-1",
        namaPengadaan="Transformator",
        tglPublish="18/12/2026 14:30",
        jenisKontrak="Lumpsum",
        kualifikasiPenyedia="Kecil",
        evaluasiPenawaran="Sistem gugur",
    )

    def load(method, url, *args):
        rows = [] if "alldatakhs" in url else [row]
        return Document(
            url,
            json.dumps(
                {
                    "recordsFiltered": len(rows),
                    "data": {"pengumumanPengadaanList": rows},
                }
            ).encode(),
            "application/json",
        )

    result = feeds.public_listing(feeds.PLN, load)
    item = result.items[0]
    assert str(item.published_at) == "2026-12-18" and item.requirements == "Kecil"
    assert "Lumpsum" in item.description and "Sistem gugur" in item.description
    assert "14:30" in item.description and item.registration_end is None


def test_pengadaan_large_page_and_verified_detail():
    from app.scraping import feeds

    def fetch(url):
        if url.endswith("/abc123"):
            return Document(
                url,
                b'{"id":"abc123","title":"Lift","workLocation":"Bogor","procurementMethod":"Seleksi"}',
                "application/json",
            )
        assert url.endswith("?page=1&limit=50")
        return Document(
            url,
            b'{"meta":{"pagination":{"page":1,"totalPages":1}},"data":[{"id":"abc123","title":"Lift","category":{"name":"Barang"},"estimateAmount":"150000"}]}',
            "application/json",
        )

    result = feeds.announcements(feeds.PENGADAAN, fetch)
    item = result.items[0]
    assert (item.category, item.hps, item.method, item.location) == (
        "Barang",
        150000,
        "Seleksi",
        "Bogor",
    )
    assert item.detail_status == "available"


def test_pengadaan_rotates_archive_across_consecutive_checks(monkeypatch):
    import json
    from urllib.parse import parse_qs, urlsplit

    from app.scraping import feeds

    def fetch(url):
        query = parse_qs(urlsplit(url).query)
        assert query["limit"] == ["50"]
        number = int(query["page"][0])
        payload = {
            "meta": {"pagination": {"page": number, "totalPages": 24}},
            "data": [{"title": f"Tender {number}"}],
        }
        return Document(url, json.dumps(payload).encode(), "application/json")

    for cycle, archive in [(0, range(6, 21)), (1, range(21, 25))]:
        monkeypatch.setattr(feeds, "time", lambda: cycle * feeds.CYCLE_SECONDS)
        result = feeds.announcements(feeds.PENGADAAN, fetch)
        expected = [*range(1, 6), *archive]
        assert [item.title for item in result.items] == [
            f"Tender {n}" for n in expected
        ]
        assert result.pages == len(expected) and result.status == "partial"


def test_pengadaan_api_rejects_repeated_pages(monkeypatch):
    import json

    url = "https://tender.pengadaan.com/tender"

    def fetch(target):
        if target == url:
            return Document(url, b"<main></main>", "text/html")
        payload = {
            "data": [
                {
                    "title": "Perbaikan Lift",
                    "organizerName": "Gedung A",
                    "publicationStatusLabel": "Masih Dibuka",
                }
            ],
            "meta": {"pagination": {"page": 1, "totalPages": 100}},
        }
        return Document(target, json.dumps(payload).encode(), "application/json")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: fetch)
    monkeypatch.setattr(runner, "render_page", lambda url, *_: fetch(url))
    result = runner.check_portal(url)
    assert result.pages == 1
    assert [(i.title, i.organizer) for i in result.items] == [
        ("Perbaikan Lift", "Gedung A")
    ]


def test_injourney_rotates_archive_pages_and_keeps_recent_notices(monkeypatch):
    import json
    from urllib.parse import parse_qs, urlsplit

    from app.scraping import feeds

    monkeypatch.setattr(feeds, "time", lambda: 6 * 3600)

    def fetch(url):
        number = int(parse_qs(urlsplit(url).query).get("page", [1])[0])
        page = {
            "current_page": number,
            "last_page": 24,
            "data": [{"type": "pengumuman_tender_umum", "title": f"Tender {number}"}],
        }
        payload = {"status": True, "data": {"announcements": page}}
        return Document(url, json.dumps(payload).encode(), "application/json")

    result = feeds.announcements(feeds.AIRPORTS, fetch)
    assert [item.title for item in result.items] == [
        f"Tender {page}" for page in [1, 2, 3, 4, 5, 21, 22, 23, 24]
    ]
    assert result.pages == 9 and result.status == "partial"


def test_injourney_public_api_filters_awards_and_keeps_source_dates(monkeypatch):
    import json

    url = "https://iaproc.injourneyairports.id/"

    def fetch(target):
        if target == url:
            return Document(url, b"<app-root></app-root>", "text/html")
        if target == url + "v1/api/announcements?page=2":
            raise FetchError("fetch_timeout")
        assert target == url + "v1/api/announcements"
        data = [
            {"type": "pengumuman_pemenang", "title": "Pemenang"},
            {
                "type": "pengumuman_tender_umum",
                "title": "Tender Renovasi",
                "announcement_date": "2026-12-17",
                "join_end_date": "2026-12-21 16:30:00",
            },
        ]
        payload = {
            "status": True,
            "data": {"announcements": {"data": data, "last_page": 149}},
        }
        return Document(target, json.dumps(payload).encode(), "application/json")

    monkeypatch.setattr(runner, "SafeFetcher", lambda _: fetch)
    monkeypatch.setattr(runner, "render_page", lambda url, *_: fetch(url))
    result = runner.check_portal(url)
    assert result.status == "partial"
    assert [item.title for item in result.items] == ["Tender Renovasi"]
    assert str(result.items[0].published_at) == "2026-12-17"
    assert "16:30:00" in result.items[0].evidence["registration_end"]
