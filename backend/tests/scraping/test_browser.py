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
