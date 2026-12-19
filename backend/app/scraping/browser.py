"""Render a dynamic listing through the worker's existing, restricted HTTP client."""

import os
from collections.abc import Callable, Mapping
from shutil import which
from time import monotonic, time
from urllib.parse import urldefrag, urlsplit

from playwright.sync_api import Error, Page, Route, sync_playwright

from app.scraping.http_types import Document, FetchError

# Every request already passes through deliver(), which decides what may load.
POLICY = (
    "default-src 'none'; script-src 'self' 'unsafe-inline' 'unsafe-eval' https: blob:; "
    "connect-src 'self' https:; style-src 'self' 'unsafe-inline' https:; "
    "base-uri 'self'; form-action 'none'; frame-src 'none'; worker-src 'none'; "
    "object-src 'none'"
)
MAX_RESOURCES = 120
MAX_HTML = 4 * 1024 * 1024
MAX_POST = 64 * 1024
MAX_TABLE_PAGES = 10
RENDER_SECONDS = 60
QUIET_SECONDS = 0.8
READY = "table tr td, article a[href], form input[type=password]"
# DataTables shows ten rows by default. Ask for more once instead of paging.
SHOW_MORE_ROWS = """() => {
  let changed = false;
  for (const select of document.querySelectorAll('select[name$="_length"]')) {
    const sizes = [...select.options].map((option) => Number(option.value));
    const best = Math.max(...sizes.filter((size) => size > 0 && size <= 100));
    if (Number.isFinite(best) && best > Number(select.value)) {
      select.value = String(best);
      select.dispatchEvent(new Event("change", { bubbles: true }));
      changed = true;
    }
  }
  return changed;
}"""

Resource = Callable[[str, str, bytes | None, Mapping[str, str]], Document]

# Follow only the local paging control of a single DataTables widget. Never
# submit a form, follow a URL, or combine independent lists on a dashboard.
PAGER = """() => {
  const tables = document.querySelectorAll('table.dataTable[id]');
  if (tables.length !== 1) return null;
  const table = tables[0], body = table.tBodies[0];
  const next = document.getElementById(table.id + '_next');
  if (!body?.rows.length || !next?.matches('.paginate_button.next, .dt-paging-button.next') ||
      !next.closest('.dataTables_paginate, .dt-paging') || next.closest('form') ||
      next.matches('.disabled, [disabled], [aria-disabled="true"]')) return null;
  const button = next.querySelector('a,button') || next;
  if (!button.matches('a,button') || !['','#'].includes(button.getAttribute('href') || '')) return null;
  return {body,button};
}"""


