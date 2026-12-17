"""Render a dynamic listing through the worker's existing, restricted GET client."""

import os
from collections.abc import Callable
from shutil import which
from time import monotonic
from urllib.parse import urldefrag

from playwright.sync_api import Error, Route, sync_playwright

from app.scraping.http_types import Document, FetchError

POLICY = (
    "default-src 'none'; script-src 'self' 'unsafe-inline'; "
    "connect-src 'self'; style-src 'unsafe-inline'; base-uri 'self'; "
    "form-action 'none'; frame-src 'none'; worker-src 'none'; object-src 'none'"
)
MAX_RESOURCES = 40
MAX_HTML = 4 * 1024 * 1024


def render_page(url: str, fetch: Callable[[str], Document]) -> Document:
    """Use one disposable context. Never let Chromium resolve or fetch a URL itself."""
    source = fetch(url)
    if source.status != 200 or source.content_type not in (
        "text/html",
        "application/xhtml+xml",
    ):
        raise FetchError("unsupported_page")

    deadline = monotonic() + 25
    remaining = MAX_RESOURCES
    authenticated = source.authenticated
    main_url = urldefrag(source.url).url
    executable = (
        os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH")
        or which("google-chrome")
        or which("chromium")
    )
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=executable,
                chromium_sandbox=True,
                timeout=10_000,
                args=[
                    "--disable-quic",
                    "--disable-background-networking",
                    "--disable-dns-prefetch",
                    "--host-resolver-rules=MAP * ~NOTFOUND",
                    "--proxy-server=http://127.0.0.1:1",
                    "--proxy-bypass-list=<-loopback>",
                    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
                ],
            )
            context = browser.new_context(
                accept_downloads=False, service_workers="block", bypass_csp=False
            )
            context.route_web_socket("**/*", lambda ws: ws.close())
            page = context.new_page()
            loaded = False

            def deliver(route: Route) -> None:
                nonlocal remaining, loaded, authenticated
                request = route.request
                remaining -= 1
                if remaining < 0 or request.method != "GET" or monotonic() >= deadline:
                    return route.abort()
                if request.resource_type == "document":
                    if (
                        loaded
                        or request.frame != page.main_frame
                        or request.url != main_url
                    ):
                        return route.abort()
                    loaded = True
                    doc = source
                elif request.resource_type in {"script", "xhr", "fetch"}:
                    try:
                        doc = fetch(request.url)
                    except FetchError:
                        return route.abort()
                    if doc.status != 200:
                        return route.abort()
                    authenticated |= doc.authenticated
                else:
                    return route.abort()
                route.fulfill(
                    body=doc.body,
                    content_type=doc.content_type,
                    headers={
                        "Content-Security-Policy": POLICY,
                        "X-Content-Type-Options": "nosniff",
                    },
                )

            context.route("**/*", deliver)
            try:
                page.goto(source.url, wait_until="domcontentloaded", timeout=15_000)
                # Wait for client-side tables, including delayed XHR after initial paint.
                try:
                    page.wait_for_selector(
                        "table tr td, article a[href], form input[type=password]",
                        state="attached",
                        timeout=5_000,
                    )
                except Error:
                    if page.is_closed():
                        raise
                if not loaded or monotonic() >= deadline:
                    raise FetchError("render_timeout")
                html = page.content().encode()
                if len(html) > MAX_HTML:
                    raise FetchError("render_too_large")
                return Document(
                    source.url, html, "text/html", authenticated=authenticated
                )
            finally:
                context.close()
                browser.close()
    except Error:
        raise FetchError("render_failed") from None


def main() -> None:
    """Prove on this host that Chromium starts with its sandbox. No portal is contacted."""
    page = b"<script>document.write('<table><tr><td>siap</td></tr></table>')</script>"
    try:
        result = render_page(
            "https://example.org/", lambda url: Document(url, page, "text/html")
        )
    except FetchError as error:
        raise SystemExit(f"Chromium tidak dapat berjalan dengan sandbox: {error}.")
    if b"<td>siap</td>" not in result.body:
        raise SystemExit("Chromium berjalan tetapi JavaScript tidak dirender.")
    print("Chromium berjalan dengan sandbox.")


if __name__ == "__main__":
    main()
