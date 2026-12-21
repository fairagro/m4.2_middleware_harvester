"""Unit tests for GenericPlugin orchestration helpers."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import ClassVar, override
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from rdflib import Graph

import middleware.generic.plugin as plugin_mod
import middleware.generic.protocol.xml as _register_xml
import middleware.parsing.register_builtin_parsers as _register_parsers
import middleware.payload.register_builtin_mappers as _register_builtin_mappers
from middleware.contracts.errors import RecordProcessingError, SkippedRecord
from middleware.contracts.nice_http_client import NiceHttpClient, NiceHttpClientConfig
from middleware.contracts.plugin_base import HarvestedArc
from middleware.generic.config import Config
from middleware.generic.plugin import GenericPlugin
from middleware.generic.protocol.protocol import Protocol, ProtocolTypeConfig
from middleware.parsing.discovery import DiscoveryResult, JsonLdDiscoveryResult, UrlDiscoveryResult
from middleware.parsing.errors import ParserError
from middleware.parsing.parser.parser import PayloadParser
from middleware.parsing.parser_config import ParserConfig
from middleware.payload.kinds import PayloadKind
from middleware.payload.mapper_config import MapperConfig
from middleware.payload.parsed_payload import ParsedPayload

_ = (_register_parsers, _register_xml, _register_builtin_mappers)


def _config(**overrides: object) -> Config:
    raw: dict[str, object] = {
        "protocol": {"xml": {"entry_url": "https://example.org/sitemap.xml"}},
    }
    raw.update(overrides)
    return Config.model_validate(raw)


def _type_config(**overrides: object) -> ProtocolTypeConfig:
    return _config(**overrides).effective_protocol.type_config


def _parser_config() -> ParserConfig:
    return ParserConfig.model_validate({"html_jsonld": {"allowed_context_url": "https://schema.org/"}})


def _patch_nice_http(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    mock_client = MagicMock()
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)
    monkeypatch.setattr(plugin_mod, "NiceHttpClient", MagicMock(return_value=mock_client))
    return mock_client


def test_create_mapper_accepts_mods_general() -> None:
    """Generic must resolve MappingContext DataMappers (not only LinkedDataMapper)."""
    mapper = GenericPlugin.create_mapper(
        _config(),
        MapperConfig.model_validate({"mods_general": {}}),
    )
    assert mapper.accepts == PayloadKind.mods_record


def test_create_mapper_still_accepts_schema_org_general() -> None:
    mapper = GenericPlugin.create_mapper(
        _config(),
        MapperConfig.model_validate({"schema_org_general": {}}),
    )
    assert mapper.accepts == PayloadKind.rdf_graph


@pytest.mark.asyncio
async def test_get_expected_datasets_soft_none_on_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    class _BoomProtocol(Protocol):
        @override
        async def get_expected_count(self) -> int | None:
            raise RuntimeError("boom")

        @override
        async def _discover(self, client: NiceHttpClient) -> AsyncGenerator[DiscoveryResult, None]:
            _ = client
            if False:  # pragma: no cover  # noqa: make this an async generator
                yield UrlDiscoveryResult("")

    plugin = GenericPlugin(_config(), MapperConfig.model_validate({"schema_org_general": {}}), _parser_config())
    plugin.create_protocol = MagicMock(return_value=_BoomProtocol(_type_config(), MagicMock()))  # type: ignore[method-assign]
    _patch_nice_http(monkeypatch)

    assert await plugin.get_expected_datasets() is None


@pytest.mark.asyncio
async def test_process_result_parser_error_stays_record_scoped() -> None:
    """ParserError (HarvesterError, not GenericError) must become RecordProcessingError."""

    class _FailingParser(PayloadParser):
        produces: ClassVar[PayloadKind] = PayloadKind.rdf_graph

        @override
        async def parse(
            self,
            discovery_result: DiscoveryResult,
            client: NiceHttpClient | None,
            config: object,
        ) -> ParsedPayload:
            _ = discovery_result, client, config
            raise ParserError("No JSON-LD blocks found")

    plugin = GenericPlugin(_config(), MapperConfig.model_validate({"schema_org_general": {}}), _parser_config())
    plugin._parser_cls = _FailingParser  # noqa: SLF001

    outcomes = await plugin._process_result(UrlDiscoveryResult("https://example.org/a"), MagicMock())  # noqa: SLF001
    assert len(outcomes) == 1
    assert isinstance(outcomes[0], RecordProcessingError)
    assert "Failed to parse" in str(outcomes[0])
    assert isinstance(outcomes[0].original_error, ParserError)


@pytest.mark.asyncio
async def test_run_parser_error_does_not_abort_repository(monkeypatch: pytest.MonkeyPatch) -> None:
    """A ParserError on one unit must not escape the pipeline as a TaskGroup failure."""

    class _TwoProtocol(Protocol):
        @override
        async def _discover(self, client: NiceHttpClient) -> AsyncGenerator[DiscoveryResult, None]:
            _ = client
            yield UrlDiscoveryResult("https://example.org/bad")
            yield UrlDiscoveryResult("https://example.org/good")

    class _SelectiveParser(PayloadParser):
        produces: ClassVar[PayloadKind] = PayloadKind.rdf_graph

        @override
        async def parse(
            self,
            discovery_result: DiscoveryResult,
            client: NiceHttpClient | None,
            config: object,
        ) -> ParsedPayload:
            _ = client, config
            if discovery_result.identifier.endswith("/bad"):
                raise ParserError("No JSON-LD blocks found")
            return ParsedPayload(
                kind=PayloadKind.rdf_graph,
                value=Graph(),
                identifier=discovery_result.identifier,
            )

    stub_mapper = MagicMock()
    stub_mapper.accepts = PayloadKind.rdf_graph
    stub_mapper.map.return_value = [HarvestedArc(arc_json="mapped:arc")]

    plugin = GenericPlugin(_config(), MapperConfig.model_validate({"schema_org_general": {}}), _parser_config())
    plugin.create_protocol = MagicMock(return_value=_TwoProtocol(_type_config(), MagicMock()))  # type: ignore[method-assign]
    plugin._parser_cls = _SelectiveParser  # noqa: SLF001
    plugin._mapper = stub_mapper  # noqa: SLF001
    _patch_nice_http(monkeypatch)

    results = [item async for item in plugin.run()]
    # Default worker_tasks > 1: completion order is non-deterministic.
    errors = [r for r in results if isinstance(r, RecordProcessingError)]
    arcs = [r for r in results if isinstance(r, HarvestedArc)]
    assert len(errors) == 1
    assert len(arcs) == 1
    assert "Failed to parse" in str(errors[0])
    assert arcs[0] == HarvestedArc(arc_json="mapped:arc", source_url="https://example.org/good")


@pytest.mark.asyncio
async def test_process_result_kind_mismatch_yields_error() -> None:
    class _StubParser(PayloadParser):
        produces: ClassVar[PayloadKind] = PayloadKind.rdf_graph

        @override
        async def parse(
            self,
            discovery_result: DiscoveryResult,
            client: NiceHttpClient | None,
            config: object,
        ) -> ParsedPayload:
            _ = client, config
            return ParsedPayload(kind=PayloadKind.rdf_graph, value=Graph(), identifier=discovery_result.identifier)

    plugin = GenericPlugin(_config(), MapperConfig.model_validate({"schema_org_general": {}}), _parser_config())
    # Runtime kind check: mapper accepts differs from the payload kind (rdf_graph).
    stub_mapper = MagicMock()
    stub_mapper.accepts = object()
    plugin._mapper = stub_mapper  # noqa: SLF001
    plugin._parser_cls = _StubParser  # noqa: SLF001

    outcomes = await plugin._process_result(UrlDiscoveryResult("https://example.org/a"), MagicMock())  # noqa: SLF001
    assert len(outcomes) == 1
    assert isinstance(outcomes[0], RecordProcessingError)
    assert "incompatible" in str(outcomes[0])


@pytest.mark.asyncio
async def test_run_yields_harvested_arc_on_success(monkeypatch: pytest.MonkeyPatch) -> None:
    class _OkProtocol(Protocol):
        @override
        async def _discover(self, client: NiceHttpClient) -> AsyncGenerator[DiscoveryResult, None]:
            _ = client
            yield UrlDiscoveryResult("https://example.org/dataset/1")

    class _OkParser(PayloadParser):
        produces: ClassVar[PayloadKind] = PayloadKind.rdf_graph

        @override
        async def parse(
            self,
            discovery_result: DiscoveryResult,
            client: NiceHttpClient | None,
            config: object,
        ) -> ParsedPayload:
            _ = client, config
            return ParsedPayload(
                kind=PayloadKind.rdf_graph,
                value=Graph(),
                identifier=discovery_result.identifier,
            )

    stub_mapper = MagicMock()
    stub_mapper.accepts = PayloadKind.rdf_graph
    stub_mapper.map.return_value = [HarvestedArc(arc_json="mapped:arc")]

    plugin = GenericPlugin(_config(), MapperConfig.model_validate({"schema_org_general": {}}), _parser_config())
    plugin.create_protocol = MagicMock(return_value=_OkProtocol(_type_config(), MagicMock()))  # type: ignore[method-assign]
    plugin._parser_cls = _OkParser  # noqa: SLF001
    plugin._mapper = stub_mapper  # noqa: SLF001
    _patch_nice_http(monkeypatch)

    results = [item async for item in plugin.run()]
    assert results == [HarvestedArc(arc_json="mapped:arc", source_url="https://example.org/dataset/1")]
    stub_mapper.map.assert_called_once()


@pytest.mark.asyncio
async def test_process_jsonld_http_identifier_sets_source_url() -> None:
    class _StubParser(PayloadParser):
        produces: ClassVar[PayloadKind] = PayloadKind.rdf_graph

        @override
        async def parse(
            self,
            discovery_result: DiscoveryResult,
            client: NiceHttpClient | None,
            config: object,
        ) -> ParsedPayload:
            _ = client, config
            return ParsedPayload(
                kind=PayloadKind.rdf_graph,
                value=Graph(),
                identifier=discovery_result.identifier,
            )

    stub_mapper = MagicMock()
    stub_mapper.accepts = PayloadKind.rdf_graph
    stub_mapper.map.return_value = [HarvestedArc(arc_json="mapped:dcat")]

    plugin = GenericPlugin(_config(), MapperConfig.model_validate({"ckanext_dcat": {}}), _parser_config())
    plugin._parser_cls = _StubParser  # noqa: SLF001
    plugin._mapper = stub_mapper  # noqa: SLF001

    dataset_iri = "https://catalog.example.org/dataset/42"
    outcomes = await plugin._process_result(  # noqa: SLF001
        JsonLdDiscoveryResult(identifier=dataset_iri, payload={"@id": dataset_iri}),
        MagicMock(),
    )
    assert outcomes == [HarvestedArc(arc_json="mapped:dcat", source_url=dataset_iri)]
    context = stub_mapper.map.call_args.args[1]
    assert context.source_url == dataset_iri


@pytest.mark.asyncio
async def test_process_jsonld_opaque_identifier_leaves_source_url_none() -> None:
    class _StubParser(PayloadParser):
        produces: ClassVar[PayloadKind] = PayloadKind.rdf_graph

        @override
        async def parse(
            self,
            discovery_result: DiscoveryResult,
            client: NiceHttpClient | None,
            config: object,
        ) -> ParsedPayload:
            _ = client, config
            return ParsedPayload(
                kind=PayloadKind.rdf_graph,
                value=Graph(),
                identifier=discovery_result.identifier,
            )

    stub_mapper = MagicMock()
    stub_mapper.accepts = PayloadKind.rdf_graph
    stub_mapper.map.return_value = [HarvestedArc(arc_json="mapped:regal")]

    plugin = GenericPlugin(_config(), MapperConfig.model_validate({"regal_general": {}}), _parser_config())
    plugin._parser_cls = _StubParser  # noqa: SLF001
    plugin._mapper = stub_mapper  # noqa: SLF001

    outcomes = await plugin._process_result(  # noqa: SLF001
        JsonLdDiscoveryResult(
            identifier="frl:123",
            payload={"@id": "frl:123"},
            harvest_source_id="native-1",
        ),
        MagicMock(),
    )
    assert outcomes == [HarvestedArc(arc_json="mapped:regal", source_url=None)]
    context = stub_mapper.map.call_args.args[1]
    assert context.source_url is None
    assert context.harvest_source_id == "native-1"


@pytest.mark.asyncio
async def test_run_forwards_skipped_record_from_protocol(monkeypatch: pytest.MonkeyPatch) -> None:
    class _SkipProtocol:
        async def discover(self) -> AsyncGenerator[SkippedRecord, None]:  # noqa: PLR6301
            yield SkippedRecord(
                "Duplicate discovery entry skipped: https://example.org/dataset/dup",
                "https://example.org/dataset/dup",
            )

        async def get_expected_count(self) -> int | None:  # noqa: PLR6301
            return None

    plugin = GenericPlugin(_config(), MapperConfig.model_validate({"schema_org_general": {}}), _parser_config())
    plugin.create_protocol = MagicMock(return_value=_SkipProtocol())  # type: ignore[method-assign]
    _patch_nice_http(monkeypatch)

    results = [item async for item in plugin.run()]
    assert len(results) == 1
    assert isinstance(results[0], SkippedRecord)
    assert "Duplicate discovery entry" in str(results[0])


@pytest.mark.asyncio
async def test_run_empty_discovery_exits_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    class _EmptyProtocol:
        async def discover(self) -> AsyncGenerator[DiscoveryResult, None]:  # noqa: PLR6301
            if False:  # pragma: no cover  # noqa: make this an async generator
                yield UrlDiscoveryResult("")

        async def get_expected_count(self) -> int | None:  # noqa: PLR6301
            return 0

    plugin = GenericPlugin(_config(), MapperConfig.model_validate({"schema_org_general": {}}), _parser_config())
    plugin.create_protocol = MagicMock(return_value=_EmptyProtocol())  # type: ignore[method-assign]
    _patch_nice_http(monkeypatch)

    results = [item async for item in plugin.run()]
    assert results == []


def _stub_parse_and_map(plugin: GenericPlugin) -> None:
    class _StubParser(PayloadParser):
        produces: ClassVar[PayloadKind] = PayloadKind.rdf_graph

        @override
        async def parse(
            self,
            discovery_result: DiscoveryResult,
            client: NiceHttpClient | None,
            config: object,
        ) -> ParsedPayload:
            _ = client, config
            return ParsedPayload(
                kind=PayloadKind.rdf_graph,
                value=Graph(),
                identifier=discovery_result.identifier,
            )

    stub_mapper = MagicMock()
    stub_mapper.accepts = PayloadKind.rdf_graph
    stub_mapper.map.return_value = [HarvestedArc(arc_json="mapped:arc")]
    plugin._parser_cls = _StubParser  # noqa: SLF001
    plugin._mapper = stub_mapper  # noqa: SLF001


def _mock_http_factory(monkeypatch: pytest.MonkeyPatch) -> list[MagicMock]:
    clients: list[MagicMock] = []

    def factory(_config: object) -> MagicMock:
        client = MagicMock()
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=None)
        clients.append(client)
        return client

    monkeypatch.setattr(plugin_mod, "NiceHttpClient", factory)
    return clients


@pytest.mark.asyncio
async def test_solr_first_page_is_fetched_once_across_count_and_harvest(monkeypatch: pytest.MonkeyPatch) -> None:
    requests: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        return httpx.Response(
            200,
            json={"response": {"numFound": 1, "start": 0, "docs": [{"id": "obj-1"}]}},
        )

    transport = httpx.MockTransport(handler)

    def factory(config: NiceHttpClientConfig, transport: httpx.AsyncBaseTransport | None = None) -> NiceHttpClient:
        _ = transport
        return NiceHttpClient(config, transport=injected)

    injected = transport
    monkeypatch.setattr(plugin_mod, "NiceHttpClient", factory)

    plugin = GenericPlugin(
        _config(
            protocol={
                "http": {"respect_robots_txt": False, "max_requests_per_second": None},
                "mycore_solr": {"entry_url": "https://example.org/servlets/solr/select", "page_size": 10},
            },
            worker_tasks=1,
        ),
        MapperConfig.model_validate({"schema_org_general": {}}),
        _parser_config(),
    )
    _stub_parse_and_map(plugin)

    harvest = plugin.run()
    assert await plugin.get_expected_datasets() == 1
    results = [item async for item in harvest]

    assert len(requests) == 1
    assert "start=0" in requests[0]
    arcs = [item for item in results if isinstance(item, HarvestedArc)]
    assert len(arcs) == 1


@pytest.mark.asyncio
async def test_count_failure_closes_client_and_same_harvest_still_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    class _BoomProtocol:
        async def get_expected_count(self) -> int | None:  # noqa: PLR6301
            raise RuntimeError("boom")

        async def discover(self) -> AsyncGenerator[DiscoveryResult, None]:  # noqa: PLR6301
            if False:  # pragma: no cover  # noqa: make this an async generator
                yield UrlDiscoveryResult("")

    class _OkProtocol:
        async def discover(self) -> AsyncGenerator[DiscoveryResult, None]:  # noqa: PLR6301
            yield UrlDiscoveryResult("https://example.org/a")

        async def get_expected_count(self) -> int | None:  # noqa: PLR6301
            return 1

    protocols: list[object] = [_BoomProtocol(), _OkProtocol()]
    clients = _mock_http_factory(monkeypatch)
    plugin = GenericPlugin(_config(), MapperConfig.model_validate({"schema_org_general": {}}), _parser_config())
    plugin.create_protocol = MagicMock(side_effect=lambda *_args, **_kwargs: protocols.pop(0))  # type: ignore[method-assign]
    _stub_parse_and_map(plugin)

    harvest = plugin.run()
    assert await plugin.get_expected_datasets() is None
    assert clients[0].__aexit__.await_count == 1
    results = [item async for item in harvest]
    assert len(clients) == 2
    arcs = [item for item in results if isinstance(item, HarvestedArc)]
    assert arcs == [HarvestedArc(arc_json="mapped:arc", source_url="https://example.org/a")]


@pytest.mark.asyncio
async def test_aclose_before_iteration_closes_count_client(monkeypatch: pytest.MonkeyPatch) -> None:
    class _CountProtocol:
        async def get_expected_count(self) -> int | None:  # noqa: PLR6301
            return 4

        async def discover(self) -> AsyncGenerator[DiscoveryResult, None]:  # noqa: PLR6301
            if False:  # pragma: no cover  # noqa: make this an async generator
                yield UrlDiscoveryResult("")

    clients = _mock_http_factory(monkeypatch)
    plugin = GenericPlugin(_config(), MapperConfig.model_validate({"schema_org_general": {}}), _parser_config())
    plugin.create_protocol = MagicMock(return_value=_CountProtocol())  # type: ignore[method-assign]

    harvest = plugin.run()
    assert await plugin.get_expected_datasets() == 4
    await harvest.aclose()

    assert len(clients) == 1
    assert clients[0].__aexit__.await_count == 1
