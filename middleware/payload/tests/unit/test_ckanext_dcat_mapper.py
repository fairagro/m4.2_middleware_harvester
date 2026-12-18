"""Unit tests for DCAT-AP → ARC mapper."""

from __future__ import annotations

import json
import logging

import pytest
from arctrl import ARC  # type: ignore[import-untyped]
from mapper_test_helpers import (
    NO_DISCOVERY,
    assay_output_uri,
    assert_harvest_has_no_bnode_labels,
    invented_data_entities,
    processing_parameters,
    rocrate_prop,
    root_dates,
    root_identifier,
    root_title,
)
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF

from middleware.payload.linked_data_mapper.ckanext_dcat_mapper import DCAT, FOAF, VCARD, CkanextDcatMapper
from middleware.payload.mapper_config import CkanextDcatMapperConfig, MapperConfig
from middleware.payload.placeholders import PlaceholderConfig

SUBJECT = URIRef("https://agrihub.example.org/dataset/0555406d")
_LOCN = Namespace("http://www.w3.org/ns/locn#")
_GSP = Namespace("http://www.opengis.net/ont/geosparql#")


def _mapper() -> CkanextDcatMapper:
    return CkanextDcatMapper(PlaceholderConfig())


def _mapped_arc_json(graph: Graph, mapper: CkanextDcatMapper | None = None) -> str:
    results = list((mapper or _mapper()).map_graph(graph, NO_DISCOVERY))
    assert len(results) == 1
    arc_json = results[0].arc_json
    assert_harvest_has_no_bnode_labels(arc_json)
    return arc_json


def _base_graph() -> Graph:
    graph = Graph()
    graph.add((SUBJECT, RDF.type, DCAT.Dataset))
    graph.add((SUBJECT, DCTERMS.title, Literal("Soil³ - Sustainable Subsoil Management")))
    graph.add((SUBJECT, DCTERMS.description, Literal("A subsoil management project")))
    graph.add((SUBJECT, DCTERMS.issued, Literal("2025-11-25T11:58:28")))
    return graph


def _comment_text(arc_json: str, name: str) -> str | None:
    payload = json.loads(arc_json)
    for item in payload.get("@graph", []):
        types = item.get("@type")
        type_list = types if isinstance(types, list) else [types]
        if "Comment" not in type_list:
            continue
        if rocrate_prop(item, "name") == name:
            return rocrate_prop(item, "text")
    return None


def test_ckanext_dcat_mapper_requires_a_dataset_subject() -> None:
    graph = Graph()
    graph.add((SUBJECT, DCTERMS.title, Literal("Not typed as dcat:Dataset")))
    with pytest.raises(ValueError, match="dcat:Dataset"):
        list(_mapper().map_graph(graph, NO_DISCOVERY))


def test_ckanext_dcat_mapper_missing_title_fails_closed_without_untitled() -> None:
    graph = Graph()
    graph.add((SUBJECT, RDF.type, DCAT.Dataset))
    with pytest.raises(ValueError, match="no usable dcterms:title"):
        list(_mapper().map_graph(graph, NO_DISCOVERY))


def test_ckanext_dcat_mapper_maps_core_fields() -> None:
    arc_json = _mapped_arc_json(_base_graph())
    assert root_title(arc_json) == "Soil³ - Sustainable Subsoil Management"
    assert root_identifier(arc_json)


def test_ckanext_dcat_mapper_issued_is_date_published() -> None:
    """``dcterms:issued`` is the release date, not ``dateCreated`` nor the harvest time (#407)."""
    assert root_dates(_mapped_arc_json(_base_graph())) == {"datePublished": "2025-11-25T11:58:28"}


def test_ckanext_dcat_mapper_release_date_falls_back_to_modified() -> None:
    graph = _base_graph()
    graph.remove((SUBJECT, DCTERMS.issued, None))
    graph.add((SUBJECT, DCTERMS.modified, Literal("2026-01-02")))
    assert root_dates(_mapped_arc_json(graph)) == {"datePublished": "2026-01-02"}


def test_ckanext_dcat_mapper_non_date_issued_gives_no_release_date() -> None:
    """A ``dcterms:issued`` that is not an ISO 8601 date is not a release date (#749).

    The Investigation cannot show it: with no date ARCtrl stamps the serialisation time. The Study keeps it unset.
    """
    graph = _base_graph()
    graph.remove((SUBJECT, DCTERMS.issued, None))
    graph.add((SUBJECT, DCTERMS.issued, Literal("last week")))

    arc = ARC.from_rocrate_json_string(_mapped_arc_json(graph))

    assert arc.Studies[0].PublicReleaseDate is None


@pytest.mark.parametrize("issued", ["2025-11-25T11:50:01.747313", "2025"])
def test_ckanext_dcat_mapper_valid_issued_passes_through_unchanged(issued: str) -> None:
    """An ISO 8601 ``dcterms:issued`` (date-time or bare year) is the release date as written (#749)."""
    graph = _base_graph()
    graph.remove((SUBJECT, DCTERMS.issued, None))
    graph.add((SUBJECT, DCTERMS.issued, Literal(issued)))

    arc = ARC.from_rocrate_json_string(_mapped_arc_json(graph))

    assert (arc.PublicReleaseDate, arc.Studies[0].PublicReleaseDate) == (issued, issued)


