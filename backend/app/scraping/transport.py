"""Bounded, same-origin public HTTP fetches for discovery and browser requests."""

import asyncio
import logging
import re
import socket
import zlib
from collections.abc import Mapping
from concurrent.futures import Future, ThreadPoolExecutor
from contextvars import ContextVar
from functools import cache
from http.cookies import CookieError, SimpleCookie
from ipaddress import IPv6Address, ip_address, ip_network
from threading import BoundedSemaphore, Lock, Thread
from urllib.parse import urljoin

import httpx

from app.modules.sources import validate_url
from app.scraping.http_types import Document, FetchError

MAX_REDIRECTS = 5
MAX_URL_LENGTH = 8192
MAX_BODY_BYTES = 8 * 1024 * 1024
TIMEOUT_SECONDS = 15.0
REDIRECT_STATUSES = {301, 302, 303, 307, 308}
CONTENT_TYPES = {
    "application/javascript",
    "application/json",
    "application/pdf",
    "application/wasm",
    "application/x-javascript",
    "application/xhtml+xml",
    "text/css",
    "text/html",
    "text/javascript",
    "text/plain",
    "text/x-component",
}
# An honest crawler name in the usual format. Some portals reject bare product tokens.
USER_AGENT = "Mozilla/5.0 (compatible; eproc-public-discovery/1.0)"
# Public script libraries that portals load from elsewhere. They never receive cookies.
SCRIPT_HOSTS = {
    "ajax.aspnetcdn.com",
    "ajax.googleapis.com",
    "cdn.amcharts.com",
    "cdn.datatables.net",
    "cdn.jsdelivr.net",
    "cdnjs.cloudflare.com",
    "code.jquery.com",
    "maxcdn.bootstrapcdn.com",
    "stackpath.bootstrapcdn.com",
    "unpkg.com",
}
# Registries such as co.id place the owner's name one label deeper.
SECOND_LEVEL = {"ac", "co", "com", "edu", "go", "gov", "mil", "net", "or", "org", "sch"}
# Headers that this client sets itself or that only describe a real browser.
CLIENT_HEADERS = {
    "accept-encoding",
    "connection",
    "content-length",
    "cookie",
    "host",
    "origin",
    "referer",
    "user-agent",
}
CLIENT_HEADER_PREFIXES = ("proxy-", "sec-")
# Java servers repeat the anonymous session in addresses. The cookie already has it.
PATH_SESSION = re.compile(r";jsessionid=[^?#/;]*", re.I)
# A stalled connection usually works on the next try.
FIRST_TRY_SECONDS = 5.0
MAX_COOKIES = 30
MAX_COOKIE_SIZE = 4096
CONTENT_PREFIXES = ("font/", "image/")
# Transition addresses can translate to a different, potentially private destination.
TRANSLATION_NETWORKS = tuple(
    ip_network(prefix)
    for prefix in ("64:ff9b::/96", "64:ff9b:1::/48", "2001::/32", "2002::/16")
)
PLATFORM_ADDRESS = ip_address("168.63.129.16")
_portal_request = ContextVar("portal_request", default=False)


def _filter_http_trace(record: logging.LogRecord) -> bool:
    # HTTP Core's HTTP/1 debug trace includes response headers such as Set-Cookie.
    return not _portal_request.get()


logging.getLogger("httpcore.http11").addFilter(_filter_http_trace)


class _BoundedWorkers:
    def __init__(self, name: str, workers: int = 8):
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix=name)
        self._slots = BoundedSemaphore(workers)

    def submit(self, function, *args) -> Future:
        if not self._slots.acquire(blocking=False):
            raise FetchError("fetch_capacity")
        future = self._pool.submit(function, *args)
        future.add_done_callback(lambda _: self._slots.release())
        return future


# A timed-out libc resolver call may continue, so keep its worker until it finishes.
_resolvers = _BoundedWorkers("portal-dns")
_loop_lock = Lock()


@cache
def _network_loop() -> asyncio.AbstractEventLoop:
    """One background loop lets a check reuse connections, also from browser callbacks."""
    loop = asyncio.new_event_loop()
    Thread(target=loop.run_forever, name="portal-fetch", daemon=True).start()
    return loop


