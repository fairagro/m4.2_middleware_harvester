"""Generic harvest plugin: Protocol → PayloadParser → DataMapper."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import AsyncExitStack
from dataclasses import replace
from types import TracebackType
from typing import cast, overload

import httpx

import middleware.parsing.register_builtin_parsers as _register_builtin_parsers
from middleware.contracts.errors import HarvesterError, RecordProcessingError, SkippedRecord
from middleware.contracts.nice_http_client import NiceHttpClient
from middleware.contracts.plugin_base import HarvestedArc
from middleware.generic.config import Config
from middleware.generic.errors import GenericError, GenericProtocolError
from middleware.generic.pipeline import PipelineResult, ResultsQueueHook, run_bounded_pipeline
from middleware.generic.protocol import (
    dcat_ap as _register_dcat_ap_protocol,
    mycore_rest as _register_mycore_rest_protocol,
    mycore_solr as _register_mycore_solr_protocol,
    pubplant_json_array as _register_pubplant_json_array_protocol,
    regal_find as _register_regal_find_protocol,
    xml as _register_xml_protocol,
)
from middleware.generic.protocol.protocol import Protocol, ProtocolType
from middleware.parsing.discovery import DiscoveryResult, JsonLdDiscoveryResult, UrlDiscoveryResult
from middleware.parsing.errors import ParserError
from middleware.parsing.parser.parser import PayloadParser
from middleware.parsing.parser_config import ParserConfig
from middleware.payload import register_builtin_mappers as _register_builtin_mappers
from middleware.payload.data_mapper import DataMapper
from middleware.payload.linked_data_mapper import MappingContext
from middleware.payload.mapper_config import MapperConfig, MapperType
from middleware.payload.mapping_context import as_source_url

_ = (
    _register_builtin_parsers,
    _register_xml_protocol,
    _register_mycore_solr_protocol,
    _register_mycore_rest_protocol,
    _register_dcat_ap_protocol,
    _register_pubplant_json_array_protocol,
    _register_regal_find_protocol,
    _register_builtin_mappers,
)

logger = logging.getLogger(__name__)


class GenericPlugin:
    """Stateful generic plugin (structurally satisfies ``Plugin``)."""

    def __init__(self, config: Config, mapper_config: MapperConfig, parser_config: ParserConfig) -> None:
        """Initialize with plugin + repository mapper/parser configuration."""
        self._config = config
        self._parser_config = parser_config
        self._mapper: DataMapper[MappingContext] = self.create_mapper(config, mapper_config)
        self._parser_cls: type[PayloadParser] = self.create_parser_class(parser_config)
        self._pending_harvest: _PendingHarvest | None = None
        self._shared_client: NiceHttpClient | None = None
        self._shared_protocol: Protocol | None = None
        self._exit_stack: AsyncExitStack | None = None
        if self._parser_cls.produces != self._mapper.accepts:
            raise ValueError(
                f"parser {parser_config.type} produces {self._parser_cls.produces!r}, "
                f"but mapper accepts {self._mapper.accepts!r}"
            )

    @staticmethod
    def create_protocol(config: Config, client: NiceHttpClient) -> Protocol:
        """Create the Protocol implementation for the configured protocol type."""
        protocol_cfg = config.effective_protocol
        try:
            protocol_cls = Protocol.registry[protocol_cfg.protocol_type]
        except KeyError as exc:
            raise ValueError(f"Unsupported protocol type: {protocol_cfg.protocol_type}") from exc
        return protocol_cls(protocol_cfg.type_config, client)

    @staticmethod
    def create_parser_class(parser_config: ParserConfig) -> type[PayloadParser]:
        """Resolve the PayloadParser implementation for the configured parser type."""
        try:
            return PayloadParser.registry[parser_config.type]
        except KeyError as exc:
            raise ValueError(f"Unsupported parser type: {parser_config.type}") from exc

    @staticmethod
    def create_mapper(config: Config, mapper_config: MapperConfig) -> DataMapper[MappingContext]:
        """Create the mapper from repository ``mapper`` config (shared registry).

        Uses ``registered_class_for_context`` so non-RDF mappers that accept
        ``MappingContext`` (e.g. ``mods_general``) resolve like OAI-PMH / INSPIRE,
        not only ``LinkedDataMapper`` subclasses.
        """
        try:
            mapper_cls = DataMapper.registered_class_for_context(mapper_config.type, MappingContext)
        except KeyError as exc:
            raise ValueError(f"Unsupported mapper type: {mapper_config.type}") from exc

        fallback = config.effective_resource_base_url if mapper_config.type == MapperType.regal_general else None
        return cast(DataMapper[MappingContext], mapper_cls.from_config(mapper_config, resource_base_url=fallback))

    async def get_expected_datasets(self) -> int | None:
        """Return the expected dataset count from the Protocol when available.

        When ``run()`` has already created a pending harvest, the client and Protocol stay
        open for that harvest. A direct count call closes them before returning.
        """
        pending = self._pending_harvest
        reuse = pending is not None and not pending.closed
        if reuse and self._shared_client is not None and self._shared_protocol is not None:
            try:
                return await self._shared_protocol.get_expected_count()
            except Exception as exc:  # noqa: BLE001
                await self._close_shared_session()
                self._warn_expected_count(exc)
                return None

        if not reuse:
            async with NiceHttpClient(self._config.effective_protocol.http) as client:
                return await self._count_with_client(client)
        client, protocol = await self._open_session()
        try:
            count = await protocol.get_expected_count()
        except Exception as exc:  # noqa: BLE001
            await self._close_shared_session()
            self._warn_expected_count(exc)
            return None
        self._shared_client = client
        self._shared_protocol = protocol
        return count

    async def _count_with_client(self, client: NiceHttpClient) -> int | None:
        protocol = self.create_protocol(self._config, client=client)
        try:
            return await protocol.get_expected_count()
        except Exception as exc:  # noqa: BLE001
            self._warn_expected_count(exc)
            return None

    def _warn_expected_count(self, exc: Exception) -> None:
        entry_url = getattr(self._config.effective_protocol.type_config, "entry_url", None)
        logger.warning(
            "Failed to determine expected dataset count for protocol %s (%s): %s",
            self._config.active_protocol_type,
            entry_url if entry_url is not None else "no entry_url",
            exc,
        )

    async def _open_session(self) -> tuple[NiceHttpClient, Protocol]:
        stack = AsyncExitStack()
        self._exit_stack = stack
        try:
            client = await stack.enter_async_context(NiceHttpClient(self._config.effective_protocol.http))
            protocol = self.create_protocol(self._config, client=client)
        except Exception:
            await self._close_shared_session()
            raise
        return client, protocol

    async def _close_shared_session(self) -> None:
        stack = self._exit_stack
        self._exit_stack = None
        self._shared_client = None
        self._shared_protocol = None
        if stack is not None:
            await stack.aclose()

    async def _process_result(
        self,
        discovery_result: DiscoveryResult,
        nice_http: NiceHttpClient,
    ) -> list[HarvestedArc | RecordProcessingError | SkippedRecord]:
        source_url = GenericPlugin._source_url_from_discovery(discovery_result)
        harvest_source_id: str | None = None
        if isinstance(discovery_result, (UrlDiscoveryResult, JsonLdDiscoveryResult)):
            harvest_source_id = discovery_result.harvest_source_id

        parser = self._parser_cls()
        try:
            payload = await parser.parse(discovery_result, client=nice_http, config=self._parser_config)
        except (ParserError, GenericError, RuntimeError, ValueError, OSError) as exc:
            return [
                RecordProcessingError(
                    (f"Failed to parse {type(discovery_result).__name__} {discovery_result.identifier}: {exc}"),
                    discovery_result.identifier,
                    exc,
                    url=source_url,
                )
            ]

        if payload.kind != self._mapper.accepts:
            return [
                RecordProcessingError(
                    (
                        f"Payload kind {payload.kind!r} incompatible with mapper "
                        f"accepts {self._mapper.accepts!r} for {payload.identifier}"
                    ),
                    payload.identifier,
                    url=source_url,
                )
            ]

        try:
            mapping_context = MappingContext(
                source_url=as_source_url(source_url),
                harvest_source_id=harvest_source_id,
            )
            harvested_items = await asyncio.to_thread(
                lambda: list(self._mapper.map(payload, mapping_context)),
            )
            return [replace(harvested, source_url=source_url) for harvested in harvested_items]
        except (GenericError, RuntimeError, ValueError, OSError) as exc:
            return [
                RecordProcessingError(
                    f"Failed to map payload {payload.identifier}: {exc}",
                    payload.identifier,
                    exc,
                    url=source_url,
                )
            ]

    @staticmethod
    def _source_url_from_discovery(discovery_result: DiscoveryResult) -> str | None:
        """Landing URL from discovery: ``UrlDiscoveryResult.url``, or http(s) ``JsonLd`` identifier."""
        if isinstance(discovery_result, UrlDiscoveryResult):
            return discovery_result.url
        if isinstance(discovery_result, JsonLdDiscoveryResult):
            try:
                return as_source_url(discovery_result.identifier)
            except ValueError:
                return None
        return None

    @staticmethod
    def _processing_failure(
        discovery_result: DiscoveryResult,
        exc: Exception,
    ) -> list[HarvestedArc | RecordProcessingError | SkippedRecord]:
        """Wrap an unexpected process failure as a record-level error."""
        return [
            RecordProcessingError(
                f"Failed to process {type(discovery_result).__name__} {discovery_result.identifier}: {exc}",
                discovery_result.identifier,
                exc,
                url=GenericPlugin._source_url_from_discovery(discovery_result),
            )
        ]

    def _harvester_error_from_discovery_failure(self, exc: BaseException) -> HarvesterError:
        """Map a discovery-stream failure to a repository-level harvester error."""
        if isinstance(exc, HarvesterError):
            return exc
        entry_url = getattr(self._config.effective_protocol.type_config, "entry_url", None)
        detail = entry_url if entry_url is not None else self._config.active_protocol_type.value
        return GenericProtocolError(f"Protocol discovery failed for {detail}: {exc}")

    async def _run_with_task_group(
        self,
        protocol: Protocol,
        nice_http: NiceHttpClient,
        worker_tasks: int,
        *,
        on_results_queue: ResultsQueueHook | None = None,
    ) -> AsyncGenerator[PipelineResult, None]:
        """Run the bounded pipeline for ``protocol`` and yield outcomes."""

        async def process(
            discovery_result: DiscoveryResult,
        ) -> list[HarvestedArc | RecordProcessingError | SkippedRecord]:
            try:
                return await self._process_result(discovery_result, nice_http)
            except (ParserError, RuntimeError, ValueError, OSError, httpx.HTTPError, GenericError) as exc:
                return self._processing_failure(discovery_result, exc)

        async for item in run_bounded_pipeline(
            discover=protocol.discover(),
            process=process,
            on_discovery_error=self._harvester_error_from_discovery_failure,
            worker_tasks=worker_tasks,
            on_results_queue=on_results_queue,
        ):
            yield item

    def run(self) -> AsyncGenerator[HarvestedArc | HarvesterError | SkippedRecord, None]:
        """Return a harvest iterator. Count may reuse its client until ``aclose()``."""
        pending = _PendingHarvest(self._iterate_harvest, self._release_pending_harvest)
        self._pending_harvest = pending
        return pending

    async def _release_pending_harvest(self, harvest: _PendingHarvest) -> None:
        if self._pending_harvest is harvest:
            self._pending_harvest = None
        await self._close_shared_session()

    async def _iterate_harvest(self) -> AsyncGenerator[PipelineResult, None]:
        if self._shared_client is None or self._shared_protocol is None:
            client, protocol = await self._open_session()
            self._shared_client = client
            self._shared_protocol = protocol
        else:
            client = self._shared_client
            protocol = self._shared_protocol
        try:
            async for item in self._run_with_task_group(protocol, client, self._config.effective_worker_tasks):
                yield item
        finally:
            await self._close_shared_session()


class _PendingHarvest(AsyncGenerator[HarvestedArc | HarvesterError | SkippedRecord, None]):
    """Harvest iterator whose ``aclose()`` closes the shared client even before the first yield."""

    def __init__(
        self,
        start: Callable[[], AsyncGenerator[PipelineResult, None]],
        release: Callable[[_PendingHarvest], Awaitable[None]],
    ) -> None:
        self._start = start
        self._release = release
        self._gen: AsyncGenerator[PipelineResult, None] | None = None
        self.closed = False

    async def asend(self, value: None) -> PipelineResult:
        if self.closed:
            raise StopAsyncIteration
        if value is not None:
            raise RuntimeError("generic harvest does not accept sent values")
        if self._gen is None:
            self._gen = self._start()
        return await anext(self._gen)

    @overload
    async def athrow(
        self,
        typ: type[BaseException],
        val: BaseException | object = None,
        tb: TracebackType | None = None,
    ) -> PipelineResult: ...

    @overload
    async def athrow(
        self,
        typ: BaseException,
        val: None = None,
        tb: TracebackType | None = None,
    ) -> PipelineResult: ...

    async def athrow(
        self,
        typ: type[BaseException] | BaseException,
        val: BaseException | object | None = None,
        tb: TracebackType | None = None,
    ) -> PipelineResult:
        if self._gen is None:
            await self.aclose()
            if isinstance(typ, BaseException):
                raise typ
            if val is None or not isinstance(val, BaseException):
                raise typ()
            if tb is not None:
                raise val.with_traceback(tb)
            raise val
        if isinstance(typ, BaseException):
            return await self._gen.athrow(typ)
        return await self._gen.athrow(typ, val, tb)

    async def aclose(self) -> None:
        if self.closed:
            return
        self.closed = True
        gen = self._gen
        self._gen = None
        if gen is not None:
            await gen.aclose()
        await self._release(self)


# Re-export enums for tests / registration checks.
__all__ = ["GenericPlugin", "ProtocolType"]