def test_ckanext_dcat_mapper_non_date_issued_falls_back_to_valid_modified() -> None:
    """A non-date ``dcterms:issued`` is skipped; a valid ``dcterms:modified`` is the release date (#749)."""
    graph = _base_graph()
    graph.remove((SUBJECT, DCTERMS.issued, None))
    graph.add((SUBJECT, DCTERMS.issued, Literal("last week")))
    graph.add((SUBJECT, DCTERMS.modified, Literal("2026-01-02")))

    arc = ARC.from_rocrate_json_string(_mapped_arc_json(graph))

    assert (arc.PublicReleaseDate, arc.Studies[0].PublicReleaseDate) == ("2026-01-02", "2026-01-02")


def test_ckanext_dcat_mapper_no_valid_date_leaves_release_date_unset() -> None:
    """With neither ``issued`` nor ``modified`` a date, no raw string becomes the release date (#749)."""
    graph = _base_graph()
    graph.remove((SUBJECT, DCTERMS.issued, None))
    graph.add((SUBJECT, DCTERMS.issued, Literal("last week")))
    graph.add((SUBJECT, DCTERMS.modified, Literal("yesterday")))

    arc = ARC.from_rocrate_json_string(_mapped_arc_json(graph))

    assert arc.Studies[0].PublicReleaseDate is None


def test_ckanext_dcat_mapper_modified_is_root_date_modified() -> None:
    """``dcterms:modified`` becomes the RO-Crate root ``dateModified``, unchanged (#749)."""
    graph = _base_graph()
    graph.add((SUBJECT, DCTERMS.modified, Literal("2025-11-25T11:50:01.747313")))

    root = next(item for item in json.loads(_mapped_arc_json(graph))["@graph"] if item.get("@id") == "./")

    assert root["dateModified"] == "2025-11-25T11:50:01.747313"


def test_ckanext_dcat_mapper_modified_has_no_modified_comment() -> None:
    """The source modification date is not duplicated as a ``Modified`` Comment (#749)."""
    graph = _base_graph()
    graph.add((SUBJECT, DCTERMS.modified, Literal("2025-11-25T11:50:01.747313")))

    assert _comment_text(_mapped_arc_json(graph), "Modified") is None


@pytest.mark.parametrize("modified", ["last week", None])
def test_ckanext_dcat_mapper_non_date_or_missing_modified_gives_no_date_modified(modified: str | None) -> None:
    """A ``dcterms:modified`` that is not a date, or absent, leaves the root without ``dateModified`` (#749)."""
    graph = _base_graph()
    if modified is not None:
        graph.add((SUBJECT, DCTERMS.modified, Literal(modified)))

    root = next(item for item in json.loads(_mapped_arc_json(graph))["@graph"] if item.get("@id") == "./")

    assert "dateModified" not in root


def test_ckanext_dcat_mapper_identifier_uses_shared_sanitize() -> None:
    subject = URIRef("https://example.org/dataset/abc.123")
    graph = Graph()
    graph.add((subject, RDF.type, DCAT.Dataset))
    graph.add((subject, DCTERMS.title, Literal("Example")))

    harvested = list(_mapper().map_graph(graph, NO_DISCOVERY))[0]
    assert harvested.identifier == CkanextDcatMapper.sanitize_identifier(str(subject))


def test_ckanext_dcat_mapper_maps_keywords_and_language_comments() -> None:
    graph = _base_graph()
    graph.add((SUBJECT, DCAT.keyword, Literal("crop yield")))
    graph.add((SUBJECT, DCAT.keyword, Literal("nutrient efficiency")))
    graph.add((SUBJECT, DCTERMS.language, Literal("en")))

    arc_json = _mapped_arc_json(graph)
    keywords = _comment_text(arc_json, "Keywords")
    assert keywords is not None
    assert "crop yield" in keywords
    assert "nutrient efficiency" in keywords
    assert _comment_text(arc_json, "Language") == "en"


def test_ckanext_dcat_mapper_maps_publisher_org_name() -> None:
    graph = _base_graph()
    org = URIRef("https://agrihub.example.org/organization/1")
    graph.add((SUBJECT, DCTERMS.publisher, org))
    graph.add((org, FOAF.name, Literal("WZW - Lehrstuhl für Bodenkunde")))

    arc_json = _mapped_arc_json(graph)
    assert _comment_text(arc_json, "Publisher") == "WZW - Lehrstuhl für Bodenkunde"


