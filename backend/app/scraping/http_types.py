"""Boundaries shared by the HTTP client, browser and offline portal fixtures."""

from dataclasses import dataclass


class FetchError(Exception):
    """A safe diagnosis that may be shown outside the worker."""


@dataclass(frozen=True)
class Document:
    url: str
    body: bytes
    content_type: str
    status: int = 200
    authenticated: bool = False

    @property
    def text(self) -> str:
        try:
            return self.body.decode("utf-8-sig")
        except UnicodeDecodeError:
            return self.body.decode("windows-1252", errors="replace")
