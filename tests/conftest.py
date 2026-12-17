"""Peramban pengujian penerimaan untuk aplikasi lokal."""

import os
from shutil import which
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Route, sync_playwright


@pytest.fixture(scope="session")
def browser():
    executable = os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH") or which(
        "google-chrome"
    )
    with sync_playwright() as playwright:
        # Browser background services can bypass page routes. Disable external
        # name resolution as well as blocking external requests in the context.
        browser = playwright.chromium.launch(
            executable_path=executable,
            args=[
                "--no-proxy-server",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1, EXCLUDE [::1]",
                "--disable-quic",
            ],
        )
        yield browser
        browser.close()


@pytest.fixture
def local_app(browser):
    base_url = os.environ.get("E2E_BASE_URL")
    if not base_url:
        pytest.skip("Tetapkan E2E_BASE_URL untuk aplikasi lokal dengan basis data uji.")

    address = urlsplit(base_url)
    if (
        address.scheme not in {"http", "https"}
        or address.hostname not in {"127.0.0.1", "::1", "localhost"}
        or address.username is not None
        or address.path not in {"", "/"}
        or address.query
        or address.fragment
    ):
        pytest.fail("E2E_BASE_URL harus berupa origin HTTP(S) pada loopback.")

    def origin(url: str):
        address = urlsplit(url)
        port = address.port or {"http": 80, "https": 443}.get(address.scheme)
        return address.scheme, address.hostname, port

    app_origin = origin(base_url)
    external_requests = []

    def stay_local(route: Route) -> None:
        url = route.request.url
        if origin(url) == app_origin:
            route.continue_()
        else:
            external_requests.append(url)
            route.abort()

    # The address is loopback, where the full stack serves a self-signed certificate.
    context = browser.new_context(service_workers="block", ignore_https_errors=True)
    try:
        context.route("**/*", stay_local)
        response = context.request.post(
            f"{base_url}/api/session", data={"password": os.environ["E2E_PASSWORD"]}
        )
        assert response.status == 204
        yield context.new_page(), base_url
    finally:
        context.close()

    assert not external_requests, (
        f"Browser mencoba mengakses origin lain: {external_requests}"
    )