def test_ckanext_dcat_mapper_maps_creator_person_to_author_contact() -> None:
    """#528: a ``dct:creator`` ``foaf:Person`` becomes an ARC contact with the ``author`` role."""
    graph = _base_graph()
    creator = BNode()
    graph.add((SUBJECT, DCTERMS.creator, creator))
    graph.add((creator, RDF.type, FOAF.Person))
    graph.add((creator, FOAF.name, Literal("Sebastian Burkhart")))
    graph.add((creator, FOAF.mbox, URIRef("mailto:sebastian.burkhart@hswt.de")))

    arc = ARC.from_rocrate_json_string(_mapped_arc_json(graph))

    contacts = list(arc.Contacts)
    assert len(contacts) == 1
    assert (contacts[0].FirstName, contacts[0].LastName) == ("Sebastian", "Burkhart")
    assert contacts[0].EMail == "sebastian.burkhart@hswt.de"
    assert [role.Name for role in contacts[0].Roles] == ["author"]


def test_ckanext_dcat_mapper_creator_without_mbox_has_no_email() -> None:
    graph = _base_graph()
    creator = BNode()
    graph.add((SUBJECT, DCTERMS.creator, creator))
    graph.add((creator, RDF.type, FOAF.Person))
    graph.add((creator, FOAF.name, Literal("Sebastian Burkhart")))

    arc = ARC.from_rocrate_json_string(_mapped_arc_json(graph))

    contacts = list(arc.Contacts)
    assert len(contacts) == 1
    assert (contacts[0].FirstName, contacts[0].LastName) == ("Sebastian", "Burkhart")
    assert not contacts[0].EMail


def test_ckanext_dcat_mapper_one_word_creator_becomes_creator_organization_comment() -> None:
    """A creator without a given name (``FAO``) is an organisation: Comment, not contact; record still maps."""
    graph = _base_graph()
    creator = BNode()
    graph.add((SUBJECT, DCTERMS.creator, creator))
    graph.add((creator, RDF.type, FOAF.Person))
    graph.add((creator, FOAF.name, Literal("FAO")))
    graph.add((creator, FOAF.mbox, URIRef("mailto:faostat@fao.org")))

    arc_json = _mapped_arc_json(graph)

    assert not list(ARC.from_rocrate_json_string(arc_json).Contacts)
    assert _comment_text(arc_json, "Creator Organization") == "FAO"


def test_ckanext_dcat_mapper_dataset_without_creator_has_no_contacts() -> None:
    arc_json = _mapped_arc_json(_base_graph())

    assert not list(ARC.from_rocrate_json_string(arc_json).Contacts)
    assert _comment_text(arc_json, "Creator Organization") is None


def test_ckanext_dcat_mapper_unwraps_ckan_raw_json_contact_point() -> None:
    """ckanext-dcat sometimes serializes CKAN's raw maintainer JSON string as vcard:fn."""
    graph = _base_graph()
    contact = URIRef("https://agrihub.example.org/dataset/0555406d#contact")
    graph.add((SUBJECT, DCAT.contactPoint, contact))
    graph.add((
        contact,
        VCARD.fn,
        Literal('{"maintainer_name": "Merve Mentese", "maintainer_email": "hilal.mentese@tum.de"}'),
    ))

    arc_json = _mapped_arc_json(graph)
    contact_text = _comment_text(arc_json, "Contact Point")
    assert contact_text == "Merve Mentese <hilal.mentese@tum.de>"


def test_ckanext_dcat_mapper_unwraps_ckan_raw_json_array_publisher() -> None:
    """CKAN's raw ``author``/``maintainer`` package fields are single-element JSON arrays."""
    graph = _base_graph()
    org = URIRef("https://agrihub.example.org/organization/3")
    graph.add((SUBJECT, DCTERMS.publisher, org))
    graph.add((
        org,
        FOAF.name,
        Literal(
            '[{"maintainer_email": "david.gackstetter@tum.de", '
            '"maintainer_name": "David Gackstetter", "phone": "", "role": ""}]'
        ),
    ))

    arc_json = _mapped_arc_json(graph)
    assert _comment_text(arc_json, "Publisher") == "David Gackstetter <david.gackstetter@tum.de>"


def test_ckanext_dcat_mapper_falls_back_to_raw_text_for_unparseable_org_label() -> None:
    graph = _base_graph()
    org = URIRef("https://agrihub.example.org/organization/2")
    graph.add((SUBJECT, DCTERMS.publisher, org))
    graph.add((org, FOAF.name, Literal("{not valid json")))

    arc_json = _mapped_arc_json(graph)
    assert _comment_text(arc_json, "Publisher") == "{not valid json"


def test_ckanext_dcat_mapper_maps_distribution_table_details() -> None:
    graph = _base_graph()
    dist = URIRef("https://agrihub.example.org/dataset/0555406d/resource/a")
    graph.add((SUBJECT, DCAT.distribution, dist))
    graph.add((dist, RDF.type, DCAT.Distribution))
    graph.add((dist, DCTERMS.title, Literal("Project Information")))
    graph.add((dist, DCTERMS.format, Literal("HTML")))
    graph.add((dist, DCAT.accessURL, URIRef("https://example.org/soil3")))

    arc_json = _mapped_arc_json(graph)
    assert "Project Information" in arc_json
    assert "HTML" in arc_json
    assert "https://example.org/soil3" in arc_json


