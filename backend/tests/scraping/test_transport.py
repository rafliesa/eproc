import asyncio
import logging
import socket
from threading import Event

import httpcore
import httpx
import pytest

from app.scraping import transport
from app.scraping.http_types import FetchError
from app.scraping.transport import SafeFetcher

SOURCE = "https://portal.example"
PUBLIC_IP = "8.8.8.8"


class Body(httpx.AsyncByteStream):
    def __init__(self, *chunks):
        self.chunks = chunks
        self.closed = False

    async def __aiter__(self):
        for chunk in self.chunks:
            yield chunk

    async def aclose(self):
        self.closed = True


def reply(status=200, headers=None, body=None):
    return httpx.Response(
        status,
        headers=headers or {"Content-Type": "text/html"},
        stream=body or Body(b"<html>Daftar</html>"),
    )


@pytest.fixture()
def mocked_portal(monkeypatch):
    queries = []
    requests = []
    outcomes = []
    answers = [(PUBLIC_IP,)]

    def getaddrinfo(host, port, family, socktype):
        queries.append((host, port))
        addresses = answers.pop(0) if len(answers) > 1 else answers[0]
        return [
            (socket.AF_INET, socktype, socket.IPPROTO_TCP, "", (address, port))
            for address in addresses
        ]

    async def send(request):
        requests.append(request)
        result = outcomes.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def new_transport(*, trust_env):
        assert not trust_env
        return httpx.MockTransport(send)

    monkeypatch.setattr(transport.socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(transport.httpx, "AsyncHTTPTransport", new_transport)
    return queries, requests, outcomes, answers


@pytest.mark.parametrize(
    "target",
    [
        "file:///etc/passwd",
        "http://127.0.0.1/",
        "http://169.254.169.254/",
        "https://user:password@portal.example/",
        SOURCE + "/?access_token=example",
        "https://portal.example@elsewhere.example/",
    ],
)
def test_invalid_url_has_safe_error_and_never_resolves(target, mocked_portal):
    queries, requests, _, _ = mocked_portal

    with pytest.raises(FetchError, match="^invalid_url$"):
        SafeFetcher(SOURCE)(target)

    assert not queries
    assert not requests


@pytest.mark.parametrize(
    "target",
    [
        "https://other.example/attachment.pdf",
        SOURCE + ":444/file",
        "http://portal.example/",
    ],
)
def test_outside_source_is_rejected_before_resolution(target, mocked_portal):
    queries, requests, _, _ = mocked_portal

    with pytest.raises(FetchError, match="^outside_source$"):
        SafeFetcher(SOURCE)(target)

    assert not queries
    assert not requests


@pytest.mark.parametrize(
    "address",
    [
        "10.0.0.3",
        "169.254.169.254",
        "168.63.129.16",
        "::ffff:127.0.0.1",
        "fec0::1",
        "64:ff9b::1",
    ],
)
def test_rejects_any_unsafe_dns_answer(address, mocked_portal):
    queries, requests, _, answers = mocked_portal
    answers[:] = [(PUBLIC_IP, address)]

    with pytest.raises(FetchError, match="^unsafe_address$"):
        SafeFetcher(SOURCE)(SOURCE)

    assert queries == [("portal.example.", 443)]
    assert not requests


def test_retry_after_is_not_retried_as_transient(mocked_portal):
    _, requests, outcomes, _ = mocked_portal
    outcomes.extend([reply(503, {"Retry-After": "180"}), reply(503)])
    with pytest.raises(FetchError, match="^http_503_retry_after$"):
        SafeFetcher(SOURCE)(SOURCE)
    with pytest.raises(FetchError, match="http_503"):
        SafeFetcher(SOURCE)(SOURCE)
    assert len(requests) == 2


def test_firewall_javascript_challenge_stops_without_following_script(mocked_portal):
    _, requests, outcomes, _ = mocked_portal
    outcomes.append(
        reply(307, {"Server": "Sucuri/Cloudproxy", "Content-Type": "text/html"})
    )
    with pytest.raises(FetchError, match="verification_required"):
        SafeFetcher(SOURCE)(SOURCE)
    assert len(requests) == 1


def test_same_host_upgrade_revalidates_each_hop_and_sends_no_cookie(mocked_portal):
    queries, requests, outcomes, answers = mocked_portal
    source = "http://portal.example/root#tab%2Flist"
    answers[:] = [(PUBLIC_IP,), ("1.1.1.1",)]
    outcomes.extend(
        [
            reply(302, {"Location": SOURCE + "/list", "Set-Cookie": "example=session"}),
            reply(),
        ]
    )

    doc = SafeFetcher(source)(source)

    assert doc.url == SOURCE + "/list#tab%2Flist"
    assert doc.content_type == "text/html"
    assert queries == [("portal.example.", 80), ("portal.example.", 443)]
    assert [str(request.url) for request in requests] == [
        "http://8.8.8.8/root",
        "https://1.1.1.1/list",
    ]
    for request in requests:
        assert request.method == "GET"
        assert request.headers["Host"] == "portal.example"
        assert "Cookie" not in request.headers
        assert "Authorization" not in request.headers
        assert request.extensions["sni_hostname"] == "portal.example"


@pytest.mark.parametrize(
    "target, code",
    [
        ("http://169.254.169.254/", "invalid_url"),
        ("https://example.net/private.pdf", "outside_source"),
        ("http://portal.example/start", "outside_source"),
        ("/redirected?token=example", "invalid_url"),
    ],
)
def test_blocked_redirect_does_not_make_second_connection(target, code, mocked_portal):
    queries, requests, outcomes, _ = mocked_portal
    outcomes.append(reply(302, {"Location": target}))

    with pytest.raises(FetchError, match=f"^{code}$"):
        SafeFetcher("http://portal.example/")(SOURCE)

    assert len(queries) == len(requests) == 1


def test_session_cookie_stays_on_https_source_host(mocked_portal):
    _, requests, outcomes, _ = mocked_portal
    outcomes += [
        reply(302, {"Location": "https://portal.example/masuk"}),
        reply(302, {"Location": "https://sso.example/masuk"}),
    ]
    with pytest.raises(FetchError, match="^outside_source$"):
        SafeFetcher("http://portal.example")("http://portal.example/", "sid=rahasia")
    assert [request.url.scheme for request in requests] == ["http", "https"]
    assert "cookie" not in requests[0].headers
    assert requests[1].headers["cookie"] == "sid=rahasia"


def test_dns_is_rechecked_on_relative_redirect(mocked_portal):
    queries, requests, outcomes, answers = mocked_portal
    outcomes.append(reply(302, {"Location": "/next"}))
    answers[:] = [(PUBLIC_IP,), ("127.0.0.1",)]

    with pytest.raises(FetchError, match="^unsafe_address$"):
        SafeFetcher(SOURCE)(SOURCE)

    assert len(queries) == 2
    assert len(requests) == 1


def test_redirect_limit(mocked_portal, monkeypatch):
    queries, requests, outcomes, _ = mocked_portal
    monkeypatch.setattr(transport, "MAX_REDIRECTS", 1)
    outcomes.extend([reply(302, {"Location": "/next"}) for _ in range(2)])

    with pytest.raises(FetchError, match="^invalid_redirect$"):
        SafeFetcher(SOURCE)(SOURCE)

    assert len(queries) == len(requests) == 2


@pytest.mark.parametrize("status", [401, 403])
def test_access_status_remains_visible_without_reading_body(status, mocked_portal):
    _, _, outcomes, _ = mocked_portal
    body = Body(b"access required")
    outcomes.append(reply(status, body=body))

    doc = SafeFetcher(SOURCE)(SOURCE)

    assert doc.status == status
    assert doc.body == b""
    assert body.closed


@pytest.mark.parametrize(
    "headers, code",
    [
        ({"Content-Type": "application/zip"}, "unsupported_content_type"),
        (
            {"Content-Type": "text/html", "Content-Encoding": "gzip"},
            "unsupported_encoding",
        ),
        ({"Content-Type": "text/html", "Content-Length": "5"}, "response_too_large"),
        ({"Content-Type": "text/html"}, "response_too_large"),
    ],
)
def test_rejects_unsupported_or_oversized_content(
    headers, code, mocked_portal, monkeypatch
):
    monkeypatch.setattr(transport, "MAX_BODY_BYTES", 4)
    _, _, outcomes, _ = mocked_portal
    body = Body(b"12", b"34", b"5")
    outcomes.append(reply(headers=headers, body=body))

    with pytest.raises(FetchError, match=f"^{code}$"):
        SafeFetcher(SOURCE)(SOURCE)

    assert body.closed


def test_elapsed_deadline_cancels_response_stream(mocked_portal, monkeypatch):
    class SlowBody(Body):
        async def __aiter__(self):
            yield b"<html>"
            await asyncio.sleep(60)

    monkeypatch.setattr(transport, "TIMEOUT_SECONDS", 0.1)
    _, _, outcomes, _ = mocked_portal
    body = SlowBody()
    outcomes.append(reply(body=body))

    with pytest.raises(FetchError, match="^fetch_timeout$"):
        SafeFetcher(SOURCE)(SOURCE)

    assert body.closed


def test_elapsed_deadline_covers_dns(monkeypatch, mocked_portal):
    _, requests, _, _ = mocked_portal
    finished = Event()

    def getaddrinfo(*args):
        finished.wait(5)
        return []

    monkeypatch.setattr(transport.socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(transport, "TIMEOUT_SECONDS", 0.05)
    try:
        with pytest.raises(FetchError, match="^fetch_timeout$"):
            SafeFetcher(SOURCE)(SOURCE)
    finally:
        finished.set()

    assert not requests


def test_network_error_uses_safe_diagnosis(mocked_portal):
    _, _, outcomes, _ = mocked_portal
    outcomes.append(httpx.ConnectError("trace contains confidential request details"))

    with pytest.raises(FetchError, match="^network_failed$") as exc:
        SafeFetcher(SOURCE)(SOURCE)

    assert exc.value.__suppress_context__


def test_sync_call_from_active_browser_loop(mocked_portal):
    _, _, outcomes, _ = mocked_portal
    outcomes.append(reply(headers={"Content-Type": "text/javascript; charset=utf-8"}))

    async def callback():
        return SafeFetcher(SOURCE)(SOURCE + "/script.js")

    assert asyncio.run(callback()).content_type == "text/javascript"


def test_real_transport_pins_ip_and_verifies_portal_tls(monkeypatch, caplog):
    dials = []

    class NetworkStream(httpcore.AsyncNetworkStream):
        async def aclose(self):
            pass

        async def start_tls(self, ssl_context, server_hostname=None, timeout=None):
            assert server_hostname == "portal.example"
            assert ssl_context.check_hostname
            return self

        async def write(self, buffer, timeout=None):
            if buffer:
                assert buffer.startswith(b"GET /list?view=all HTTP/1.1\r\n")
                assert b"Host: portal.example\r\n" in buffer

        async def read(self, max_bytes, timeout=None):
            return (
                b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 4\r\n"
                b"Set-Cookie: example=private\r\n\r\nlist"
            )

    def getaddrinfo(host, port, family, socktype):
        assert host == "portal.example."
        return [(socket.AF_INET, socktype, socket.IPPROTO_TCP, "", (PUBLIC_IP, port))]

    async def connect_tcp(self, host, port, **kwargs):
        dials.append((host, port))
        return NetworkStream()

    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.example:8181")
    monkeypatch.setattr(transport.socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setattr(httpcore.AnyIOBackend, "connect_tcp", connect_tcp)
    with caplog.at_level(logging.DEBUG):
        doc = SafeFetcher(SOURCE)(SOURCE + "/list?view=all#tab")

    assert dials == [(PUBLIC_IP, 443)]
    assert doc.body == b"list"
    assert "private" not in caplog.text