def _checked_url(value: str) -> httpx.URL:
    if not isinstance(value, str) or len(value) > MAX_URL_LENGTH:
        raise FetchError("invalid_url")
    try:
        url = httpx.URL(validate_url(value).original)
        validate_url(str(url))
    except (ValueError, httpx.InvalidURL):
        raise FetchError("invalid_url") from None
    return url


def _check_scope(
    source: httpx.URL, target: httpx.URL, previous: httpx.URL | None
) -> None:
    same_host = source.raw_host.lower() == target.raw_host.lower()
    if previous is not None and previous.scheme == "https" and target.scheme != "https":
        raise FetchError("outside_source")
    if same_host and (
        (source.scheme, source.port) == (target.scheme, target.port)
        or (
            source.scheme == "http"
            and source.port is None
            and target.scheme == "https"
            and target.port is None
        )
    ):
        return
    raise FetchError("outside_source")


def _site(host: str) -> str:
    labels = host.lower().rstrip(".").split(".")
    deeper = len(labels[-1]) == 2 and len(labels) > 2 and labels[-2] in SECOND_LEVEL
    return ".".join(labels[-3 if deeper else -2 :])


def _check_resource(source: httpx.URL, target: httpx.URL, method: str) -> None:
    """Let a page load data from its own site and libraries from known script hosts."""
    try:
        return _check_scope(source, target, None)
    except FetchError:
        if target.scheme != "https" or target.port is not None:
            raise
    host = target.raw_host.decode("ascii").lower()
    if _site(host) == _site(source.raw_host.decode("ascii")):
        return
    if method == "GET" and host in SCRIPT_HOSTS:
        return
    raise FetchError("outside_source")


def _public_address(value: str):
    address = ip_address(value)
    if isinstance(address, IPv6Address):
        if (
            address.scope_id
            or address.is_site_local
            or any(address in network for network in TRANSLATION_NETWORKS)
        ):
            raise FetchError("unsafe_address")
        address = address.ipv4_mapped or address
    if (
        not address.is_global
        or address.is_multicast
        or address.is_reserved
        or address == PLATFORM_ADDRESS
    ):
        raise FetchError("unsafe_address")
    return address


async def _resolve(url: httpx.URL) -> str:
    host = url.raw_host.decode("ascii")
    try:
        address = ip_address(host)
    except ValueError:
        address = None
    if address is not None:
        return str(_public_address(host))
    # An absolute DNS name keeps the resolver from using search suffixes.
    dns_name = host.removesuffix(".") + "."
    pending = _resolvers.submit(
        socket.getaddrinfo,
        dns_name,
        url.port or (443 if url.scheme == "https" else 80),
        socket.AF_UNSPEC,
        socket.SOCK_STREAM,
    )
    try:
        records = await asyncio.wrap_future(pending)
        addresses = [_public_address(record[4][0]) for record in records]
    except (OSError, ValueError):
        raise FetchError("dns_failed") from None
    if not addresses:
        raise FetchError("dns_failed")
    return str(addresses[0])


async def _read_document(url: httpx.URL, response: httpx.Response) -> Document:
    status = response.status_code
    if status in (401, 403):
        return Document(str(url), b"", "", status)
    if status == 503 and "retry-after" in response.headers:
        raise FetchError("http_503_retry_after")
    if status in (502, 503, 504) and "retry-after" not in response.headers:
        raise FetchError(f"http_{status}")
    if status != 200:
        raise FetchError("http_status")
    encoding = response.headers.get("content-encoding", "").strip().lower()
    if encoding not in ("", "identity", "gzip", "deflate"):
        raise FetchError("unsupported_encoding")
    content_type = (
        response.headers.get("content-type", "").partition(";")[0].strip().lower()
    )
    phc_scan = (
        content_type == "image/jpeg"
        and url.host == "phc.co.id"
        and url.path.startswith("/images/")
    )
    if (
        not phc_scan
        and content_type not in CONTENT_TYPES
        and not content_type.startswith(CONTENT_PREFIXES)
    ):
        raise FetchError("unsupported_content_type")
    length = response.headers.get("content-length")
    if length is not None:
        if not length.isascii() or not length.isdecimal():
            raise FetchError("invalid_response")
        declared = length.lstrip("0") or "0"
        limit = str(MAX_BODY_BYTES)
        if len(declared) > len(limit) or int(declared) > MAX_BODY_BYTES:
            raise FetchError("response_too_large")
    body = bytearray()
    # Some servers compress although the request asks for plain content.
    inflate = zlib.decompressobj(47) if encoding in ("gzip", "deflate") else None
    async for chunk in response.aiter_raw():
        if inflate is not None:
            # The limit applies to expanded content, which stops compression bombs.
            try:
                chunk = inflate.decompress(chunk, MAX_BODY_BYTES - len(body) + 1)
            except zlib.error:
                raise FetchError("unsupported_encoding") from None
        if len(body) + len(chunk) > MAX_BODY_BYTES:
            raise FetchError("response_too_large")
        body.extend(chunk)
    if inflate is not None and (not inflate.eof or inflate.unused_data):
        raise FetchError("invalid_response")
    return Document(str(url), bytes(body), content_type, status)


