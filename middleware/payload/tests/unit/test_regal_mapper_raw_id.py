"""Unit tests for the Regal raw ``@id`` fallback (#749)."""

from __future__ import annotations

import pytest
from mapper_test_helpers import (
    NO_DISCOVERY,
    assay_output_uri,
    assert_harvest_has_no_bnode_labels,
    comment_text,
    root_identifier,
)
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF

from middleware.payload.linked_data_mapper.regal_mapper import REGAL, RESEARCH_DATA_TYPE, RegalMapper
from middleware.payload.placeholders import PlaceholderConfig

RESOURCE_BASE = "https://example.org/resource/"


def _mapper() -> RegalMapper:
    return RegalMapper(RESOURCE_BASE, PlaceholderConfig())


def _mapped_arc_json(graph: Graph) -> str:
    """Map ``graph`` and assert the ARC JSON has no rdflib blank-node labels."""
    results = list(_mapper().map_graph(graph, NO_DISCOVERY))
    assert len(results) == 1
    arc_json = results[0].arc_json
    assert_harvest_has_no_bnode_labels(arc_json)
    return arc_json


def test_regal_mapper_raw_http_id_without_doi_is_mapped() -> None:
    """An ``@id`` outside the known Regal prefixes and no DOI still becomes an ARC (#749)."""
    graph = Graph()
    subject = URIRef("https://other.example/resource/abc")
    graph.add((subject, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((subject, DCTERMS.title, Literal("Raw id record")))

    results = list(_mapper().map_graph(graph, NO_DISCOVERY))
    assert len(results) == 1


def test_regal_mapper_raw_http_id_drives_identifier_output_uri_and_landing_page() -> None:
    """Without a Regal id or DOI the raw ``@id`` is the identity: identifier, Output [URI], Landing Page (#749)."""
    raw_id = "https://other.example/resource/abc"
    graph = Graph()
    subject = URIRef(raw_id)
    graph.add((subject, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((subject, DCTERMS.title, Literal("Raw id record")))

    arc_json = _mapped_arc_json(graph)

    assert root_identifier(arc_json) == "other_example_resource_abc"
    assert assay_output_uri(arc_json) == raw_id
    assert comment_text(arc_json, "Landing Page") == raw_id


def test_regal_mapper_raw_urn_id_has_no_landing_page() -> None:
    """A non-http raw ``@id`` still drives identifier and Output [URI] but is no landing page (#749)."""
    graph = Graph()
    subject = URIRef("urn:x:1")
    graph.add((subject, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((subject, DCTERMS.title, Literal("Urn record")))

    arc_json = _mapped_arc_json(graph)

    assert root_identifier(arc_json) == "urn_x_1"
    assert assay_output_uri(arc_json) == "urn:x:1"
    assert comment_text(arc_json, "Landing Page") is None


def test_regal_mapper_raw_id_does_not_override_doi_identity() -> None:
    """With a DOI present, a raw ``@id`` leaves identifier and Output [URI] DOI-based (#749)."""
    graph = Graph()
    subject = URIRef("https://other.example/resource/abc")
    graph.add((subject, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((subject, DCTERMS.title, Literal("Raw id with DOI")))
    graph.add((subject, REGAL.doi, Literal("10.4126/FRL01-0000123")))

    arc_json = _mapped_arc_json(graph)

    assert root_identifier(arc_json) == "10_4126_FRL01-0000123"
    assert assay_output_uri(arc_json) == "https://doi.org/10.4126/FRL01-0000123"


def test_regal_mapper_raw_id_emits_one_warning_naming_id_and_base_url() -> None:
    """A raw ``@id`` is surfaced as exactly one warning with the ``@id`` and ``resource_base_url`` (#749)."""
    raw_id = "https://other.example/resource/abc"
    graph = Graph()
    subject = URIRef(raw_id)
    graph.add((subject, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((subject, DCTERMS.title, Literal("Raw id record")))

    (harvested,) = list(_mapper().map_graph(graph, NO_DISCOVERY))

    assert len(harvested.warnings) == 1
    assert raw_id in harvested.warnings[0]
    assert RESOURCE_BASE in harvested.warnings[0]


@pytest.mark.parametrize(
    ("subject_iri", "identifier"),
    [
        (f"{RESOURCE_BASE}frl:123", "frl_123"),
        ("frl:123", "frl_123"),
        ("edoweb:456", "edoweb_456"),
    ],
)
def test_regal_mapper_known_id_forms_are_unchanged_by_raw_id_fallback(subject_iri: str, identifier: str) -> None:
    """``frl:``, ``edoweb:`` and base-URL ids keep their identity and emit no raw-id warning (#749)."""
    graph = Graph()
    subject = URIRef(subject_iri)
    graph.add((subject, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((subject, DCTERMS.title, Literal("Known id record")))

    (harvested,) = list(_mapper().map_graph(graph, NO_DISCOVERY))

    resource_url = f"{RESOURCE_BASE}{subject_iri.removeprefix(RESOURCE_BASE)}"
    assert root_identifier(harvested.arc_json) == identifier
    assert assay_output_uri(harvested.arc_json) == resource_url
    assert comment_text(harvested.arc_json, "Landing Page") == resource_url
    assert not harvested.warnings


def test_regal_mapper_raw_id_with_doi_keeps_landing_page_and_warns() -> None:
    """A raw ``@id`` next to a DOI still yields its Landing Page comment and the raw-id warning (#749)."""
    raw_id = "https://other.example/resource/abc"
    graph = Graph()
    subject = URIRef(raw_id)
    graph.add((subject, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((subject, DCTERMS.title, Literal("Raw id with DOI")))
    graph.add((subject, REGAL.doi, Literal("10.4126/FRL01-0000123")))

    (harvested,) = list(_mapper().map_graph(graph, NO_DISCOVERY))

    assert comment_text(harvested.arc_json, "Landing Page") == raw_id
    assert len(harvested.warnings) == 1
    assert raw_id in harvested.warnings[0]


def test_regal_mapper_base_url_alone_is_not_a_raw_id() -> None:
    """A subject equal to ``resource_base_url`` carries no record id, so it is refused, not used raw (#749)."""
    graph = Graph()
    subject = URIRef(RESOURCE_BASE)
    graph.add((subject, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((subject, DCTERMS.title, Literal("Base URL only")))

    with pytest.raises(ValueError, match="missing both @id and doi"):
        list(_mapper().map_graph(graph, NO_DISCOVERY))
