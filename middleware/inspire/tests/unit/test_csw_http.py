"""Unit tests for the CSW response-size cap (OWSLib has no body limit of its own)."""

from __future__ import annotations

import gzip
import http.server
import threading
from collections.abc import Iterator

import pytest

from middleware.contracts.nice_http_client import ResponseBodyTooLargeError
from middleware.inspire.config import Config
from middleware.inspire.csw_http import BodyLimitedCatalogueServiceWeb

_EMPTY_RESULTS = (
    b'<?xml version="1.0"?><csw:GetRecordsResponse xmlns:csw="http://www.opengis.net/cat/csw/2.0.2">'
    b'<csw:SearchStatus timestamp="2026-01-01T00:00:00"/>'
    b'<csw:SearchResults numberOfRecordsMatched="0" numberOfRecordsReturned="0" nextRecord="0"/>'
    b"</csw:GetRecordsResponse>"
)


class _Handler(http.server.BaseHTTPRequestHandler):
    """Serves ``server.body`` chunked, or gzip-compressed when ``server.gzip`` is set."""

    def log_message(self, *args: object) -> None:  # silence test output
        pass

    def do_POST(self) -> None:  # noqa: N802 — GetRecords is a POST
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self._respond()

    def do_GET(self) -> None:  # noqa: N802
        self._respond()

    def _respond(self) -> None:
        body: bytes = self.server.body  # type: ignore[attr-defined]
        self.send_response(200)
        self.send_header("Content-Type", "application/xml")
        if self.server.gzip:  # type: ignore[attr-defined]
            body = gzip.compress(body)
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def csw_server() -> Iterator[http.server.HTTPServer]:
    server = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    server.body = _EMPTY_RESULTS  # type: ignore[attr-defined]
    server.gzip = False  # type: ignore[attr-defined]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()


def _url(server: http.server.HTTPServer) -> str:
    return f"http://127.0.0.1:{server.server_port}/csw"


def test_config_defaults_response_cap_to_32_mib() -> None:
    assert Config.model_validate({"csw_url": "https://example.org/csw"}).max_response_body_bytes == 33_554_432


def test_response_within_cap_is_parsed(csw_server: http.server.HTTPServer) -> None:
    csw = BodyLimitedCatalogueServiceWeb(_url(csw_server), skip_caps=True, max_response_body_bytes=10_000)
    csw.getrecords2(maxrecords=1)
    assert csw.results["matches"] == 0


def test_oversized_response_fails_with_clear_error(csw_server: http.server.HTTPServer) -> None:
    csw_server.body = _EMPTY_RESULTS + b" " * 20_000  # type: ignore[attr-defined]
    csw = BodyLimitedCatalogueServiceWeb(_url(csw_server), skip_caps=True, max_response_body_bytes=5_000)
    with pytest.raises(ResponseBodyTooLargeError, match="exceeds limit of 5000 bytes"):
        csw.getrecords2(maxrecords=1)


def test_cap_applies_to_decompressed_body(csw_server: http.server.HTTPServer) -> None:
    csw_server.body = _EMPTY_RESULTS + b" " * 200_000  # type: ignore[attr-defined]
    csw_server.gzip = True  # type: ignore[attr-defined]
    csw = BodyLimitedCatalogueServiceWeb(_url(csw_server), skip_caps=True, max_response_body_bytes=50_000)
    with pytest.raises(ResponseBodyTooLargeError):
        csw.getrecords2(maxrecords=1)