def _rocrate_license_text(arc_json: str) -> str | None:
    graph = json.loads(arc_json)["@graph"]
    root = next(node for node in graph if node.get("@id") == "./")
    license_id = root["license"]["@id"]
    node = next(node for node in graph if node.get("@id") == license_id)
    text = node.get("text")
    return str(text) if text is not None else None


def test_ckanext_dcat_mapper_sets_arc_license_from_distribution_without_comment() -> None:
    """#530 / #672: dcterms:license → ARC.License only; no Comment dual-write."""
    graph = _base_graph()
    dist = URIRef("https://agrihub.example.org/dataset/0555406d/resource/a")
    graph.add((SUBJECT, DCAT.distribution, dist))
    graph.add((dist, RDF.type, DCAT.Distribution))
    graph.add((dist, DCTERMS.license, URIRef("https://opendefinition.org/od/2.1/en/")))
    graph.add((dist, DCAT.accessURL, URIRef("https://example.org/soil3")))

    arc_json = _mapped_arc_json(graph)
    assert _rocrate_license_text(arc_json) == "https://opendefinition.org/od/2.1/en/"
    assert _comment_text(arc_json, "License") is None
    assert 'Comment {Name = "License"' not in arc_json


def test_ckanext_dcat_mapper_uses_blank_license_document_title_from_distribution() -> None:
    """#530: a blank dct:LicenseDocument yields its dct:title as the ARC licence text."""
    graph = _base_graph()
    dist = URIRef("https://agrihub.example.org/dataset/0555406d/resource/a")
    licence = BNode()
    graph.add((SUBJECT, DCAT.distribution, dist))
    graph.add((dist, RDF.type, DCAT.Distribution))
    graph.add((dist, DCTERMS.license, licence))
    graph.add((licence, RDF.type, DCTERMS.LicenseDocument))
    graph.add((licence, DCTERMS.title, Literal("Other (Not Open)")))
    graph.add((licence, DCTERMS.identifier, Literal("other-closed")))
    graph.add((dist, DCAT.accessURL, URIRef("https://example.org/soil3")))

    arc_json = _mapped_arc_json(graph)
    assert _rocrate_license_text(arc_json) == "Other (Not Open)"
    assert _comment_text(arc_json, "License") is None


def test_ckanext_dcat_mapper_uses_blank_license_document_title_from_dataset() -> None:
    graph = _base_graph()
    licence = BNode()
    graph.add((SUBJECT, DCTERMS.license, licence))
    graph.add((licence, RDF.type, DCTERMS.LicenseDocument))
    graph.add((licence, DCTERMS.title, Literal("Other (Not Open)")))

    arc_json = _mapped_arc_json(graph)
    assert _rocrate_license_text(arc_json) == "Other (Not Open)"
    assert _comment_text(arc_json, "License") is None


def test_ckanext_dcat_mapper_uses_blank_license_document_identifier_without_title() -> None:
    graph = _base_graph()
    licence = BNode()
    graph.add((SUBJECT, DCTERMS.license, licence))
    graph.add((licence, RDF.type, DCTERMS.LicenseDocument))
    graph.add((licence, DCTERMS.identifier, Literal("other-closed")))

    arc_json = _mapped_arc_json(graph)
    assert _rocrate_license_text(arc_json) == "other-closed"
    assert _comment_text(arc_json, "License") is None


def test_ckanext_dcat_mapper_blank_license_without_title_or_identifier_keeps_arctrl_default() -> None:
    graph = _base_graph()
    licence = BNode()
    graph.add((SUBJECT, DCTERMS.license, licence))
    graph.add((licence, RDF.type, DCTERMS.LicenseDocument))

    arc_json = _mapped_arc_json(graph)
    assert _rocrate_license_text(arc_json) == "ALL RIGHTS RESERVED BY THE AUTHORS"
    assert _comment_text(arc_json, "License") is None


def test_ckanext_dcat_mapper_sets_arc_license_from_dataset() -> None:
    graph = _base_graph()
    graph.add((SUBJECT, DCTERMS.license, Literal("Other (Attribution)")))

    arc_json = _mapped_arc_json(graph)
    assert _rocrate_license_text(arc_json) == "Other (Attribution)"
    assert _comment_text(arc_json, "License") is None


def test_ckanext_dcat_mapper_joins_several_distribution_licenses() -> None:
    graph = _base_graph()
    dist = URIRef("https://agrihub.example.org/dataset/0555406d/resource/a")
    graph.add((SUBJECT, DCAT.distribution, dist))
    graph.add((dist, RDF.type, DCAT.Distribution))
    graph.add((dist, DCTERMS.license, URIRef("https://opendefinition.org/od/2.1/en/")))
    graph.add((dist, DCTERMS.license, Literal("Other (Attribution)")))

    arc_json = _mapped_arc_json(graph)
    assert _rocrate_license_text(arc_json) == ("Other (Attribution); https://opendefinition.org/od/2.1/en/")


