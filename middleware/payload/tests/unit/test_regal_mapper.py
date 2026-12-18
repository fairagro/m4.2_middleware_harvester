"""Unit tests for Regal → ARC mapper."""

from __future__ import annotations

import inspect
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from arctrl import ARC  # type: ignore[import-untyped]
from mapper_test_helpers import (
    NO_DISCOVERY,
    assay_output_uri,
    assert_harvest_has_no_bnode_labels,
    comment_text,
    invented_data_entities,
    keywords_comment_text,
    processing_parameters,
    root_dates,
    root_identifier,
    root_title,
)
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS
from rdflib.term import Node

from middleware.payload.linked_data_mapper.regal_mapper import (
    DBO,
    LV,
    REGAL,
    RESEARCH_DATA_TYPE,
    RegalMapper,
    _RegalRun,
)
from middleware.payload.linked_data_mapper.stable_graph import StableGraph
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


def test_regal_issued_is_date_published_not_date_created() -> None:
    """``dcterms:issued`` is the release date, not ``dateCreated`` nor the harvest time (#407)."""
    arc_json = _mapped_arc_json(_base_graph())

    assert root_dates(arc_json) == {"datePublished": "2024"}
    study = ARC.from_rocrate_json_string(arc_json).Studies[0]
    assert study.PublicReleaseDate == "2024"
    assert not study.SubmissionDate


