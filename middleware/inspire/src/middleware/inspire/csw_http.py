"""Response-size cap for OWSLib CSW calls.

OWSLib issues its HTTP calls through ``requests`` with no hook for a body limit and reads whole responses
into memory. :class:`BodyLimitedCatalogueServiceWeb` sets a per-thread limit around each OWSLib operation, and a
small shim installed on ``owslib.util.requests`` streams the response and fails once the decoded body exceeds it.
Calls made with no limit set pass straight through to ``requests``.
"""

import threading
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

import requests
from owslib import util as owslib_util  # type: ignore[import-untyped]
from owslib.catalogue.csw2 import CatalogueServiceWeb  # type: ignore[import-untyped]

from middleware.contracts.nice_http_client import ResponseBodyTooLargeError

_CHUNK_SIZE = 65_536
_state = threading.local()


@contextmanager
def _body_limit(limit: int) -> Generator[None]:
    """Apply ``limit`` to every OWSLib HTTP call made by this thread inside the block."""
    previous = getattr(_state, "limit", None)
    _state.limit = limit
    try:
        yield
    finally:
        _state.limit = previous


def _request_with_limit(method: str, url: str, **kwargs: Any) -> requests.Response:
    """Send a request, streaming the body when a limit is set for this thread."""
    limit: int | None = getattr(_state, "limit", None)
    if limit is None:
        return requests.request(method, url, **kwargs)
    kwargs["stream"] = True
    with requests.request(method, url, **kwargs) as response:
        raw_length = response.headers.get("Content-Length", "")
        if raw_length.isdigit() and int(raw_length) > limit:
            raise ResponseBodyTooLargeError(url, limit, content_length=int(raw_length))
        chunks: list[bytes] = []
        total = 0
        for chunk in response.iter_content(_CHUNK_SIZE):
            total += len(chunk)
            if total > limit:
                raise ResponseBodyTooLargeError(url, limit, bytes_read=total)
            chunks.append(chunk)
        response._content = b"".join(chunks)  # noqa: SLF001  # pylint: disable=protected-access
        response._content_consumed = True  # noqa: SLF001  # pylint: disable=protected-access
    return response


class _LimitedRequests:
    """Stand-in for the ``requests`` module inside ``owslib.util`` (``request`` and ``post`` are capped)."""

    def __getattr__(self, name: str) -> Any:
        return getattr(requests, name)

    @staticmethod
    def request(method: str, url: str, **kwargs: Any) -> requests.Response:
        """Capped ``requests.request``."""
        return _request_with_limit(method, url, **kwargs)

    @staticmethod
    def post(url: str, data: Any = None, json: Any = None, **kwargs: Any) -> requests.Response:
        """Capped ``requests.post``."""
        return _request_with_limit("post", url, data=data, json=json, **kwargs)


def _install_shim() -> None:
    if not isinstance(owslib_util.requests, _LimitedRequests):
        owslib_util.requests = _LimitedRequests()


class BodyLimitedCatalogueServiceWeb(CatalogueServiceWeb):
    """``CatalogueServiceWeb`` that refuses response bodies larger than ``max_response_body_bytes``."""

    def __init__(self, *args: Any, max_response_body_bytes: int, **kwargs: Any) -> None:
        """Install the shim, remember the cap, and fetch capabilities under it."""
        _install_shim()
        self.max_response_body_bytes = max_response_body_bytes
        with _body_limit(max_response_body_bytes):
            super().__init__(*args, **kwargs)

    def getrecords2(self, *args: Any, **kwargs: Any) -> None:
        """GetRecords under the body cap.

        ``_invoke`` picks the endpoint from its caller's name, so the cap wraps ``getrecords2`` and leaves
        ``_invoke`` untouched.
        """
        with _body_limit(self.max_response_body_bytes):
            super().getrecords2(*args, **kwargs)