def test_ckanext_dcat_mapper_joins_iri_license_and_blank_license_document_title() -> None:
    graph = _base_graph()
    dist_a = URIRef("https://agrihub.example.org/dataset/0555406d/resource/a")
    dist_b = URIRef("https://agrihub.example.org/dataset/0555406d/resource/b")
    licence = BNode()
    for dist in (dist_a, dist_b):
        graph.add((SUBJECT, DCAT.distribution, dist))
        graph.add((dist, RDF.type, DCAT.Distribution))
    graph.add((dist_a, DCTERMS.license, URIRef("https://opendefinition.org/od/2.1/en/")))
    graph.add((dist_b, DCTERMS.license, licence))
    graph.add((licence, RDF.type, DCTERMS.LicenseDocument))
    graph.add((licence, DCTERMS.title, Literal("Other (Not Open)")))

    arc_json = _mapped_arc_json(graph)
    assert _rocrate_license_text(arc_json) == "Other (Not Open); https://opendefinition.org/od/2.1/en/"


def test_ckanext_dcat_mapper_missing_license_keeps_arctrl_default() -> None:
    arc_json = _mapped_arc_json(_base_graph())
    assert _rocrate_license_text(arc_json) == "ALL RIGHTS RESERVED BY THE AUTHORS"
    assert _comment_text(arc_json, "License") is None


def test_ckanext_dcat_mapper_does_not_emit_data_catalog_comment() -> None:
    arc_json = _mapped_arc_json(_base_graph())
    assert _comment_text(arc_json, "Data Catalog") is None


def test_ckanext_dcat_mapper_spatial_extent_holds_point_wkt() -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    graph.add((location, _LOCN.geometry, Literal("POINT (11.69 48.40)", datatype=_GSP.wktLiteral)))

    results = list(_mapper().map_graph(graph, NO_DISCOVERY))
    assert len(results) == 1
    assert _comment_text(results[0].arc_json, "Spatial Extent") == "POINT (11.69 48.40)"
    assert results[0].warnings == ()


def test_ckanext_dcat_mapper_spatial_extent_holds_multipolygon_wkt_verbatim() -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    wkt = (
        "MULTIPOLYGON (((11.6 48.3, 11.7 48.3, 11.7 48.4, 11.6 48.3)), ((12.0 49.0, 12.1 49.0, 12.1 49.1, 12.0 49.0)))"
    )
    graph.add((location, _LOCN.geometry, Literal(wkt, datatype=_GSP.wktLiteral)))

    assert _comment_text(_mapped_arc_json(graph), "Spatial Extent") == wkt


def test_ckanext_dcat_mapper_spatial_extent_keeps_placeholder_for_geojson_only_location() -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    geojson = '{"type": "Point", "coordinates": [11.69, 48.4]}'
    graph.add((location, _LOCN.geometry, Literal(geojson, datatype=_GSP.geoJSONLiteral)))

    arc_json = _mapped_arc_json(graph)
    assert (
        _comment_text(arc_json, "Spatial Extent")
        == "Geographic extent provided by the source RDI (see the RDI record)."
    )


def test_ckanext_dcat_mapper_spatial_extent_joins_several_wkt_literals_sorted() -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    graph.add((location, _LOCN.geometry, Literal("POINT (2 2)", datatype=_GSP.wktLiteral)))
    graph.add((location, _LOCN.geometry, Literal("POINT (1 1)", datatype=_GSP.wktLiteral)))

    assert _comment_text(_mapped_arc_json(graph), "Spatial Extent") == "POINT (1 1); POINT (2 2)"


def test_ckanext_dcat_mapper_omits_spatial_extent_without_dct_spatial() -> None:
    assert _comment_text(_mapped_arc_json(_base_graph()), "Spatial Extent") is None


def test_ckanext_dcat_mapper_from_config_applies_spatial_extent_max_chars() -> None:
    config = MapperConfig(ckanext_dcat=CkanextDcatMapperConfig(spatial_extent_max_chars=50))
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    wkt = "POINT (1." + "1" * 44 + " 1." + "1" * 43 + ")"
    assert len(wkt) == 100
    graph.add((location, _LOCN.geometry, Literal(wkt, datatype=_GSP.wktLiteral)))

    mapper = CkanextDcatMapper.from_config(config)
    results = list(mapper.map_graph(graph, NO_DISCOVERY))
    assert len(results) == 1
    harvested = results[0]
    arc_json = harvested.arc_json

    assert (
        _comment_text(arc_json, "Spatial Extent")
        == "Geographic extent provided by the source RDI (see the RDI record)."
    )
    assert wkt not in arc_json
    assert len(harvested.warnings) == 1
    assert "spatial_extent_max_chars=50" in harvested.warnings[0]


def test_ckanext_dcat_mapper_default_cap_keeps_a_12000_char_wkt() -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    wkt = "MULTIPOLYGON(" + "(0 0, 1 1, 2 2)," * 740 + "(0 0, 1 1, 2 2))"
    assert 11_500 < len(wkt) < 15_000
    graph.add((location, _LOCN.geometry, Literal(wkt, datatype=_GSP.wktLiteral)))

    arc_json = _mapped_arc_json(graph)

    assert _comment_text(arc_json, "Spatial Extent") == wkt