def test_regal_investigation_identifier_uses_shared_sanitize() -> None:
    graph = Graph()
    subject = URIRef(f"{RESOURCE_BASE}frl:12.3")
    graph.add((subject, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((subject, DCTERMS.title, Literal("Research Data Management Plan")))
    graph.add((subject, DCTERMS.description, Literal("A useful description")))

    harvested = list(_mapper().map_graph(graph, NO_DISCOVERY))[0]
    assert harvested.identifier == "frl_12_3"
    assert harvested.identifier == RegalMapper.sanitize_identifier("frl:12.3")


def _person_ids(arc_json: str) -> dict[str, str]:
    """``"Family, Given"`` → RO-Crate Person ``@id`` (the ORCID URL when ``Person.ORCID`` is set)."""
    return {
        f"{item['familyName']}, {item['givenName']}": item["@id"]
        for item in json.loads(arc_json)["@graph"]
        if item.get("@type") == "Person" and "jobTitle" in item
    }


def test_regal_mapper_sets_person_orcid_only_for_orcid_host() -> None:
    graph = _base_graph()
    orcid = URIRef("https://orcid.org/0000-0003-2547-933X")
    graph.add((SUBJECT, DCTERMS.creator, orcid))
    graph.add((orcid, SKOS.prefLabel, Literal("Fuerst, Julia")))

    arc_json = _mapped_arc_json(graph)
    assert _person_ids(arc_json) == {"Fuerst, Julia": "http://orcid.org/0000-0003-2547-933X"}
    assert '"ORCID"' not in arc_json


def test_regal_mapper_ignores_lookalike_orcid_host() -> None:
    graph = _base_graph()
    fake = URIRef("https://evil-orcid.org/0000-0003-2547-933X")
    graph.add((SUBJECT, DCTERMS.creator, fake))
    graph.add((fake, SKOS.prefLabel, Literal("Fuerst, Julia")))

    text = json.dumps(json.loads(_mapped_arc_json(graph)))
    assert "Fuerst" in text
    assert "evil-orcid.org" not in text
    assert "0000-0003-2547-933X" not in text


def test_regal_mapper_same_orcid_as_creator_and_contributor_is_one_contact() -> None:
    graph = _base_graph()
    orcid = URIRef("https://orcid.org/0000-0003-2547-933X")
    graph.add((orcid, SKOS.prefLabel, Literal("Fuerst, Julia")))
    graph.add((SUBJECT, DCTERMS.creator, orcid))
    graph.add((SUBJECT, DCTERMS.contributor, orcid))

    graph_nodes = json.loads(_mapped_arc_json(graph))["@graph"]
    persons = [item for item in graph_nodes if item.get("@type") == "Person" and "jobTitle" in item]
    assert len(persons) == 1
    assert persons[0]["jobTitle"] == [{"@id": "#OA_author"}, {"@id": "#OA_contributor"}]


def test_regal_mapper_maps_core_fields() -> None:
    graph = _base_graph()
    creator = URIRef("https://orcid.org/0000-0003-2547-933X")
    graph.add((SUBJECT, DCTERMS.creator, creator))
    graph.add((creator, SKOS.prefLabel, Literal("Fuerst, Julia")))

    institution = URIRef("https://d-nb.info/gnd/1246206420")
    graph.add((SUBJECT, DBO.institution, institution))
    graph.add((institution, SKOS.prefLabel, Literal("NFDI4Health")))

    license_node = URIRef("https://creativecommons.org/licenses/by/4.0/")
    graph.add((SUBJECT, REGAL.license, license_node))

    part = URIRef(f"{RESOURCE_BASE}frl:file1")
    graph.add((SUBJECT, DCTERMS.hasPart, part))
    graph.add((part, SKOS.prefLabel, Literal("readme.txt")))

    result = json.loads(_mapped_arc_json(graph))
    assert "@graph" in result
    text = json.dumps(result)
    assert "Research Data Management Plan" in text
    assert "10.4126/FRL01-0000123" in text
    assert "Fuerst" in text
    assert "readme.txt" in text
    assert f"{RESOURCE_BASE}frl:file1" in text
    assert f"{RESOURCE_BASE}{RESOURCE_BASE}" not in text
    assert "https:%2F%2F" not in text


def test_regal_mapper_expands_compact_has_part_id() -> None:
    graph = _base_graph()
    part = URIRef("frl:file-compact")
    graph.add((SUBJECT, DCTERMS.hasPart, part))
    graph.add((part, SKOS.prefLabel, Literal("data.csv")))

    text = json.dumps(json.loads(_mapped_arc_json(graph)))
    assert f"{RESOURCE_BASE}frl:file-compact" in text
    assert "data.csv" in text


def test_regal_mapper_requires_research_data_type() -> None:
    graph = Graph()
    graph.add((SUBJECT, DCTERMS.title, Literal("Not research data")))
    with pytest.raises(ValueError, match="ResearchData"):
        list(_mapper().map_graph(graph, NO_DISCOVERY))


def test_regal_mapper_requires_identity() -> None:
    graph = Graph()
    subject = BNode()
    graph.add((subject, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((subject, DCTERMS.title, Literal("No id")))
    with pytest.raises(ValueError, match="missing both @id and doi"):
        list(_mapper().map_graph(graph, NO_DISCOVERY))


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


def test_regal_mapper_doi_only_identifier_is_sanitized() -> None:
    """A DOI-derived Investigation identifier goes through the shared sanitizer (#358)."""
    graph = Graph()
    subject = URIRef("https://example.org/unknown-record")
    graph.add((subject, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((subject, DCTERMS.title, Literal("DOI only")))
    graph.add((subject, REGAL.doi, Literal("10.4126/FRL01-0000123")))

    harvested = list(_mapper().map_graph(graph, NO_DISCOVERY))[0]
    assert harvested.identifier == "10_4126_FRL01-0000123"
    assert root_identifier(harvested.arc_json) == "10_4126_FRL01-0000123"


def test_regal_mapper_unusable_identifier_fails_closed() -> None:
    """No sanitizable id, DOI or title slug → mapping error, never an ``untitled`` id (#358)."""
    run = _RegalRun(_mapper(), StableGraph.wrap(Graph()), RESOURCE_BASE)
    with pytest.raises(ValueError, match="no usable Investigation identifier"):
        run._investigation_identifier(regal_id=":::", doi="///", title="???")  # pylint: disable=protected-access


def test_regal_subjects_and_ddc_become_keywords_and_keep_term_uris() -> None:
    """Subject labels reach the ``Keywords`` comment; DDC stays out; URIs stay in per-term comments (#417)."""
    graph = _base_graph()
    agrovoc = URIRef("http://aims.fao.org/aos/agrovoc/c_158")
    ddc = URIRef("http://dewey.info/class/630/")
    graph.add((SUBJECT, DCTERMS.subject, agrovoc))
    graph.add((agrovoc, SKOS.prefLabel, Literal("aerosols")))
    graph.add((SUBJECT, REGAL.ddc, ddc))
    graph.add((ddc, SKOS.prefLabel, Literal("Natural resources, energy & environment")))

    arc_json = _mapped_arc_json(graph)

    assert keywords_comment_text(arc_json) == "aerosols"
    assert "keyword [http://aims.fao.org/aos/agrovoc/c_158]" in arc_json
    assert "keyword [DDC:http://dewey.info/class/630/]" in arc_json


def test_regal_without_subjects_has_no_keywords_comment() -> None:
    assert keywords_comment_text(_mapped_arc_json(_base_graph())) is None


def test_regal_mapper_title_falls_back_to_preflabel() -> None:
    graph = Graph()
    graph.add((SUBJECT, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((SUBJECT, SKOS.prefLabel, Literal("Label only title")))
    graph.add((SUBJECT, DCTERMS.description, Literal("A useful description")))
    assert root_title(_mapped_arc_json(graph)) == "Label only title"


def test_regal_mapper_missing_title_fails_closed_without_untitled() -> None:
    graph = Graph()
    graph.add((SUBJECT, RDF.type, RESEARCH_DATA_TYPE))
    graph.add((SUBJECT, DCTERMS.description, Literal("A useful description")))
    with pytest.raises(ValueError, match="no usable title"):
        list(_mapper().map_graph(graph, NO_DISCOVERY))


def test_regal_mapper_creates_spatial_sampling_when_location_present() -> None:
    graph = _base_graph()
    place = URIRef("https://example.org/place/1")
    graph.add((SUBJECT, REGAL.recordingLocation, place))
    graph.add((place, SKOS.prefLabel, Literal("Cologne")))

    result = json.loads(_mapped_arc_json(graph))
    text = json.dumps(result)
    assert "Spatial Sampling" in text
    assert "Cologne" in text


def test_regal_mapper_prefers_joined_funding() -> None:
    graph = _base_graph()
    joined = URIRef("https://example.org/funding/1")
    funder = URIRef("http://dx.doi.org/10.13039/501100001659")
    graph.add((SUBJECT, URIRef("info:regal/regal/joinedFunding"), joined))
    graph.add((joined, REGAL.fundingProgramJoined, Literal("NFDI4Health Consortium")))
    graph.add((joined, REGAL.projectIdJoined, Literal("442326535")))
    graph.add((joined, REGAL.fundingJoined, funder))
    graph.add((funder, SKOS.prefLabel, Literal("Deutsche Forschungsgemeinschaft")))
    # Flat duplicates should be ignored when joinedFunding exists.
    graph.add((SUBJECT, REGAL.fundingProgram, Literal("ignored-flat-program")))

    result = json.loads(_mapped_arc_json(graph))
    text = json.dumps(result)
    assert "NFDI4Health Consortium" in text
    assert "442326535" in text
    assert "Deutsche Forschungsgemeinschaft" in text
    assert "ignored-flat-program" not in text


def test_regal_mapper_skips_opaque_duplicates_for_dedicated_predicates() -> None:
    graph = _base_graph()
    graph.add((SUBJECT, REGAL.catalogId, Literal("cat-42")))
    item = URIRef("https://example.org/oai/1")
    graph.add((SUBJECT, REGAL.itemID, item))
    graph.add((item, SKOS.prefLabel, Literal("oai:frl.publisso.de:frl:123")))
    graph.add((SUBJECT, REGAL.associatedPublication, URIRef("https://doi.org/10.1000/xyz")))

    text = json.dumps(json.loads(_mapped_arc_json(graph)))
    assert "Catalog ID" in text
    assert "cat-42" in text
    assert "OAI Identifier" in text
    assert "oai:frl.publisso.de:frl:123" in text
    assert "Associated Publication" in text
    assert "https://doi.org/10.1000/xyz" in text
    # Opaque fallback would emit the raw local names as comment names.
    assert '"catalogId"' not in text
    assert '"itemID"' not in text
    assert '"associatedPublication"' not in text


def test_regal_mapper_license_blank_node_uses_pref_label() -> None:
    graph = _base_graph()
    license_node = BNode()
    graph.add((SUBJECT, REGAL.license, license_node))
    graph.add((license_node, SKOS.prefLabel, Literal("CC BY 4.0")))

    text = json.dumps(json.loads(_mapped_arc_json(graph)))
    assert "CC BY 4.0" in text
    assert "_:" not in text


def _rocrate_license_text(arc_json: str) -> str | None:
    graph = json.loads(arc_json)["@graph"]
    root = next(node for node in graph if node.get("@id") == "./")
    license_id = root["license"]["@id"]
    node = next(node for node in graph if node.get("@id") == license_id)
    text = node.get("text")
    return str(text) if text is not None else None


def test_regal_mapper_license_sets_arc_license_without_comment_or_parameter_dual_write() -> None:
    """#673 / #672: regal:license → ARC.License only; no Comment / Parameter dual-write."""
    graph = _base_graph()
    licence = "https://creativecommons.org/licenses/by/4.0/"
    graph.add((SUBJECT, REGAL.license, URIRef(licence)))

    arc_json = _mapped_arc_json(graph)
    assert _rocrate_license_text(arc_json) == licence
    assert comment_text(arc_json, "License") is None
    assert 'Comment {Name = "License"' not in arc_json
    assert "License" not in processing_parameters(arc_json, "Data Processing")


def test_regal_mapper_org_style_pref_label_is_comment_not_empty_given_person() -> None:
    graph = _base_graph()
    org = URIRef("https://example.org/org/zenodo")
    graph.add((SUBJECT, DCTERMS.creator, org))
    graph.add((org, SKOS.prefLabel, Literal("Zenodo")))

    person = URIRef("https://orcid.org/0000-0003-2547-933X")
    graph.add((SUBJECT, DCTERMS.creator, person))
    graph.add((person, SKOS.prefLabel, Literal("Fuerst, Julia")))

    text = json.dumps(json.loads(_mapped_arc_json(graph)))
    assert "Fuerst" in text
    assert "Julia" in text
    assert "Zenodo" in text
    payload = json.loads(text)
    people = [
        item
        for item in payload["@graph"]
        if item.get("@type") == "Person" or (isinstance(item.get("@type"), list) and "Person" in item.get("@type", []))
    ]
    assert all(str(p.get("givenName", "")).strip() for p in people)
    assert not any(p.get("familyName") == "Zenodo" for p in people)


def test_regal_mapper_multiword_org_pref_label_without_comma_is_comment() -> None:
    """Regal has no Family, Given → Comment; do not nameparse into a fake Person."""
    graph = _base_graph()
    org = URIRef("https://example.org/org/nfdi4health-tf")
    graph.add((SUBJECT, DCTERMS.creator, org))
    graph.add((org, SKOS.prefLabel, Literal("NFDI4Health Task Force COVID-19")))

    arc_json = _mapped_arc_json(graph)
    entries = set(_comment_entries(arc_json))
    assert ("Creator Organization", "NFDI4Health Task Force COVID-19") in entries
    assert ("Creator Organization URL", "https://example.org/org/nfdi4health-tf") in entries
    payload = json.loads(arc_json)
    people = [
        item
        for item in payload["@graph"]
        if item.get("@type") == "Person" or (isinstance(item.get("@type"), list) and "Person" in item.get("@type", []))
    ]
    assert not any("NFDI4Health" in str(p.get("familyName", "")) for p in people)
    assert not any("Task" in str(p.get("givenName", "")) for p in people)


def test_regal_mapper_org_style_bnode_pref_label_comment_omits_bnode_id() -> None:
    graph = _base_graph()
    org = BNode()
    graph.add((SUBJECT, DCTERMS.creator, org))
    graph.add((org, SKOS.prefLabel, Literal("Zenodo")))

    arc_json = _mapped_arc_json(graph)
    entries = {(name, text) for name, text in _comment_entries(arc_json) if name != "@id"}
    assert ("Creator Organization", "Zenodo") in entries
    assert not any("Zenodo (" in text for _, text in entries)
    assert _BLANK_NODE_LABEL.search(json.dumps(json.loads(arc_json))) is None


def test_regal_mapper_orcid_without_given_name_fails_closed() -> None:
    graph = _base_graph()
    orcid = URIRef("https://orcid.org/0000-0003-2547-933X")
    graph.add((SUBJECT, DCTERMS.creator, orcid))
    graph.add((orcid, SKOS.prefLabel, Literal("OnlyFamily")))

    with pytest.raises(ValueError, match="non-empty given name"):
        list(_mapper().map_graph(graph, NO_DISCOVERY))


_BLANK_NODE_LABEL = re.compile(r"(?:N[0-9a-f]{32}|_:[A-Za-z0-9]+)", re.IGNORECASE)


def _comment_entries(arc_json: str) -> list[tuple[str, str]]:
    """Return (name, text) pairs for Investigation-style Comment nodes in RO-Crate JSON."""
    assert_harvest_has_no_bnode_labels(arc_json)
    payload = json.loads(arc_json)
    entries: list[tuple[str, str]] = []
    for item in payload.get("@graph", []):
        types = item.get("@type")
        type_list = types if isinstance(types, list) else [types]
        if "Comment" not in type_list:
            continue
        name = str(item.get("name") or item.get("http://schema.org/name") or "")
        text = str(item.get("text") or item.get("http://schema.org/text") or "")
        entries.append((name, text))
        # Also catch blank-node labels that land in @id.
        comment_id = str(item.get("@id") or "")
        if comment_id:
            entries.append(("@id", comment_id))
    return entries


def test_contributor_order_blank_node_does_not_create_comment() -> None:
    graph = _base_graph()
    order_node = BNode()
    graph.add((SUBJECT, REGAL.contributorOrder, order_node))

    arc_json = _mapped_arc_json(graph)
    entries = _comment_entries(arc_json)
    assert not any(name == "contributorOrder" for name, _ in entries)
    blob = json.dumps(json.loads(arc_json))
    assert _BLANK_NODE_LABEL.search(blob) is None
    assert "contributorOrder" not in blob


def test_contributor_order_blank_nodes_stable_across_two_maps() -> None:
    def build() -> Graph:
        graph = _base_graph()
        graph.add((SUBJECT, REGAL.contributorOrder, BNode()))
        return graph

    first = _comment_entries(_mapped_arc_json(build()))
    second = _comment_entries(_mapped_arc_json(build()))
    first_set = {(n, t) for n, t in first if n != "@id"}
    second_set = {(n, t) for n, t in second if n != "@id"}
    assert first_set == second_set
    assert not any(n == "contributorOrder" for n, _ in first_set)


def test_opaque_unknown_predicate_unlabelled_blank_node_is_skipped() -> None:
    graph = _base_graph()
    unknown = URIRef("http://hbz-nrw.de/regal#emi_measurement_techniques")
    graph.add((SUBJECT, unknown, BNode()))

    entries = _comment_entries(_mapped_arc_json(graph))
    assert not any(name == "emi_measurement_techniques" for name, _ in entries)
    blob = json.dumps(json.loads(_mapped_arc_json(graph)))
    assert _BLANK_NODE_LABEL.search(blob) is None


def test_opaque_blank_node_with_pref_label_is_kept() -> None:
    graph = _base_graph()
    unknown = URIRef("http://hbz-nrw.de/regal#emi_measurement_techniques")
    node = BNode()
    graph.add((SUBJECT, unknown, node))
    graph.add((node, SKOS.prefLabel, Literal("Stable Label")))

    entries = _comment_entries(_mapped_arc_json(graph))
    assert ("emi_measurement_techniques", "Stable Label") in {(n, t) for n, t in entries if n != "@id"}
    blob = json.dumps(json.loads(_mapped_arc_json(graph)))
    assert _BLANK_NODE_LABEL.search(blob) is None


def test_flat_funding_bnodes_without_pref_label_are_omitted() -> None:
    graph = _base_graph()
    graph.add((SUBJECT, REGAL.fundingProgram, BNode()))
    graph.add((SUBJECT, REGAL.projectId, BNode()))

    text = json.dumps(json.loads(_mapped_arc_json(graph)))
    assert "Funding Program" not in text
    assert "Project ID" not in text
    assert _BLANK_NODE_LABEL.search(text) is None


def test_flat_funding_bnodes_with_pref_label_are_kept() -> None:
    graph = _base_graph()
    program = BNode()
    project = BNode()
    funder = BNode()
    graph.add((SUBJECT, REGAL.fundingProgram, program))
    graph.add((program, SKOS.prefLabel, Literal("NFDI Consortium")))
    graph.add((SUBJECT, REGAL.projectId, project))
    graph.add((project, SKOS.prefLabel, Literal("42-PROJECT")))
    graph.add((SUBJECT, REGAL.fundingId, funder))
    graph.add((funder, SKOS.prefLabel, Literal("Example Funder")))

    text = json.dumps(json.loads(_mapped_arc_json(graph)))
    assert "NFDI Consortium" in text
    assert "42-PROJECT" in text
    assert "Example Funder" in text
    assert _BLANK_NODE_LABEL.search(text) is None


def test_joined_funding_bnodes_with_pref_label_are_kept() -> None:
    graph = _base_graph()
    joined = BNode()
    program = BNode()
    project = BNode()
    funder = BNode()
    graph.add((SUBJECT, URIRef("info:regal/regal/joinedFunding"), joined))
    graph.add((joined, REGAL.fundingProgramJoined, program))
    graph.add((program, SKOS.prefLabel, Literal("Joined Program")))
    graph.add((joined, REGAL.projectIdJoined, project))
    graph.add((project, SKOS.prefLabel, Literal("JOIN-99")))
    graph.add((joined, REGAL.fundingJoined, funder))
    graph.add((funder, SKOS.prefLabel, Literal("Joined Funder")))

    text = json.dumps(json.loads(_mapped_arc_json(graph)))
    assert "Joined Program" in text
    assert "JOIN-99" in text
    assert "Joined Funder" in text
    assert _BLANK_NODE_LABEL.search(text) is None


def test_joined_funding_bnodes_without_pref_label_are_omitted() -> None:
    graph = _base_graph()
    joined = BNode()
    graph.add((SUBJECT, URIRef("info:regal/regal/joinedFunding"), joined))
    graph.add((joined, REGAL.fundingProgramJoined, BNode()))
    graph.add((joined, REGAL.projectIdJoined, BNode()))
    graph.add((joined, REGAL.fundingJoined, BNode()))

    text = json.dumps(json.loads(_mapped_arc_json(graph)))
    assert _BLANK_NODE_LABEL.search(text) is None


def test_funding_bnode_fields_stable_across_two_maps() -> None:
    def build() -> Graph:
        graph = _base_graph()
        program = BNode()
        project = BNode()
        funder = BNode()
        graph.add((SUBJECT, REGAL.fundingProgram, program))
        graph.add((program, SKOS.prefLabel, Literal("Stable Program")))
        graph.add((SUBJECT, REGAL.projectId, project))
        graph.add((project, SKOS.prefLabel, Literal("STABLE-1")))
        graph.add((SUBJECT, REGAL.fundingId, funder))
        graph.add((funder, SKOS.prefLabel, Literal("Stable Funder")))
        # Unlabelled funding BNodes must not destabilize funding fields.
        graph.add((SUBJECT, REGAL.fundingProgram, BNode()))
        return graph

    def funding_snippet(arc_json: str) -> str:
        text = json.dumps(json.loads(arc_json))
        assert _BLANK_NODE_LABEL.search(text) is None
        for needle in ("Stable Program", "STABLE-1", "Stable Funder"):
            assert needle in text
        # Compare only funding-related parameter cells (ignore other ARC @ids).
        return ";".join(sorted(part for part in ("Stable Program", "STABLE-1", "Stable Funder") if part in text))

    first = funding_snippet(_mapped_arc_json(build()))
    second = funding_snippet(_mapped_arc_json(build()))
    assert first == second


def _person_name_pairs(arc_json: str) -> list[tuple[str, str]]:
    payload = json.loads(arc_json)
    pairs: list[tuple[str, str]] = []
    for item in payload.get("@graph", []):
        types = item.get("@type")
        type_list = types if isinstance(types, list) else [types]
        if "Person" not in type_list:
            continue
        family = str(item.get("familyName") or "").strip()
        given = str(item.get("givenName") or "").strip()
        if family or given:
            pairs.append((family, given))
    return pairs


def test_creator_blank_node_order_permutation_yields_same_contacts() -> None:
    def build(*, reverse: bool) -> Graph:
        graph = Graph()
        graph.add((SUBJECT, RDF.type, RESEARCH_DATA_TYPE))
        graph.add((SUBJECT, DCTERMS.title, Literal("Contact order fixture")))
        graph.add((SUBJECT, DCTERMS.description, Literal("No DOI — avoid Publication author Person nodes")))
        a = BNode()
        b = BNode()
        graph.add((a, SKOS.prefLabel, Literal("Alpha, Ada")))
        graph.add((b, SKOS.prefLabel, Literal("Zebra, Zoe")))
        creators = (b, a) if reverse else (a, b)
        for node in creators:
            graph.add((SUBJECT, DCTERMS.creator, node))
        return graph

    first = _person_name_pairs(_mapped_arc_json(build(reverse=False)))
    second = _person_name_pairs(_mapped_arc_json(build(reverse=True)))
    assert first == second
    assert first == [("Alpha", "Ada"), ("Zebra", "Zoe")]


def test_opaque_unknown_predicates_are_order_stable() -> None:
    pred_a = URIRef("http://hbz-nrw.de/regal#opaque_alpha")
    pred_z = URIRef("http://hbz-nrw.de/regal#opaque_zeta")

    def build(*, reverse: bool) -> Graph:
        graph = _base_graph()
        pairs = (
            ((pred_z, "Zeta note"), (pred_a, "Alpha note"))
            if reverse
            else ((pred_a, "Alpha note"), (pred_z, "Zeta note"))
        )
        for pred, text in pairs:
            graph.add((SUBJECT, pred, Literal(text)))
        return graph

    def opaque_names(arc_json: str) -> list[tuple[str, str]]:
        return [(n, t) for n, t in _comment_entries(arc_json) if n in {"opaque_alpha", "opaque_zeta"}]

    first = opaque_names(_mapped_arc_json(build(reverse=False)))
    second = opaque_names(_mapped_arc_json(build(reverse=True)))
    assert first == second
    assert first == [("opaque_alpha", "Alpha note"), ("opaque_zeta", "Zeta note")]


def test_concurrent_map_graph_on_shared_regal_mapper_does_not_cross_talk() -> None:
    def build(slug: str, title: str) -> Graph:
        graph = Graph()
        subject = URIRef(f"{RESOURCE_BASE}frl:{slug}")
        graph.add((subject, RDF.type, RESEARCH_DATA_TYPE))
        graph.add((subject, DCTERMS.title, Literal(title)))
        graph.add((subject, DCTERMS.description, Literal(f"Description for {slug}")))
        graph.add((subject, REGAL.doi, Literal(f"10.4126/{slug}")))
        return graph

    mapper = _mapper()
    left = build("alpha", "Alpha Regal Title")
    right = build("zeta", "Zeta Regal Title")

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(mapper.map_graph, left, NO_DISCOVERY),
            pool.submit(mapper.map_graph, right, NO_DISCOVERY),
        ]
        results = [list(future.result())[0] for future in futures]

    by_id = {root_identifier(harvested.arc_json): harvested.arc_json for harvested in results}
    assert set(by_id) == {"frl_alpha", "frl_zeta"}
    assert "Alpha Regal Title" in by_id["frl_alpha"]
    assert "Zeta Regal Title" not in by_id["frl_alpha"]
    assert "Zeta Regal Title" in by_id["frl_zeta"]
    assert "Alpha Regal Title" not in by_id["frl_zeta"]
    for arc_json in by_id.values():
        assert_harvest_has_no_bnode_labels(arc_json)


def test_regal_mapper_has_no_private_string_hygiene_helpers() -> None:
    """Tier-B done bar: private RDF string helpers must be gone."""
    forbidden = ("_str", "_strs", "_term_text", "_labelled_nodes", "_join_literals")
    for name in forbidden:
        assert not hasattr(RegalMapper, name)
    module = inspect.getmodule(RegalMapper)
    assert module is not None
    module_source = inspect.getsource(module)
    for name in forbidden:
        assert f"def {name}(" not in module_source


_FRL_6420709_FIXTURE = Path(__file__).parent / "fixtures" / "regal_frl_6420709.json"
SUBJECT_FRL_6420709 = URIRef("frl:6420709")


def _rdf_list(graph: Graph, items: list[Node]) -> Node:
    """Build an ``rdf:List`` of ``items`` (as JSON-LD ``@list`` parses) and return its head."""
    head: Node = RDF.nil
    for item in reversed(items):
        cell = BNode()
        graph.add((cell, RDF.first, item))
        graph.add((cell, RDF.rest, head))
        head = cell
    return head


def _contacts_with_roles(arc_json: str) -> list[tuple[str, str, str]]:
    """Return (family, given, role @id) for Investigation contacts, in RO-Crate order."""
    contacts: list[tuple[str, str, str]] = []
    for item in json.loads(arc_json).get("@graph", []):
        if item.get("@type") != "Person" or "jobTitle" not in item:
            continue
        contacts.append((item.get("familyName", ""), item.get("givenName", ""), item["jobTitle"]["@id"]))
    return contacts


def test_regal_mapper_maps_real_publisso_creator_list_in_order() -> None:
    """frl:6420709 (live /find payload, inline context): @list creators keep order and ORCIDs (#403)."""
    graph = Graph().parse(data=_FRL_6420709_FIXTURE.read_bytes(), format="json-ld")
    assert len(list(graph.objects(None, DCTERMS.creator))) == 1  # one triple → rdf:List head

    arc_json = _mapped_arc_json(graph)
    assert _contacts_with_roles(arc_json) == [
        ("Janke", "David", "#OA_author"),
        ("Willink", "Dilya", "#OA_author"),
        ("Hempel", "Sabrina", "#OA_author"),
        ("Amon", "Barbara", "#OA_author"),
        ("Römer", "Anke", "#OA_author"),
        ("Amon", "Thomas", "#OA_author"),
    ]
    ids = _person_ids(arc_json)
    assert ids["Janke, David"] == "http://orcid.org/0000-0002-4211-3404"
    assert ids["Amon, Thomas"] == "http://orcid.org/0000-0003-2468-3160"
    assert ids["Willink, Dilya"].startswith("#Person_")
    assert ids["Römer, Anke"].startswith("#Person_")
    assert "D. Janke; D. Willink; S. Hempel; B. Amon; A. Römer; T. Amon" in arc_json


def test_regal_mapper_contributor_list_maps_persons_and_org_comment() -> None:
    graph = _base_graph()
    person = URIRef("https://orcid.org/0000-0002-8398-4820")
    org = URIRef("https://frl.publisso.de/adhoc/uri/TkZESTRIZWFsdGg=")
    graph.add((person, SKOS.prefLabel, Literal("Hempel, Sabrina")))
    graph.add((org, SKOS.prefLabel, Literal("NFDI4Health")))
    graph.add((SUBJECT, DCTERMS.contributor, _rdf_list(graph, [person, org])))

    arc_json = _mapped_arc_json(graph)
    assert _contacts_with_roles(arc_json) == [("Hempel", "Sabrina", "#OA_contributor")]
    assert ("Contributor", f"NFDI4Health ({org})") in _comment_entries(arc_json)


def test_regal_mapper_empty_creator_list_maps_no_contacts(caplog: pytest.LogCaptureFixture) -> None:
    graph = _base_graph()
    graph.add((SUBJECT, DCTERMS.creator, _rdf_list(graph, [])))

    with caplog.at_level(logging.WARNING):
        results = list(_mapper().map_graph(graph, NO_DISCOVERY))
    assert len(results) == 1
    assert not _contacts_with_roles(results[0].arc_json)
    assert not caplog.records
    assert not results[0].warnings


def test_regal_mapper_unlabelled_creator_list_member_warns(caplog: pytest.LogCaptureFixture) -> None:
    graph = _base_graph()
    labelled = URIRef("https://orcid.org/0000-0003-2547-933X")
    graph.add((labelled, SKOS.prefLabel, Literal("Fuerst, Julia")))
    graph.add((SUBJECT, DCTERMS.creator, _rdf_list(graph, [BNode(), labelled])))

    with caplog.at_level(logging.WARNING):
        results = list(_mapper().map_graph(graph, NO_DISCOVERY))
    assert len(results) == 1
    harvested = results[0]
    assert _contacts_with_roles(harvested.arc_json) == [("Fuerst", "Julia", "#OA_author")]
    assert [r.getMessage() for r in caplog.records] == [
        "Regal author entry (blank node) has no skos:prefLabel; skipping contact"
    ]
    assert harvested.warnings == ("Regal author entry (blank node) has no skos:prefLabel; skipping contact",)


def test_lv_contributor_order_literal_does_not_create_comment() -> None:
    """Publisso's real predicate is lobid ``lv:contributorOrder`` (#419), not ``regal:``."""
    graph = _base_graph()
    graph.add((SUBJECT, LV.contributorOrder, Literal("https://orcid.org/0000-0002-4211-3404 | https://orcid.org/x")))

    entries = _comment_entries(_mapped_arc_json(graph))
    assert not any(name == "contributorOrder" for name, _ in entries)


def test_real_publisso_contributor_order_list_is_not_a_comment() -> None:
    graph = Graph().parse(data=_FRL_6420709_FIXTURE.read_bytes(), format="json-ld")
    assert (SUBJECT_FRL_6420709, LV.contributorOrder, None) in graph

    arc_json = _mapped_arc_json(graph)
    assert not any(name == "contributorOrder" for name, _ in _comment_entries(arc_json))
    assert "0000-0002-4211-3404 |" not in arc_json


def test_regal_doi_url_is_normalised_to_bare_doi() -> None:
    """A ``doi`` written as a URL must not produce ``https://doi.org/https://doi.org/…`` (#410)."""
    graph = _base_graph()
    graph.remove((SUBJECT, REGAL.doi, None))
    graph.add((SUBJECT, REGAL.doi, Literal("https://doi.org/10.4126/FRL01-0000123")))

    text = json.dumps(json.loads(_mapped_arc_json(graph)))
    assert '"URI=https://doi.org/10.4126/FRL01-0000123"' in text
    assert "doi.org/https" not in text


def _language_texts(arc_json: str) -> list[str]:
    return [text for name, text in _comment_entries(arc_json) if name == "Language"]


def test_regal_mapper_language_uses_iso639_code_from_loc_iri() -> None:
    graph = _base_graph()
    english = URIRef("http://id.loc.gov/vocabulary/iso639-2/eng")
    graph.add((SUBJECT, DCTERMS.language, english))
    graph.add((english, SKOS.prefLabel, Literal("Englisch")))

    arc_json = _mapped_arc_json(graph)
    assert _language_texts(arc_json) == ["eng"]
    assert "Englisch" not in arc_json


def test_regal_mapper_language_dedupes_codes_and_falls_back_to_label() -> None:
    graph = _base_graph()
    for iri, label in (
        ("http://id.loc.gov/vocabulary/iso639-2/eng", "Englisch"),
        ("https://id.loc.gov/vocabulary/iso639-2/ENG", "English"),
    ):
        graph.add((SUBJECT, DCTERMS.language, URIRef(iri)))
        graph.add((URIRef(iri), SKOS.prefLabel, Literal(label)))
    unknown = BNode()
    graph.add((SUBJECT, DCTERMS.language, unknown))
    graph.add((unknown, SKOS.prefLabel, Literal("Plattdeutsch")))

    assert _language_texts(_mapped_arc_json(graph)) == ["eng; Plattdeutsch"]


# --- no invented data files (#353) ------------------------------------------


def test_regal_data_processing_does_not_invent_data_files_in_ro_crate() -> None:
    assert invented_data_entities(_mapped_arc_json(_base_graph())) == []


def test_regal_data_processing_keeps_its_parameters() -> None:
    graph = _base_graph()
    joined = URIRef("https://example.org/funding/1")
    funder = URIRef("http://dx.doi.org/10.13039/501100001659")
    graph.add((SUBJECT, URIRef("info:regal/regal/joinedFunding"), joined))
    graph.add((joined, REGAL.fundingProgramJoined, Literal("NFDI4Health Consortium")))
    graph.add((joined, REGAL.projectIdJoined, Literal("442326535")))
    graph.add((joined, REGAL.fundingJoined, funder))
    graph.add((funder, SKOS.prefLabel, Literal("Deutsche Forschungsgemeinschaft")))
    graph.add((SUBJECT, REGAL.license, URIRef("https://creativecommons.org/licenses/by/4.0/")))

    assert processing_parameters(_mapped_arc_json(graph), "Data Processing") == {
        "Processing Description": "Published research data metadata from a Regal repository",
        "Funder": "Deutsche Forschungsgemeinschaft",
        "Funding Program": "NFDI4Health Consortium",
        "Project ID": "442326535",
    }


def test_regal_spatial_sampling_invents_no_geographic_region_source() -> None:
    graph = _base_graph()
    place = URIRef("https://example.org/place/1")
    graph.add((SUBJECT, REGAL.recordingLocation, place))
    graph.add((place, SKOS.prefLabel, Literal("Cologne")))
    graph.add((SUBJECT, REGAL.recordingCoordinates, Literal("50.94 6.96")))

    arc_json = _mapped_arc_json(graph)

    assert "Source_Geographic_Region" not in arc_json
    assert processing_parameters(arc_json, "Spatial Sampling") == {"Location": "Cologne", "Coordinates": "50.94 6.96"}


def test_regal_spatial_sampling_invents_no_selected_location_sample() -> None:
    """Spatial Sampling keeps Location and Coordinates but no hardcoded ``Selected Location(s)`` sample (#353)."""
    graph = _base_graph()
    place = URIRef("https://example.org/place/1")
    graph.add((SUBJECT, REGAL.recordingLocation, place))
    graph.add((place, SKOS.prefLabel, Literal("Cologne")))
    graph.add((SUBJECT, REGAL.recordingCoordinates, Literal("50.94 6.96")))

    arc_json = _mapped_arc_json(graph)

    assert "Selected_Location" not in arc_json
    assert "Selected Location" not in arc_json
    run = _RegalRun(_mapper(), StableGraph.wrap(graph), RESOURCE_BASE)
    table = run._create_spatial_sampling_table(SUBJECT)  # pylint: disable=protected-access
    assert table is not None
    headers = [str(header) for header in table.Headers]
    assert not any(header.startswith(("Input", "Output")) for header in headers)
    assert "Parameter [Location]" in headers
    assert "Parameter [Coordinates]" in headers


def test_regal_without_location_has_no_spatial_sampling_table_or_selected_location() -> None:
    """No location and no coordinates: no Spatial Sampling table, so no Selected Location is invented (#353)."""
    graph = _base_graph()

    arc_json = _mapped_arc_json(graph)

    assert "Spatial Sampling" not in arc_json
    assert "Selected_Location" not in arc_json
    run = _RegalRun(_mapper(), StableGraph.wrap(graph), RESOURCE_BASE)
    assert run._create_spatial_sampling_table(SUBJECT) is None  # pylint: disable=protected-access


def test_regal_assay_output_uri_is_unchanged() -> None:
    assert assay_output_uri(_mapped_arc_json(_base_graph())) == "https://doi.org/10.4126/FRL01-0000123"


def test_regal_record_id_becomes_landing_page_comment() -> None:
    arc_json = _mapped_arc_json(_base_graph())

    assert comment_text(arc_json, "Landing Page") == "https://example.org/resource/frl:123"


def test_regal_assay_does_not_invent_dataset_source_input() -> None:
    assert "Source_Dataset_Source" not in _mapped_arc_json(_base_graph())


def test_regal_data_collection_invents_no_source_or_sample() -> None:
    """Data Collection keeps its parameters but no hardcoded ``Research Subject`` source or empty sample (#353)."""
    graph = _base_graph()
    agrovoc = URIRef("http://aims.fao.org/aos/agrovoc/c_158")
    origin = URIRef("https://example.org/origin/field")
    graph.add((SUBJECT, DCTERMS.subject, agrovoc))
    graph.add((agrovoc, SKOS.prefLabel, Literal("aerosols")))
    graph.add((SUBJECT, REGAL.dataOrigin, origin))
    graph.add((origin, SKOS.prefLabel, Literal("Field experiment")))
    graph.add((SUBJECT, REGAL.recordingPeriod, Literal("2019-2021")))

    arc_json = _mapped_arc_json(graph)

    assert "Source_Research_Subject" not in arc_json
    assert "#Sample_" not in arc_json
    assert keywords_comment_text(arc_json) == "aerosols"
    assert "#ParameterValue_Data_Origin_Field_experiment" in arc_json
    assert "#ParameterValue_Temporal_Extent_2019-2021" in arc_json

    # arctrl drops an empty-named sample from the RO-Crate, so check the table itself.
    run = _RegalRun(_mapper(), StableGraph.wrap(graph), RESOURCE_BASE)
    table = run._create_data_collection_table(SUBJECT)  # pylint: disable=protected-access
    assert table is not None
    headers = [str(header) for header in table.Headers]
    assert not any("Sample Name" in header for header in headers)
    assert any("Data Origin" in header for header in headers)
    assert any("Temporal Extent" in header for header in headers)