class SafeFetcher:
    def __init__(self, source_url: str):
        self.source = _checked_url(source_url)
        # functools.cache may evaluate a cold entry concurrently. Keep all pooled
        # connections on the same loop, including during parallel startup.
        with _loop_lock:
            self.loop = _network_loop()
        # Anonymous cookies from the source host live only as long as this check.
        self.cookies: dict[str, tuple[str, bool]] = {}
        # A connection is reused only for the same name at the same checked address.
        self.transports: dict[tuple[str, str], httpx.AsyncHTTPTransport] = {}

    def __call__(self, url: str, cookie: str | None = None) -> Document:
        return self._call(self._fetch, url, cookie)

    def resource(
        self,
        method: str,
        url: str,
        body: bytes | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> Document:
        """Load what an anonymous page asks for: scripts and its own data queries."""
        return self._call(self._fetch_resource, method, url, body, headers or {})

    def check_resource(self, method: str, url: str) -> None:
        """Refuse an address outside the page's scope without spending its budget."""
        target = _checked_url(PATH_SESSION.sub("", url))
        _check_resource(self.source, target, method)

    def close(self) -> None:
        self._call(self._close)

    async def _close(self) -> None:
        while self.transports:
            await self.transports.popitem()[1].aclose()

    def _call(self, function, *arguments):
        return asyncio.run_coroutine_threadsafe(
            function(*arguments), self.loop
        ).result()

    def _transport(self, host: str, address: str) -> httpx.AsyncHTTPTransport:
        key = host.lower(), address
        if key not in self.transports:
            # Direct, with certificate verification and without a cookie jar.
            self.transports[key] = httpx.AsyncHTTPTransport(trust_env=False)
        return self.transports[key]

    async def _fetch(self, url: str, cookie: str | None = None) -> Document:
        target = _checked_url(url)
        _check_scope(self.source, target, None)
        return await self._guard(self._fetch_hops(target, cookie), TIMEOUT_SECONDS)

    async def _twice(self, load, first_try: float) -> Document:
        """Repeat a read once, because a portal often answers the second time."""
        try:
            return await self._guard(load(), first_try)
        except FetchError as error:
            if str(error) not in {"fetch_timeout", "network_failed"}:
                raise
        return await self._guard(load())

    async def _fetch_resource(
        self, method: str, url: str, body: bytes | None, headers: Mapping[str, str]
    ) -> Document:
        target = _checked_url(PATH_SESSION.sub("", url))
        _check_resource(self.source, target, method)
        library = _site(target.raw_host.decode("ascii")) != _site(
            self.source.raw_host.decode("ascii")
        )
        sent = {
            name: value
            for name, value in headers.items()
            if not library
            and name.lower() not in CLIENT_HEADERS
            and not name.lower().startswith(CLIENT_HEADER_PREFIXES)
            and value.isascii()
            and value.isprintable()
        }

        def load():
            return self._fetch_hops(target, None, method, body, sent)

        # These public listings can take over 30 s. One bounded read avoids
        # repeatedly interrupting and restarting the same slow database query.
        if (target.host, target.path) in {
            ("eproc.pln.co.id", "/portal/pengumuman_pengadaan/alldata"),
            ("eproc.pln.co.id", "/portal/pengumuman_pengadaan/alldatakhs"),
            (
                "eproc.valeindonesia.co.id",
                "/PTVI.EPROC.WEBAPI/apps/vale/api/admin/announcement/ByIsOpen",
            ),
        }:
            return await self._guard(load(), 75)
        if method == "GET":
            return await self._twice(load, FIRST_TRY_SECONDS)
        return await self._guard(load())

    async def _guard(self, work, seconds: float = TIMEOUT_SECONDS) -> Document:
        token = _portal_request.set(True)
        try:
            async with asyncio.timeout(seconds):
                return await work
        except (TimeoutError, httpx.TimeoutException):
            raise FetchError("fetch_timeout") from None
        except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError):
            raise FetchError("network_failed") from None
        finally:
            _portal_request.reset(token)

    def _remember(self, target: httpx.URL, response: httpx.Response) -> None:
        for header in response.headers.get_list("set-cookie"):
            try:
                parsed = SimpleCookie(header)
            except CookieError:
                continue
            for name, morsel in parsed.items():
                if morsel["max-age"] == "0" or not morsel.value:
                    self.cookies.pop(name, None)
                elif (
                    len(morsel.coded_value) <= MAX_COOKIE_SIZE
                    and len(self.cookies) < MAX_COOKIES
                ):
                    self.cookies[name] = (
                        morsel.coded_value,
                        target.scheme == "https",
                    )

    def _anonymous_cookie(self, target: httpx.URL) -> str:
        return "; ".join(
            f"{name}={value}"
            for name, (value, secure) in self.cookies.items()
            if target.scheme == "https" or not secure
        )

    async def _fetch_hops(
        self,
        target: httpx.URL,
        cookie: str | None = None,
        method: str = "GET",
        body: bytes | None = None,
        page_headers: Mapping[str, str] | None = None,
    ) -> Document:
        resource = page_headers is not None
        for hop in range(MAX_REDIRECTS + 1):
            address = await _resolve(target)
            headers = {
                "Host": target.netloc.decode("ascii"),
                "Accept-Encoding": "identity",
                "User-Agent": USER_AGENT,
                **(page_headers or {}),
            }
            own_host = target.raw_host.lower() == self.source.raw_host.lower()
            if resource and own_host:
                headers["Referer"] = str(self.source.copy_with(fragment=None))
                if method == "POST":
                    headers["Origin"] = f"{target.scheme}://{headers['Host']}"
            # Scope checks keep every hop on the source host. Never send it in clear text.
            if cookie and target.scheme == "https":
                headers["Cookie"] = cookie
            elif not cookie and own_host:
                if anonymous := self._anonymous_cookie(target):
                    headers["Cookie"] = anonymous
            request = httpx.Request(
                method,
                target.copy_with(host=address, fragment=None),
                headers=headers,
                content=body,
                extensions={
                    "sni_hostname": target.raw_host.decode("ascii").removesuffix(".")
                },
            )
            transport = self._transport(headers["Host"], address)
            response = await transport.handle_async_request(request)
            try:
                # A vendor session must never mix with anonymous cookies.
                if not cookie and own_host and target.scheme == "https":
                    self._remember(target, response)
                if response.status_code not in REDIRECT_STATUSES:
                    return await _read_document(target, response)
                if method != "GET":
                    raise FetchError("invalid_redirect")
                location = response.headers.get("location")
                if (
                    not location
                    and response.status_code == 307
                    and response.headers.get("server", "").lower().startswith("sucuri/")
                ):
                    raise FetchError("verification_required")
                if not location or hop == MAX_REDIRECTS:
                    raise FetchError("invalid_redirect")
                if len(location) > MAX_URL_LENGTH or any(
                    ord(char) < 32 or 127 <= ord(char) <= 159 for char in location
                ):
                    raise FetchError("invalid_redirect")
                next_url = _checked_url(urljoin(str(target), location))
                if resource:
                    _check_resource(self.source, next_url, method)
                else:
                    _check_scope(self.source, next_url, target)
                fragment = str(target).partition("#")[2]
                if "#" not in location and fragment:
                    next_url = next_url.copy_with(fragment=fragment)
                target = next_url
            finally:
                await response.aclose()
        raise FetchError("invalid_redirect")