def test_ckanext_dcat_mapper_keeps_placeholder_and_warns_for_wkt_over_the_cap(
    caplog: pytest.LogCaptureFixture,
) -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    huge_wkt = "MULTIPOLYGON(" + "(0 0, 1 1, 2 2)," * 1000 + "(0 0, 1 1, 2 2))"
    assert len(huge_wkt) > 15_000
    graph.add((location, _LOCN.geometry, Literal(huge_wkt, datatype=_GSP.wktLiteral)))

    with caplog.at_level(logging.WARNING):
        results = list(_mapper().map_graph(graph, NO_DISCOVERY))
    assert len(results) == 1
    harvested = results[0]
    arc_json = harvested.arc_json

    assert (
        _comment_text(arc_json, "Spatial Extent")
        == "Geographic extent provided by the source RDI (see the RDI record)."
    )
    assert huge_wkt not in arc_json
    log_warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any(str(SUBJECT) in m and str(len(huge_wkt)) in m for m in log_warnings)
    assert len(harvested.warnings) == 1
    assert str(SUBJECT) in harvested.warnings[0]
    assert str(len(huge_wkt)) in harvested.warnings[0]


# --- Study Spatial Sampling bounding box from WKT (#756) ---------------------


def test_ckanext_dcat_mapper_polygon_wkt_gives_study_bounding_box() -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    wkt = "POLYGON ((11.0 48.0, 12.0 48.0, 12.0 49.5, 11.0 48.0))"
    graph.add((location, _LOCN.geometry, Literal(wkt, datatype=_GSP.wktLiteral)))

    arc_json = _mapped_arc_json(graph)

    # south west north east, from lon/lat pairs
    assert processing_parameters(arc_json, "Spatial Sampling") == {"Bounding Box": "48.0 11.0 49.5 12.0"}


def test_ckanext_dcat_mapper_point_wkt_gives_degenerate_bounding_box() -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    graph.add((location, _LOCN.geometry, Literal("POINT (11.69 48.40)", datatype=_GSP.wktLiteral)))

    arc_json = _mapped_arc_json(graph)

    assert processing_parameters(arc_json, "Spatial Sampling") == {"Bounding Box": "48.4 11.69 48.4 11.69"}


def test_ckanext_dcat_mapper_multipolygon_and_several_literals_give_one_covering_box() -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    multipolygon = "MULTIPOLYGON (((11 48, 12 48, 12 49, 11 48)), ((13 50, 14 50, 14 51, 13 50)))"
    graph.add((location, _LOCN.geometry, Literal(multipolygon, datatype=_GSP.wktLiteral)))
    graph.add((location, _LOCN.geometry, Literal("POINT (10.5 47.5)", datatype=_GSP.wktLiteral)))

    arc_json = _mapped_arc_json(graph)

    assert processing_parameters(arc_json, "Spatial Sampling") == {"Bounding Box": "47.5 10.5 51.0 14.0"}


def test_ckanext_dcat_mapper_wkt_over_the_cap_keeps_placeholder_and_still_gives_the_box() -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    huge_wkt = "MULTIPOLYGON(" + "(0 0, 1 1, 2 2)," * 1000 + "(0 0, 1 1, 5 7))"
    assert len(huge_wkt) > 15_000
    graph.add((location, _LOCN.geometry, Literal(huge_wkt, datatype=_GSP.wktLiteral)))

    arc_json = _mapped_arc_json(graph)

    assert (
        _comment_text(arc_json, "Spatial Extent")
        == "Geographic extent provided by the source RDI (see the RDI record)."
    )
    assert processing_parameters(arc_json, "Spatial Sampling") == {"Bounding Box": "0.0 0.0 7.0 5.0"}


@pytest.mark.parametrize("wkt", [None, "POINT EMPTY", "POLYGON EMPTY", "MULTIPOLYGON EMPTY"])
def test_ckanext_dcat_mapper_no_or_empty_wkt_gives_no_bounding_box_and_no_warning(wkt: str | None) -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    if wkt is not None:
        graph.add((location, _LOCN.geometry, Literal(wkt, datatype=_GSP.wktLiteral)))

    results = list(_mapper().map_graph(graph, NO_DISCOVERY))

    assert len(results) == 1
    assert "Spatial Sampling" not in results[0].arc_json
    assert results[0].warnings == ()


def test_ckanext_dcat_mapper_unparsable_wkt_warns_and_gives_no_box_but_harvests_the_dataset() -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    graph.add((location, _LOCN.geometry, Literal("POLYGON ((11 48, 12", datatype=_GSP.wktLiteral)))

    results = list(_mapper().map_graph(graph, NO_DISCOVERY))

    assert len(results) == 1
    harvested = results[0]
    assert "Spatial Sampling" not in harvested.arc_json
    assert root_title(harvested.arc_json) == "Soil³ - Sustainable Subsoil Management"
    assert len(harvested.warnings) == 1
    assert str(SUBJECT) in harvested.warnings[0]
    assert "Bounding Box" in harvested.warnings[0]


