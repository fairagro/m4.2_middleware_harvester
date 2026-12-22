"""Unit tests for Regal AGROVOC subjects as ``subject [<URI>]`` comments (#772)."""

from __future__ import annotations

from mapper_test_helpers import (
    NO_DISCOVERY,
    assert_harvest_has_no_bnode_labels,
    comment_text,
    keyword_comment_pairs,
    keywords_comment_text,
)
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

from middleware.payload.linked_data_mapper.regal_mapper import REGAL, RESEARCH_DATA_TYPE, RegalMapper
from middleware.payload.placeholders import PlaceholderConfig

RESOURCE_BASE = "https://example.org/resource/"
SUBJECT = URIRef(f"{RESOURCE_BASE}frl:123")


def _mapper() -> RegalMapper:
    return RegalMapper(RESOURCE_BASE, PlaceholderConfig())


def _mapped_arc_json(graph: Graph) -> str:
    """Map ``graph`` and assert the ARC JSON has no rdflib blank-node labels."""
    results = list(_mapper().map_graph(graph, NO_DISCOVERY))
    assert len(results) == 1
    arc_json = results[0].arc_json
    assert_harvest_has_no_bnode_labels(arc_json)
    return arc_json


def _base_graph() -> Graph:
    graph = Graph()
    graph.add((SUBJECT, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((SUBJECT, DCTERMS.title, Literal("Research Data Management Plan")))
    graph.add((SUBJECT, DCTERMS.description, Literal("A useful description")))
    graph.add((SUBJECT, REGAL.doi, Literal("10.4126/FRL01-0000123")))
    graph.add((SUBJECT, DCTERMS.issued, Literal("2024")))
    return graph


def test_regal_agrovoc_subject_becomes_subject_comment_with_preflabel() -> None:
    """An AGROVOC subject is also written as ``subject [<URI>]`` with its prefLabel as text (#772)."""
    graph = _base_graph()
    agrovoc = URIRef("http://aims.fao.org/aos/agrovoc/c_158")
    graph.add((SUBJECT, DCTERMS.subject, agrovoc))
    graph.add((agrovoc, SKOS.prefLabel, Literal("aerosols")))

    arc_json = _mapped_arc_json(graph)

    assert comment_text(arc_json, "subject [http://aims.fao.org/aos/agrovoc/c_158]") == "aerosols"


def test_regal_agrovoc_subject_comment_leaves_keyword_comments_unchanged() -> None:
    """Writing ``subject [<URI>]`` adds nothing to and removes nothing from the keyword comments (#772)."""
    graph = _base_graph()
    agrovoc = URIRef("http://aims.fao.org/aos/agrovoc/c_158")
    graph.add((SUBJECT, DCTERMS.subject, agrovoc))
    graph.add((agrovoc, SKOS.prefLabel, Literal("aerosols")))

    arc_json = _mapped_arc_json(graph)

    assert keyword_comment_pairs(arc_json) == [
        ("Keywords", "aerosols"),
        ("keyword [http://aims.fao.org/aos/agrovoc/c_158]", "aerosols"),
    ]


def test_regal_non_agrovoc_subjects_get_no_subject_comment() -> None:
    """Ad-hoc, GND and DDC subjects stay keywords only; no ``subject [...]`` comment (#772)."""
    graph = _base_graph()
    gnd = URIRef("https://d-nb.info/gnd/4001234-5")
    ddc = URIRef("http://dewey.info/class/630/")
    graph.add((SUBJECT, DCTERMS.subject, Literal("ad-hoc term")))
    graph.add((SUBJECT, DCTERMS.subject, gnd))
    graph.add((gnd, SKOS.prefLabel, Literal("Landwirtschaft")))
    graph.add((SUBJECT, DCTERMS.subject, ddc))
    graph.add((ddc, SKOS.prefLabel, Literal("Agriculture")))

    arc_json = _mapped_arc_json(graph)

    assert "subject [" not in arc_json.replace("keyword [", "")
    assert "Landwirtschaft" in (keywords_comment_text(arc_json) or "")


def test_regal_repeated_agrovoc_uri_gets_one_subject_comment() -> None:
    """One AGROVOC URI with two labels (en + de) yields exactly one ``subject [<URI>]`` comment (#772)."""
    graph = _base_graph()
    agrovoc = URIRef("http://aims.fao.org/aos/agrovoc/c_158")
    graph.add((SUBJECT, DCTERMS.subject, agrovoc))
    graph.add((agrovoc, SKOS.prefLabel, Literal("aerosols", lang="en")))
    graph.add((agrovoc, SKOS.prefLabel, Literal("Aerosole", lang="de")))

    arc_json = _mapped_arc_json(graph)

    assert arc_json.count('"name":"subject [http://aims.fao.org/aos/agrovoc/c_158]"') == 1


def test_regal_agrovoc_subject_without_label_gets_no_subject_comment() -> None:
    """An AGROVOC URI without a prefLabel stays a keyword as today; no ``subject [<URI>]`` comment (#772)."""
    graph = _base_graph()
    agrovoc = URIRef("http://aims.fao.org/aos/agrovoc/c_158")
    graph.add((SUBJECT, DCTERMS.subject, agrovoc))

    arc_json = _mapped_arc_json(graph)

    assert comment_text(arc_json, "subject [http://aims.fao.org/aos/agrovoc/c_158]") is None
    assert keyword_comment_pairs(arc_json) == [
        ("Keywords", "http://aims.fao.org/aos/agrovoc/c_158"),
        ("keyword [http://aims.fao.org/aos/agrovoc/c_158]", "http://aims.fao.org/aos/agrovoc/c_158"),
    ]


def test_regal_https_agrovoc_subject_keeps_the_source_uri() -> None:
    """An ``https://`` AGROVOC URI gets a subject comment named with the URI exactly as the source has it (#772)."""
    graph = _base_graph()
    agrovoc = URIRef("https://aims.fao.org/aos/agrovoc/c_158")
    graph.add((SUBJECT, DCTERMS.subject, agrovoc))
    graph.add((agrovoc, SKOS.prefLabel, Literal("aerosols")))

    arc_json = _mapped_arc_json(graph)

    assert comment_text(arc_json, "subject [https://aims.fao.org/aos/agrovoc/c_158]") == "aerosols"
