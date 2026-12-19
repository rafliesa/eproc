import os
from pathlib import Path
from shutil import which

import pytest
from playwright.sync_api import sync_playwright

from app.scraping.browser import render_page
from app.scraping.http_types import Document, FetchError

URL = "https://example.org/portal#/tender"


def test_browser_does_not_render_denied_requests():
    with pytest.raises(FetchError, match="unsupported_page"):
        render_page(URL, lambda url: Document(url, b"", "text/html", 403))


def test_tni_archive_rotates_without_losing_recent_pages(monkeypatch):
    from app.scraping import browser
    from app.scraping.discovery import _next_link
    from app.scraping.table import _document

    url = "https://lpse.tniad.org/eproc4/lelang"
    html = b"""<table id="tbllelang" class="dataTable"><tbody><tr><td>1</td></tr></tbody></table>
    <div class="dt-paging"><button id="tbllelang_next" class="dt-paging-button next">Next</button></div>
    <script>
    let i=0;
    function show(n){i=n; document.querySelector('td').textContent=n+1;
      if(n===12)tbllelang_next.disabled=true;}
    tbllelang_next.onclick=()=>show(i+1);
    const page=n=>({draw:()=>show(n)});
    page.info=()=>({page:i,pages:13});
    window.jQuery=()=>({DataTable:()=>({page})});
    </script>"""
    monkeypatch.setattr(browser, "time", lambda: 6 * 3600)
    doc = render_page(url, lambda u: Document(u, html, "text/html"))
    tree = _document(doc.text)
    assert [cell.text() for cell in tree.css("td")] == ["1", "2", "11", "12", "13"]
    assert _next_link(tree, url) == (True, None)


def test_datatables_stops_when_pages_cycle():
    html = b"""<table id="lots" class="dataTable"><tbody><tr><td>A</td></tr></tbody></table>
        <div class="dt-paging"><button id="lots_next" class="dt-paging-button next">Next</button></div>
        <script>lots_next.onclick=()=>{const cell=document.querySelector('td');
        cell.textContent=cell.textContent==='A'?'B':'A'}</script>"""
    doc = render_page(URL, lambda url: Document(url, html, "text/html"))
    assert doc.text.count("<td>A</td>") == doc.text.count("<td>B</td>") == 1


def test_datatables_appends_distinct_pages_and_stops_at_disabled_next():
    html = b"""<div class="dataTables_wrapper"><table id="lots" class="dataTable"><tbody>
        <tr><td>Pengadaan A</td></tr></tbody></table>
        <div class="dataTables_paginate"><a id="lots_next" class="paginate_button next" href="#">Next</a></div></div>
        <script>document.getElementById('lots_next').onclick=function(e){e.preventDefault();
        document.querySelector('tbody').innerHTML='<tr><td>Pengadaan B</td></tr>';this.classList.add('disabled')}</script>"""
    doc = render_page(URL, lambda url: Document(url, html, "text/html"))
    assert doc.text.count("<td>Pengadaan A</td>") == 1
    assert doc.text.count("<td>Pengadaan B</td>") == 2


def test_datatables_reads_past_the_fifth_page():
    html = b"""<table id="lots" class="dataTable"><tbody><tr><td>Paket 1</td></tr></tbody></table>
        <div class="dt-paging"><button id="lots_next" class="dt-paging-button next">Next</button></div>
        <script>let n=1;lots_next.onclick=()=>{n++;document.querySelector('td').textContent='Paket '+n;
        if(n===8)lots_next.classList.add('disabled')}</script>"""
    doc = render_page(URL, lambda url: Document(url, html, "text/html"))
    assert all(f"<td>Paket {n}</td>" in doc.text for n in range(1, 9))


def test_dynamic_table_uses_only_injected_get_requests():
    if not (
        os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH")
        or which("google-chrome")
        or which("chromium")
    ):
        with sync_playwright() as p:
            if not Path(p.chromium.executable_path).is_file():
                pytest.skip("Chromium diperlukan untuk menguji halaman dinamis")
    calls = []

    def fetch(url):
        calls.append(url)
        if url == URL:
            return Document(
                url,
                b"""
                <html><body><script>
                  fetch('http://127.0.0.1/denied').catch(() => {});
                  fetch('/ignored', {method:'POST'}).catch(() => {});
                  setTimeout(async () => {
                    const res = await fetch('/data');
                    const value = await res.text();
                    document.body.innerHTML = '<table><tr><td>'+value+'</td></tr></table>';
                  }, 120);
                </script></body></html>""",
                "text/html",
            )
        if url == "https://example.org/data":
            return Document(url, b"Paket dinamis", "text/plain")
        raise FetchError("outside_source")

    rendered = render_page(URL, fetch)
    assert "<td>Paket dinamis</td>" in rendered.text
    assert rendered.url == URL
    assert calls == [URL, "https://example.org/data"]