_CRS84 = "<http://www.opengis.net/def/crs/OGC/1.3/CRS84>"
_EPSG_4326 = "<http://www.opengis.net/def/crs/EPSG/0/4326>"


def test_ckanext_dcat_mapper_crs84_prefix_still_gives_the_box() -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    wkt = f"{_CRS84} POLYGON ((11.0 48.0, 12.0 48.0, 12.0 49.5, 11.0 48.0))"
    graph.add((location, _LOCN.geometry, Literal(wkt, datatype=_GSP.wktLiteral)))

    arc_json = _mapped_arc_json(graph)

    assert processing_parameters(arc_json, "Spatial Sampling") == {"Bounding Box": "48.0 11.0 49.5 12.0"}


def test_ckanext_dcat_mapper_other_crs_prefix_warns_with_the_crs_and_gives_no_box() -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    wkt = f"{_EPSG_4326} POLYGON ((48.0 11.0, 48.0 12.0, 49.5 12.0, 48.0 11.0))"
    graph.add((location, _LOCN.geometry, Literal(wkt, datatype=_GSP.wktLiteral)))

    results = list(_mapper().map_graph(graph, NO_DISCOVERY))

    assert len(results) == 1
    harvested = results[0]
    assert "Spatial Sampling" not in harvested.arc_json
    assert len(harvested.warnings) == 1
    assert "EPSG/0/4326" in harvested.warnings[0]


@pytest.mark.parametrize(
    "wkt",
    [
        "POINT (200 48)",
        "POINT (-181 48)",
        "POINT (11 91)",
        "POINT (11 -90.5)",
        "POLYGON ((11 48, 12 48, 12 95, 11 48))",
    ],
)
def test_ckanext_dcat_mapper_out_of_range_coordinate_warns_and_gives_no_box(wkt: str) -> None:
    graph = _base_graph()
    location = URIRef("https://agrihub.example.org/location/1")
    graph.add((SUBJECT, DCTERMS.spatial, location))
    graph.add((location, _LOCN.geometry, Literal(wkt, datatype=_GSP.wktLiteral)))

    results = list(_mapper().map_graph(graph, NO_DISCOVERY))

    assert len(results) == 1
    harvested = results[0]
    assert "Spatial Sampling" not in harvested.arc_json
    assert len(harvested.warnings) == 1
    assert str(SUBJECT) in harvested.warnings[0]
    assert "out of range" in harvested.warnings[0]


# --- no invented data files (#353) ------------------------------------------


def test_dataset_processing_does_not_invent_data_files_or_sources_in_ro_crate() -> None:
    assert invented_data_entities(_mapped_arc_json(_base_graph())) == []


def test_dataset_processing_keeps_its_parameters() -> None:
    graph = _base_graph()
    graph.add((SUBJECT, DCAT.keyword, Literal("soil")))
    graph.add((SUBJECT, DCAT.keyword, Literal("subsoil")))
    graph.add((SUBJECT, DCTERMS.language, Literal("en")))

    arc_json = _mapped_arc_json(graph)
    parameters = processing_parameters(arc_json, "Dataset Processing")

    assert parameters["Processing Description"] == "Published dataset metadata harvested via DCAT-AP."
    assert "Keywords" not in parameters
    assert parameters["Language"] == "en"
    keywords = _comment_text(arc_json, "Keywords")
    assert keywords is not None
    assert set(keywords.split(", ")) == {"soil", "subsoil"}
    assert _comment_text(arc_json, "keyword [soil]") == "soil"
    assert _comment_text(arc_json, "keyword [subsoil]") == "subsoil"


def test_assay_output_uri_is_unchanged() -> None:
    graph = _base_graph()
    distribution = URIRef("https://agrihub.example.org/dataset/0555406d/resource/1")
    graph.add((SUBJECT, DCAT.distribution, distribution))
    graph.add((distribution, DCAT.accessURL, URIRef("https://example.org/soil3")))

    assert assay_output_uri(_mapped_arc_json(graph)) == "https://example.org/soil3"


def test_dataset_with_access_url_has_no_invented_source_sample_in_ro_crate() -> None:
    graph = _base_graph()
    distribution = URIRef("https://agrihub.example.org/dataset/0555406d/resource/1")
    graph.add((SUBJECT, DCAT.distribution, distribution))
    graph.add((distribution, DCAT.accessURL, URIRef("https://example.org/soil3")))

    ids = [item.get("@id") for item in json.loads(_mapped_arc_json(graph))["@graph"]]

    assert "#Source_Dataset_Source" not in ids


def test_dataset_without_distribution_has_no_uri_entity_for_the_dataset_iri() -> None:
    arc_json = _mapped_arc_json(_base_graph())

    uri_entities = [item for item in json.loads(arc_json)["@graph"] if item.get("@type") == "URI"]
    assert uri_entities == []


