"""Bounded, same-origin public HTTP fetches for discovery and browser requests."""

import asyncio
import logging
import socket
from concurrent.futures import Future, ThreadPoolExecutor
from contextvars import ContextVar
from ipaddress import IPv6Address, ip_address, ip_network
from threading import BoundedSemaphore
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
}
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
# Sync browser callbacks already run on a thread with an active asyncio loop.
_fetchers = _BoundedWorkers("portal-fetch")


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
    if status != 200:
        raise FetchError("http_status")
    encoding = response.headers.get("content-encoding", "").strip().lower()
    if encoding not in ("", "identity"):
        raise FetchError("unsupported_encoding")
    content_type = (
        response.headers.get("content-type", "").partition(";")[0].strip().lower()
    )
    if content_type not in CONTENT_TYPES and not content_type.startswith(
        CONTENT_PREFIXES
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
    async for chunk in response.aiter_raw():
        if len(body) + len(chunk) > MAX_BODY_BYTES:
            raise FetchError("response_too_large")
        body.extend(chunk)
    return Document(str(url), bytes(body), content_type, status)


class SafeFetcher:
    def __init__(self, source_url: str):
        self.source = _checked_url(source_url)

    def __call__(self, url: str, cookie: str | None = None) -> Document:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            running_loop = False
        else:
            running_loop = True
        if running_loop:
            return _fetchers.submit(self._run, url, cookie).result()
        return self._run(url, cookie)

    def _run(self, url: str, cookie: str | None = None) -> Document:
        return asyncio.run(self._fetch(url, cookie))

    async def _fetch(self, url: str, cookie: str | None = None) -> Document:
        target = _checked_url(url)
        _check_scope(self.source, target, None)
        token = _portal_request.set(True)
        try:
            async with asyncio.timeout(TIMEOUT_SECONDS):
                return await self._fetch_hops(target, cookie)
        except (TimeoutError, httpx.TimeoutException):
            raise FetchError("fetch_timeout") from None
        except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError):
            raise FetchError("network_failed") from None
        finally:
            _portal_request.reset(token)

    async def _fetch_hops(
        self, target: httpx.URL, cookie: str | None = None
    ) -> Document:
        for hop in range(MAX_REDIRECTS + 1):
            address = await _resolve(target)
            headers = {
                "Host": target.netloc.decode("ascii"),
                "Accept-Encoding": "identity",
                "User-Agent": "eproc-public-discovery/1.0",
            }
            # Scope checks keep every hop on the source host. Never send it in clear text.
            if cookie and target.scheme == "https":
                headers["Cookie"] = cookie
            request = httpx.Request(
                "GET",
                target.copy_with(host=address, fragment=None),
                headers=headers,
                extensions={
                    "sni_hostname": target.raw_host.decode("ascii").removesuffix(".")
                },
            )
            # Each hop uses a new direct transport with certificate verification and no cookie jar.
            async with httpx.AsyncHTTPTransport(trust_env=False) as transport:
                response = await transport.handle_async_request(request)
                try:
                    if response.status_code not in REDIRECT_STATUSES:
                        return await _read_document(target, response)
                    location = response.headers.get("location")
                    if not location or hop == MAX_REDIRECTS:
                        raise FetchError("invalid_redirect")
                    if len(location) > MAX_URL_LENGTH or any(
                        ord(char) < 32 or 127 <= ord(char) <= 159 for char in location
                    ):
                        raise FetchError("invalid_redirect")
                    next_url = _checked_url(urljoin(str(target), location))
                    _check_scope(self.source, next_url, target)
                    fragment = str(target).partition("#")[2]
                    if "#" not in location and fragment:
                        next_url = next_url.copy_with(fragment=fragment)
                    target = next_url
                finally:
                    await response.aclose()
        raise FetchError("invalid_redirect")