def _paged_html(page: Page, deadline: float) -> str:
    previous = []
    skipped = False
    size = 0
    for _ in range(MAX_TABLE_PAGES - 1):
        if monotonic() + 3 >= deadline:
            break
        snapshot = page.evaluate(f"""() => {{
          const pager = ({PAGER})();
          if (!pager) return null;
          return [pager.body.closest('table').id, pager.body.innerHTML, pager.body.textContent];
        }}""")
        if not snapshot:
            break
        table, rows, signature = snapshot
        size += len(rows.encode())
        if size > MAX_HTML // 2 or any(signature == old for old, _ in previous):
            break
        previous.append((signature, rows))
        if (
            len(previous) == 2
            and table == "tbllelang"
            and page.url == "https://lpse.tniad.org/eproc4/lelang"
        ):
            # Keep the first two pages fresh and rotate through older notices.
            skipped = page.evaluate(
                """([cycle, width]) => {
                  const api = window.jQuery?.('#tbllelang')?.DataTable?.();
                  const info = api?.page?.info?.();
                  if (info?.page !== 1 || !Number.isSafeInteger(info.pages) ||
                      info.pages <= width + 2) return false;
                  const offset = cycle % Math.ceil((info.pages - 2) / width);
                  if (!offset) return false;
                  api.page(2 + offset * width).draw('page');
                  return true;
                }""",
                [int(time() // (6 * 3600)), MAX_TABLE_PAGES - 2],
            )
        if not skipped or len(previous) != 2:
            page.evaluate(f"() => ({PAGER})()?.button.click()")
        try:
            page.wait_for_function(
                """([id, old]) => {
              const body = document.getElementById(id)?.tBodies[0];
              return body?.rows.length && body.textContent !== old && !body.querySelector('.dataTables_empty,.dt-empty');
            }""",
                arg=[table, signature],
                # Server-side DataTables often need a full network round trip.
                timeout=max(1, min(10000, int((deadline - monotonic()) * 1000))),
            )
        except Error:
            break
    if not previous:
        return page.content()
    # Merge into a detached copy so rows cannot trigger live widget events.
    return page.evaluate(
        """([id, previous, skipped]) => {
          const copy = document.cloneNode(true);
          if (skipped) copy.documentElement.setAttribute('data-eproc-partial', 'true');
          const body = copy.getElementById(id)?.tBodies[0];
          if (body) {
            const repeat = previous.some(([text]) => text === body.textContent);
            const last = repeat || body.querySelector('.dataTables_empty,.dt-empty') ? '' : body.innerHTML;
            body.innerHTML = previous.map(([,rows]) => rows).join('') + last;
          }
          return copy.documentElement.outerHTML;
        }""",
        [table, previous, skipped],
    )


def render_page(
    url: str,
    fetch: Callable[[str], Document],
    resource: Resource | None = None,
) -> Document:
    """Use one disposable context. Never let Chromium resolve or fetch a URL itself.

    Without a resource loader, the page may only make GET requests through fetch.
    """
    source = fetch(url)
    if source.status != 200 or source.content_type not in (
        "text/html",
        "application/xhtml+xml",
    ):
        raise FetchError("unsupported_page")

    # Large applications serve dozens of separate scripts through the guarded router.
    heavy = urlsplit(source.url).hostname in {
        "promiseterbuka.ut.ac.id",
        "eproc.valeindonesia.co.id",
        "www.antam.com",
        "eproc.pln.co.id",
    }
    seconds = 125 if heavy else RENDER_SECONDS
    deadline = monotonic() + seconds
    remaining = MAX_RESOURCES
    active = monotonic()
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
                nonlocal loaded, active
                try:
                    answer(route)
                finally:
                    active = monotonic()

            def load(request) -> Document:
                nonlocal remaining, authenticated
                if remaining <= 0 or monotonic() >= deadline:
                    raise FetchError("request_limit")
                body = request.post_data_buffer if request.method == "POST" else None
                if resource is not None:
                    if request.method not in {"GET", "POST"} or (
                        body is not None and len(body) > MAX_POST
                    ):
                        raise FetchError("method_not_allowed")
                    doc = resource(request.method, request.url, body, request.headers)
                elif request.method == "GET":
                    doc = fetch(request.url)
                else:
                    raise FetchError("method_not_allowed")
                remaining -= 1
                authenticated |= doc.authenticated
                return doc

            def answer(route: Route) -> None:
                nonlocal loaded
                request = route.request
                if request.resource_type == "stylesheet":
                    # Some applications stop when a stylesheet is missing. Its content
                    # does not matter because only the text is read.
                    return route.fulfill(body="", content_type="text/css")
                if "next-router-prefetch" in request.headers:
                    # Only speeds up pages that the visitor might open later.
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
                        doc = load(request)
                    except FetchError:
                        return route.abort()
                    if doc.status != 200:
                        return route.abort()
                else:
                    return route.abort()
                route.fulfill(
                    body=doc.body,
                    content_type=doc.content_type,
                    headers={
                        "Content-Security-Policy": POLICY,
                        "X-Content-Type-Options": "nosniff",
                        # The router has already limited which other hosts may answer.
                        "Access-Control-Allow-Origin": "*",
                    },
                )

            def settle(page: Page, seconds: float) -> None:
                """Wait until the page has stopped asking for data for a moment."""
                end = min(deadline, monotonic() + seconds)
                quiet = 2 if heavy else QUIET_SECONDS
                while monotonic() < end and monotonic() - active < quiet:
                    page.wait_for_timeout(150)

            context.route("**/*", deliver)
            try:
                try:
                    page.goto(
                        source.url,
                        wait_until="domcontentloaded",
                        timeout=(seconds - 15) * 1000,
                    )
                except Error:
                    # A slow script must not discard what the page already shows.
                    if not loaded or page.is_closed():
                        raise
                settle(page, 12)
                # Wait for client-side tables, including delayed XHR after initial paint.
                try:
                    page.wait_for_selector(READY, state="attached", timeout=5_000)
                    settle(page, 6)
                    if page.evaluate(SHOW_MORE_ROWS):
                        active = monotonic()
                        settle(page, 10)
                except Error:
                    if page.is_closed():
                        raise
                html = (
                    page.content() if authenticated else _paged_html(page, deadline)
                ).encode()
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