def test_dataset_without_distribution_has_no_assay_table_and_keeps_its_landing_page() -> None:
    arc_json = _mapped_arc_json(_base_graph())

    arc = ARC.from_rocrate_json_string(arc_json)
    assert [table.Name for assay in arc.Assays for table in assay.Tables] == []
    assert _comment_text(arc_json, "Landing Page") == str(SUBJECT)


def test_comment_only_assay_table_has_no_input_column() -> None:
    graph = _base_graph()
    distribution = URIRef("https://agrihub.example.org/dataset/0555406d/resource/1")
    graph.add((SUBJECT, DCAT.distribution, distribution))
    graph.add((distribution, DCTERMS.title, Literal("Soil³ data package")))

    arc = ARC.from_rocrate_json_string(_mapped_arc_json(graph))

    (table,) = [table for assay in arc.Assays for table in assay.Tables]
    assert table.RowCount == 1
    assert not any(column.header.is_input for column in table.Columns)


def test_dataset_without_url_keeps_a_one_row_assay_table_and_its_landing_page() -> None:
    graph = _base_graph()
    distribution = URIRef("https://agrihub.example.org/dataset/0555406d/resource/1")
    graph.add((SUBJECT, DCAT.distribution, distribution))
    graph.add((distribution, DCTERMS.title, Literal("Soil³ data package")))
    arc_json = _mapped_arc_json(graph)

    arc = ARC.from_rocrate_json_string(arc_json)
    (table,) = [table for assay in arc.Assays for table in assay.Tables if table.Name == "Measurement"]
    headers = {str(column.header): str(column.cells[0]) for column in table.Columns}
    assert table.RowCount == 1
    assert not any(column.header.is_output for column in table.Columns)
    assert headers["Comment [Distribution Title]"] == "Soil³ data package"
    assert _comment_text(arc_json, "Landing Page") == str(SUBJECT)


def test_ckanext_dcat_mapper_dataset_without_landing_page_still_gets_landing_page_comment() -> None:
    arc_json = _mapped_arc_json(_base_graph())
    assert _comment_text(arc_json, "Landing Page") is not None


def test_ckanext_dcat_mapper_landing_page_defaults_to_the_dataset_iri() -> None:
    arc_json = _mapped_arc_json(_base_graph())
    assert _comment_text(arc_json, "Landing Page") == str(SUBJECT)


def test_ckanext_dcat_mapper_explicit_landing_page_wins_over_the_dataset_iri() -> None:
    graph = _base_graph()
    graph.add((SUBJECT, DCAT.landingPage, URIRef("https://example.org/landing/soil3")))
    arc_json = _mapped_arc_json(graph)
    assert _comment_text(arc_json, "Landing Page") == "https://example.org/landing/soil3"


def test_ckanext_dcat_mapper_several_landing_pages_give_one_deterministic_comment() -> None:
    first = URIRef("https://example.org/landing/a")
    second = URIRef("https://example.org/landing/b")
    values = []
    for order in ((first, second), (second, first)):
        graph = _base_graph()
        for landing_page in order:
            graph.add((SUBJECT, DCAT.landingPage, landing_page))
        arc_json = _mapped_arc_json(graph)
        assert json.loads(arc_json)["@graph"]
        assert arc_json.count('"Landing Page"') == 1
        values.append(_comment_text(arc_json, "Landing Page"))
    assert values == [str(first), str(first)]


def test_ckanext_dcat_mapper_non_http_dataset_iri_without_landing_page_has_no_landing_page_comment() -> None:
    subject = URIRef("urn:uuid:0555406d-1f5c-4b0e-9a57-3f1c2d4b6a10")
    graph = Graph()
    graph.add((subject, RDF.type, DCAT.Dataset))
    graph.add((subject, DCTERMS.title, Literal("Anonymous dataset")))
    distribution = URIRef("https://example.org/anonymous/download")
    graph.add((subject, DCAT.distribution, distribution))
    graph.add((distribution, DCAT.accessURL, distribution))
    arc_json = _mapped_arc_json(graph)
    assert root_title(arc_json) == "Anonymous dataset"
    assert _comment_text(arc_json, "Landing Page") is None


def test_ckanext_dcat_mapper_adds_no_url_comment() -> None:
    graph = _base_graph()
    graph.add((SUBJECT, DCAT.landingPage, URIRef("https://example.org/landing/soil3")))
    arc_json = _mapped_arc_json(graph)
    assert _comment_text(arc_json, "Landing Page") == "https://example.org/landing/soil3"
    assert _comment_text(arc_json, "URL") is None


def test_ckanext_dcat_mapper_non_http_landing_page_falls_back_to_the_dataset_iri() -> None:
    graph = _base_graph()
    graph.add((SUBJECT, DCAT.landingPage, URIRef("mailto:data@example.org")))
    arc_json = _mapped_arc_json(graph)
    assert _comment_text(arc_json, "Landing Page") == str(SUBJECT)
