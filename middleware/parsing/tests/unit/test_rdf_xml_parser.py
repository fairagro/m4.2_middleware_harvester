"""Unit tests for XmlDiscoveryResult and RdfXmlParser."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from pathlib import Path

import pytest

import middleware.parsing.register_builtin_parsers as _register_builtin_parsers
from middleware.parsing.discovery import UrlDiscoveryResult, XmlDiscoveryResult
from middleware.parsing.errors import ParserError
from middleware.parsing.parser.parser import PayloadParser
from middleware.parsing.parser.rdf_xml import RdfXmlParser
from middleware.parsing.parser_type import ParserType
from middleware.payload.kinds import PayloadKind

_ = _register_builtin_parsers

_FIXTURE = Path(__file__).parent / "fixtures" / "minimal_rdf_xml.xml"


def test_xml_discovery_result_carries_identifier_and_xml() -> None:
    unit = XmlDiscoveryResult(identifier="oai:example.org:1", xml="<rdf:RDF/>")
    assert unit.identifier == "oai:example.org:1"
    assert unit.xml == "<rdf:RDF/>"


def test_rdf_xml_parser_registered_and_produces_rdf() -> None:
    parser_cls = PayloadParser.registry[ParserType.rdf_xml]
    assert parser_cls is RdfXmlParser
    assert parser_cls.produces == PayloadKind.rdf_graph


@pytest.mark.asyncio
async def test_rdf_xml_parser_happy_path_without_client() -> None:
    xml = _FIXTURE.read_text(encoding="utf-8")
    payload = await RdfXmlParser().parse(
        XmlDiscoveryResult(identifier="oai:example.org:1", xml=xml),
        client=None,
        config=object(),
    )
    assert payload.kind == PayloadKind.rdf_graph
    assert payload.identifier == "oai:example.org:1"
    assert len(payload.value) > 0


@pytest.mark.asyncio
async def test_rdf_xml_parser_missing_metadata_raises() -> None:
    with pytest.raises(ParserError, match="Missing RDF/XML"):
        await RdfXmlParser().parse(
            XmlDiscoveryResult(identifier="oai:example.org:empty", xml="  "),
            client=None,
            config=object(),
        )


@pytest.mark.asyncio
async def test_rdf_xml_parser_malformed_raises() -> None:
    with pytest.raises(ParserError, match="Failed to parse RDF/XML"):
        await RdfXmlParser().parse(
            XmlDiscoveryResult(identifier="oai:example.org:bad", xml="<not-rdf>"),
            client=None,
            config=object(),
        )


@pytest.mark.asyncio
async def test_rdf_xml_parser_rejects_url_discovery() -> None:
    with pytest.raises(ValueError, match="Unsupported discovery result type"):
        await RdfXmlParser().parse(
            UrlDiscoveryResult("https://example.org/page"),
            client=None,
            config=object(),
        )


_BILLION_LAUGHS = """<?xml version="1.0"?>
<!DOCTYPE rdf:RDF [
  <!ENTITY a "lol">
  <!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">
  <!ENTITY c "&b;&b;&b;&b;&b;&b;&b;&b;&b;&b;">
  <!ENTITY d "&c;&c;&c;&c;&c;&c;&c;&c;&c;&c;">
  <!ENTITY e "&d;&d;&d;&d;&d;&d;&d;&d;&d;&d;">
]>
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"
         xmlns:dc="http://purl.org/dc/elements/1.1/">
  <rdf:Description rdf:about="https://example.org/1">
    <dc:title>&e;</dc:title>
  </rdf:Description>
</rdf:RDF>
"""


@pytest.mark.asyncio
async def test_rdf_xml_parser_rejects_entity_bomb_fast() -> None:
    start = time.monotonic()
    with pytest.raises(ParserError, match="DTD"):
        await RdfXmlParser().parse(
            XmlDiscoveryResult(identifier="oai:example.org:bomb", xml=_BILLION_LAUGHS),
            client=None,
            config=object(),
        )
    assert time.monotonic() - start < 1.0


@pytest.mark.asyncio
async def test_rdf_xml_parser_rejects_dtd_without_entities() -> None:
    xml = _FIXTURE.read_text(encoding="utf-8")
    declaration, _, body = xml.partition("?>")
    xml_with_dtd = f'{declaration}?>\n<!DOCTYPE rdf:RDF SYSTEM "about:blank">{body}'
    with pytest.raises(ParserError, match="DTD"):
        await RdfXmlParser().parse(
            XmlDiscoveryResult(identifier="oai:example.org:dtd", xml=xml_with_dtd),
            client=None,
            config=object(),
        )


@pytest.mark.asyncio
async def test_rdf_xml_parser_parses_off_the_event_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    real_to_thread = asyncio.to_thread
    offloaded: list[str] = []

    async def spy(func: Callable[..., object], /, *args: object, **kwargs: object) -> object:
        offloaded.append(getattr(func, "__qualname__", repr(func)))
        return await real_to_thread(func, *args, **kwargs)

    monkeypatch.setattr(asyncio, "to_thread", spy)
    xml = _FIXTURE.read_text(encoding="utf-8")
    payload = await RdfXmlParser().parse(
        XmlDiscoveryResult(identifier="oai:example.org:thread", xml=xml),
        client=None,
        config=object(),
    )
    assert len(payload.value) > 0
    assert any("parse" in name for name in offloaded)
