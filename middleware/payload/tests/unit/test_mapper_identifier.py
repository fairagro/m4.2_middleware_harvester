"""Schema.org mapper identifier resolution unit tests."""

import json
from typing import Any

import pytest
from mapper_test_helpers import (
    BLANK_NODE_ID,
    NO_DISCOVERY,
    OPENAGRAR_PROPERTYVALUE_DOI,
    alternate_identifier_values,
    dual_doi_payload,
    edal_pgp_replicate_payload,
    first_harvest,
    pangaea_doi_graph,
    parse_jsonld,
    root_identifier,
)
from pydantic import ValidationError
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF

from middleware.payload.linked_data_mapper import LinkedDataMapper, MappingContext, as_source_url
from middleware.payload.linked_data_mapper.general_schema_org_mapper import GeneralSchemaOrgMapper
from middleware.payload.linked_data_mapper.stable_graph import SCHEMA_ORG_NAMESPACES
from middleware.payload.mapper_config import IdentifierSource, MapperConfig
from middleware.payload.placeholders import PlaceholderConfig


def test_as_source_url_preserves_original_string() -> None:
    """HttpUrl re-serialization must not rewrite discovery URLs used for stable identifiers."""
    raw = "https://www.openagrar.de/receive/openagrar_mods_00107322/päth"
    assert as_source_url(raw) == raw
    assert GeneralSchemaOrgMapper(PlaceholderConfig()).resolve_harvest_source_identifier(
        MappingContext(source_url=as_source_url(raw))
    ) == LinkedDataMapper.sanitize_identifier(raw)
    assert as_source_url("https://example.org") == "https://example.org"
    assert as_source_url("https://EXAMPLE.org/Path") == "https://EXAMPLE.org/Path"


def test_pick_canonical_doi_casefold_ties_prefer_lexicographic_original() -> None:
    left = ["10.1234/Ab", "10.1234/ab"]
    right = list(reversed(left))
    assert LinkedDataMapper.pick_canonical_doi(left) == LinkedDataMapper.pick_canonical_doi(right) == "10.1234/Ab"


def test_openagrar_with_doi_uses_harvest_source_id_not_doi() -> None:
    source_url = "https://www.openagrar.de/receive/openagrar_mods_00107322"
    harvested = first_harvest(
        GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(
            parse_jsonld(OPENAGRAR_PROPERTYVALUE_DOI),
            MappingContext(
                source_url=as_source_url(source_url),
                harvest_source_id="openagrar_mods_00107322",
            ),
        )
    )
    identifier = root_identifier(harvested.arc_json)
    assert identifier == "openagrar_mods_00107322"
    assert identifier != "10.3220/253-2025-42"
    assert "10.3220/253-2025-42" in harvested.arc_json


def test_openagrar_propertyvalue_doi_is_investigation_identifier_when_no_source_url() -> None:
    graph = parse_jsonld(OPENAGRAR_PROPERTYVALUE_DOI)
    subject = None
    for schema in SCHEMA_ORG_NAMESPACES:
        subjects = list(graph.subjects(RDF.type, schema.Dataset))
        if subjects:
            subject = subjects[0]
            break
    assert isinstance(subject, BNode)

    harvested = first_harvest(GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(graph, NO_DISCOVERY))
    identifier = root_identifier(harvested.arc_json)

    assert identifier == "10.3220/253-2025-42"
    assert not BLANK_NODE_ID.fullmatch(identifier)
    assert harvested.identifier == "10.3220/253-2025-42"
    assert '"@id":"URI=https://doi.org/10.3220/253-2025-42"' in harvested.arc_json
    assert '"@id":"URI="' not in harvested.arc_json


def test_openagrar_propertyvalue_doi_is_stable_across_parses() -> None:
    first = root_identifier(
        first_harvest(
            GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(
                parse_jsonld(OPENAGRAR_PROPERTYVALUE_DOI), NO_DISCOVERY
            )
        ).arc_json
    )
    second = root_identifier(
        first_harvest(
            GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(
                parse_jsonld(OPENAGRAR_PROPERTYVALUE_DOI), NO_DISCOVERY
            )
        ).arc_json
    )
    assert first == second == "10.3220/253-2025-42"


def test_openagrar_without_doi_uses_sanitized_source_url_without_pattern() -> None:
    graph = parse_jsonld(
        """
        {
          "@context": "https://schema.org/",
          "@type": "Dataset",
          "name": "C-Module"
        }
        """
    )
    source_url = "https://www.openagrar.de/receive/openagrar_mods_00107322"
    harvested = first_harvest(
        GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(
            graph, MappingContext(source_url=as_source_url(source_url))
        )
    )
    identifier = root_identifier(harvested.arc_json)
    assert identifier == "www_openagrar_de_receive_openagrar_mods_00107322"
    assert not BLANK_NODE_ID.fullmatch(identifier)


def test_openagrar_with_harvest_source_id_uses_catalog_id() -> None:
    graph = parse_jsonld(
        """
        {
          "@context": "https://schema.org/",
          "@type": "Dataset",
          "name": "C-Module"
        }
        """
    )
    source_url = "https://www.openagrar.de/receive/openagrar_mods_00107322"
    harvested = first_harvest(
        GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(
            graph,
            MappingContext(
                source_url=as_source_url(source_url),
                harvest_source_id="openagrar_mods_00107322",
            ),
        )
    )
    identifier = root_identifier(harvested.arc_json)
    assert identifier == "openagrar_mods_00107322"


def test_schema_org_without_stable_identifier_raises_and_does_not_use_blank_node() -> None:
    graph = parse_jsonld(
        """
        {
          "@context": "https://schema.org/",
          "@type": "Dataset",
          "name": "C-Module"
        }
        """
    )
    mapper = GeneralSchemaOrgMapper(PlaceholderConfig())
    with pytest.raises(ValueError, match="no stable identifier"):
        list(mapper.map_graph(graph, NO_DISCOVERY))


def test_http_dataset_id_is_kept_as_identifier() -> None:
    graph = Graph()
    schema = Namespace("https://schema.org/")
    dataset = URIRef("https://example.org/dataset/1")
    graph.add((dataset, RDF.type, schema.Dataset))
    graph.add((dataset, schema.name, Literal("Example Dataset")))

    identifier = root_identifier(
        first_harvest(GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(graph, NO_DISCOVERY)).arc_json
    )
    assert identifier == "example_org_dataset_1"


def test_assay_table_falls_back_to_dataset_iri_when_schema_url_missing() -> None:
    graph = Graph()
    schema = Namespace("https://schema.org/")
    dataset = URIRef("https://example.org/dataset/1")
    graph.add((dataset, RDF.type, schema.Dataset))
    graph.add((dataset, schema.name, Literal("Example Dataset")))

    arc_json = first_harvest(GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(graph, NO_DISCOVERY)).arc_json
    assert '"@id":"URI=https://example.org/dataset/1"' in arc_json
    assert '"@id":"URI="' not in arc_json


def test_schema_url_is_preferred_over_http_identifier_literal() -> None:
    graph = Graph()
    schema = Namespace("https://schema.org/")
    dataset = BNode()
    graph.add((dataset, RDF.type, schema.Dataset))
    graph.add((dataset, schema.name, Literal("Example Dataset")))
    graph.add((dataset, schema.identifier, Literal("https://example.org/other-id")))
    graph.add((dataset, schema.url, Literal("https://example.org/canonical")))

    identifier = root_identifier(
        first_harvest(GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(graph, NO_DISCOVERY)).arc_json
    )
    assert identifier == "example_org_canonical"


def test_multiple_schema_urls_pick_lexicographic_minimum_regardless_of_graph_order() -> None:
    schema = Namespace("https://schema.org/")

    def build(urls: list[str]) -> Graph:
        graph = Graph()
        dataset = BNode()
        graph.add((dataset, RDF.type, schema.Dataset))
        graph.add((dataset, schema.name, Literal("Multi URL Dataset")))
        for url in urls:
            graph.add((dataset, schema.url, Literal(url)))
        return graph

    first = root_identifier(
        first_harvest(
            GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(
                build(["https://example.org/zeta", "https://example.org/alpha"]), NO_DISCOVERY
            )
        ).arc_json
    )
    second = root_identifier(
        first_harvest(
            GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(
                build(["https://example.org/alpha", "https://example.org/zeta"]), NO_DISCOVERY
            )
        ).arc_json
    )
    assert first == second == "example_org_alpha"


def test_multiple_schema_urls_with_casefold_ties_are_stable() -> None:
    schema = Namespace("https://schema.org/")

    def build(urls: list[str]) -> Graph:
        graph = Graph()
        dataset = BNode()
        graph.add((dataset, RDF.type, schema.Dataset))
        graph.add((dataset, schema.name, Literal("Casefold tie URL Dataset")))
        for url in urls:
            graph.add((dataset, schema.url, Literal(url)))
        return graph

    urls_a = ["https://Example.org/Page", "https://example.org/page"]
    urls_b = list(reversed(urls_a))
    first = root_identifier(
        first_harvest(GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(build(urls_a), NO_DISCOVERY)).arc_json
    )
    second = root_identifier(
        first_harvest(GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(build(urls_b), NO_DISCOVERY)).arc_json
    )
    assert first == second == "Example_org_Page"


def test_assay_measurement_uri_stable_with_multiple_schema_urls() -> None:
    schema = Namespace("https://schema.org/")

    def build(urls: list[str]) -> Graph:
        graph = Graph()
        dataset = BNode()
        graph.add((dataset, RDF.type, schema.Dataset))
        graph.add((dataset, schema.name, Literal("Multi URL Assay Dataset")))
        for url in urls:
            graph.add((dataset, schema.url, Literal(url)))
        return graph

    first = first_harvest(
        GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(
            build(["https://example.org/zeta", "https://example.org/alpha"]), NO_DISCOVERY
        )
    ).arc_json
    second = first_harvest(
        GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(
            build(["https://example.org/alpha", "https://example.org/zeta"]), NO_DISCOVERY
        )
    ).arc_json
    assert '"@id":"URI=https://example.org/alpha"' in first
    assert '"@id":"URI=https://example.org/alpha"' in second
    assert root_identifier(first) == root_identifier(second) == "example_org_alpha"


def test_propertyvalue_without_doi_property_id_is_not_treated_as_doi() -> None:
    graph = Graph()
    schema = Namespace("https://schema.org/")
    dataset = BNode()
    graph.add((dataset, RDF.type, schema.Dataset))
    graph.add((dataset, schema.name, Literal("Example Dataset")))
    property_value = BNode()
    graph.add((dataset, schema.identifier, property_value))
    graph.add((property_value, RDF.type, schema.PropertyValue))
    graph.add((property_value, schema.value, Literal("10.3220/not-marked-as-doi")))

    with pytest.raises(ValueError, match="no stable identifier"):
        list(GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(graph, NO_DISCOVERY))


def test_named_property_value_with_doi_is_extracted() -> None:
    graph = Graph()
    schema = Namespace("https://schema.org/")
    dataset = BNode()
    graph.add((dataset, RDF.type, schema.Dataset))
    graph.add((dataset, schema.name, Literal("Named PV Dataset")))
    pv = URIRef("https://example.org/property-values/1")
    graph.add((dataset, schema.identifier, pv))
    graph.add((pv, RDF.type, schema.PropertyValue))
    graph.add((pv, schema.propertyID, Literal("DOI")))
    graph.add((pv, schema.value, Literal("10.1234/named-pv")))

    identifier = root_identifier(
        first_harvest(GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(graph, NO_DISCOVERY)).arc_json
    )
    assert identifier == "10.1234/named-pv"


def test_multi_doi_with_source_url_uses_harvest_identifier_and_preserves_alternate() -> None:
    mapper = GeneralSchemaOrgMapper(PlaceholderConfig())
    source_url = "https://www.openagrar.de/receive/openagrar_mods_00107508"
    payload = dual_doi_payload("10.5281/zenodo.15672440", "10.3220/253-2025-54")
    harvested = first_harvest(
        mapper.map_graph(
            parse_jsonld(payload),
            MappingContext(
                source_url=as_source_url(source_url),
                harvest_source_id="openagrar_mods_00107508",
            ),
        )
    )
    assert root_identifier(harvested.arc_json) == "openagrar_mods_00107508"
    assert alternate_identifier_values(harvested.arc_json) == ["10.5281/zenodo.15672440"]
    assert "10.3220/253-2025-54" in harvested.arc_json


def test_multi_doi_harvest_identifier_stable_under_permuted_jsonld_order() -> None:
    mapper = GeneralSchemaOrgMapper(PlaceholderConfig())
    source_url = "https://www.openagrar.de/receive/openagrar_mods_00107508"
    first_payload = dual_doi_payload("10.5281/zenodo.15672440", "10.3220/253-2025-54")
    second_payload = dual_doi_payload("10.3220/253-2025-54", "10.5281/zenodo.15672440")
    ctx = MappingContext(source_url=as_source_url(source_url), harvest_source_id="openagrar_mods_00107508")
    first = root_identifier(first_harvest(mapper.map_graph(parse_jsonld(first_payload), ctx)).arc_json)
    second = root_identifier(first_harvest(mapper.map_graph(parse_jsonld(second_payload), ctx)).arc_json)
    assert first == second == "openagrar_mods_00107508"


def test_single_doi_without_source_url_has_no_alternate_identifier_comment() -> None:
    harvested = first_harvest(
        GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(parse_jsonld(OPENAGRAR_PROPERTYVALUE_DOI), NO_DISCOVERY)
    )
    assert root_identifier(harvested.arc_json) == "10.3220/253-2025-42"
    assert not alternate_identifier_values(harvested.arc_json)


def test_shared_doi_on_two_pages_uses_distinct_harvest_identifiers() -> None:
    mapper = GeneralSchemaOrgMapper(PlaceholderConfig())
    graph = pangaea_doi_graph()
    url_a = "https://www.openagrar.de/receive/openagrar_mods_00088718"
    url_b = "https://www.openagrar.de/receive/openagrar_mods_00109919"
    id_a = root_identifier(
        first_harvest(
            mapper.map_graph(
                graph, MappingContext(source_url=as_source_url(url_a), harvest_source_id="openagrar_mods_00088718")
            )
        ).arc_json
    )
    id_b = root_identifier(
        first_harvest(
            mapper.map_graph(
                graph, MappingContext(source_url=as_source_url(url_b), harvest_source_id="openagrar_mods_00109919")
            )
        ).arc_json
    )
    assert id_a == "openagrar_mods_00088718"
    assert id_b == "openagrar_mods_00109919"
    assert id_a != id_b
    assert (
        "10.1594/PANGAEA.957630"
        in first_harvest(
            mapper.map_graph(
                graph, MappingContext(source_url=as_source_url(url_a), harvest_source_id="openagrar_mods_00088718")
            )
        ).arc_json
    )


def test_shared_doi_with_generic_source_url_uses_sanitized_page_url() -> None:
    mapper = GeneralSchemaOrgMapper(PlaceholderConfig())
    graph = pangaea_doi_graph()
    identifier = root_identifier(
        first_harvest(
            mapper.map_graph(graph, MappingContext(source_url=as_source_url("https://example.org/generic-page")))
        ).arc_json
    )
    assert identifier == "example_org_generic-page"
    assert identifier != "10.1594/PANGAEA.957630"


def test_sorcering_pair_pages_keep_distinct_harvest_identifiers() -> None:
    mapper = GeneralSchemaOrgMapper(PlaceholderConfig())
    graph_a = parse_jsonld(
        """
        {
          "@context": "https://schema.org/",
          "@type": "Dataset",
          "name": "Sorcering A",
          "identifier": [{
            "@type": "PropertyValue",
            "propertyID": "https://registry.identifiers.org/registry/doi",
            "value": "10.1234/sorcering-a"
          }]
        }
        """
    )
    graph_b = parse_jsonld(
        """
        {
          "@context": "https://schema.org/",
          "@type": "Dataset",
          "name": "Sorcering B",
          "identifier": [{
            "@type": "PropertyValue",
            "propertyID": "https://registry.identifiers.org/registry/doi",
            "value": "10.1234/sorcering-b"
          }]
        }
        """
    )
    url_a = "https://www.openagrar.de/receive/openagrar_mods_00100605"
    url_b = "https://www.openagrar.de/receive/openagrar_mods_00108456"
    id_a = root_identifier(
        first_harvest(
            mapper.map_graph(
                graph_a, MappingContext(source_url=as_source_url(url_a), harvest_source_id="openagrar_mods_00100605")
            )
        ).arc_json
    )
    id_b = root_identifier(
        first_harvest(
            mapper.map_graph(
                graph_b, MappingContext(source_url=as_source_url(url_b), harvest_source_id="openagrar_mods_00108456")
            )
        ).arc_json
    )
    assert id_a == "openagrar_mods_00100605"
    assert id_b == "openagrar_mods_00108456"
    assert (
        "10.1234/sorcering-a"
        in first_harvest(
            mapper.map_graph(
                graph_a, MappingContext(source_url=as_source_url(url_a), harvest_source_id="openagrar_mods_00100605")
            )
        ).arc_json
    )
    assert (
        "10.1234/sorcering-b"
        in first_harvest(
            mapper.map_graph(
                graph_b, MappingContext(source_url=as_source_url(url_b), harvest_source_id="openagrar_mods_00108456")
            )
        ).arc_json
    )


def test_multi_dataset_page_uses_per_subject_ids_not_shared_harvest_source() -> None:
    """Page-level harvest context must not collide Investigation.identifier across Datasets."""
    schema = Namespace("https://schema.org/")
    graph = Graph()
    alpha = URIRef("https://example.org/dataset/alpha")
    beta = URIRef("https://example.org/dataset/beta")
    for subject, title in ((alpha, "Dataset Alpha"), (beta, "Dataset Beta")):
        graph.add((subject, RDF.type, schema.Dataset))
        graph.add((subject, schema.name, Literal(title)))

    harvested = list(
        GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(
            graph,
            MappingContext(
                source_url=as_source_url("https://example.org/catalog/page"),
                harvest_source_id="catalog_page_1",
            ),
        )
    )
    assert len(harvested) == 2
    identifiers = [root_identifier(item.arc_json) for item in harvested]
    assert identifiers == ["example_org_dataset_alpha", "example_org_dataset_beta"]
    assert "catalog_page_1" not in identifiers


def test_edal_pgp_sibling_replicates_get_distinct_identifiers_not_title_slug() -> None:
    """Regression for issue #125.

    Three e!DAL-PGP DOIs share an 80+ char title
    differing only in a trailing "Replikat N" suffix, and expose no
    schema:identifier/url/sameAs. A title-derived identifier (truncated to 80
    chars) would collide across all three; the harvest-source-id/source-url
    cascade must not.
    """
    mapper = GeneralSchemaOrgMapper(PlaceholderConfig())
    identifiers = [
        root_identifier(
            first_harvest(
                mapper.map_graph(
                    parse_jsonld(edal_pgp_replicate_payload(n)),
                    MappingContext(source_url=as_source_url(f"https://doi.org/10.5447/ipk/2012/{n}")),
                )
            ).arc_json
        )
        for n in (1, 2, 3)
    ]
    assert len(set(identifiers)) == 3
    assert identifiers == [
        "doi_org_10_5447_ipk_2012_1",
        "doi_org_10_5447_ipk_2012_2",
        "doi_org_10_5447_ipk_2012_3",
    ]


def test_multi_dataset_yield_order_is_deterministic() -> None:
    """Multi-Dataset pages yield ARCs in stable subject order, not RDF insert order."""
    schema = Namespace("https://schema.org/")

    def build(order: list[tuple[str, str]]) -> Graph:
        graph = Graph()
        for iri, title in order:
            subject = URIRef(iri)
            graph.add((subject, RDF.type, schema.Dataset))
            graph.add((subject, schema.name, Literal(title)))
        return graph

    order_a = [
        ("https://example.org/dataset/zeta", "Zeta"),
        ("https://example.org/dataset/alpha", "Alpha"),
    ]
    order_b = list(reversed(order_a))
    ids_a = [
        root_identifier(item.arc_json)
        for item in GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(build(order_a), NO_DISCOVERY)
    ]
    ids_b = [
        root_identifier(item.arc_json)
        for item in GeneralSchemaOrgMapper(PlaceholderConfig()).map_graph(build(order_b), NO_DISCOVERY)
    ]
    assert ids_a == ids_b == ["example_org_dataset_alpha", "example_org_dataset_zeta"]


def test_dataset_url_source_ignores_landing_url_and_keeps_doi_org_id() -> None:
    """e!DAL moved its sitemap to landing URLs; ``dataset_url`` keeps the id derived from the page's own ``url``."""
    graph = parse_jsonld(
        """
        {
          "@context": {"@vocab": "https://schema.org/"},
          "@type": "Dataset",
          "url": "https://doi.org/10.5447/ipk/2011/0",
          "name": "e!DAL dataset"
        }
        """
    )
    landing_url = "https://doi.ipk-gatersleben.de:443/DOI/0b0cc0d9-0000-0000-0000-000000000000/2"
    harvested = first_harvest(
        GeneralSchemaOrgMapper(PlaceholderConfig(), identifier_source=IdentifierSource.dataset_url).map_graph(
            graph, MappingContext(source_url=as_source_url(landing_url))
        )
    )
    assert root_identifier(harvested.arc_json) == "doi_org_10_5447_ipk_2011_0"


def test_dataset_url_source_gives_same_id_for_two_discovery_urls() -> None:
    """The same page found under two sitemap URLs stays one ARC."""
    payload = """
        {
          "@context": {"@vocab": "https://schema.org/"},
          "@type": "Dataset",
          "url": "https://doi.org/10.5447/ipk/2011/0",
          "name": "e!DAL dataset"
        }
        """
    mapper = GeneralSchemaOrgMapper(PlaceholderConfig(), identifier_source=IdentifierSource.dataset_url)
    ids = {
        root_identifier(
            first_harvest(
                mapper.map_graph(parse_jsonld(payload), MappingContext(source_url=as_source_url(url)))
            ).arc_json
        )
        for url in (
            "https://doi.ipk-gatersleben.de:443/DOI/0b0cc0d9-0000-0000-0000-000000000000/2",
            "https://doi.ipk-gatersleben.de/DOI/0b0cc0d9-0000-0000-0000-000000000000/0b0cc0d9-1111-1111-1111-000000000000/2",
        )
    }
    assert ids == {"doi_org_10_5447_ipk_2011_0"}


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        (
            {"@id": "https://example.org/atid", "sameAs": "https://example.org/sameas"},
            "example_org_sameas",
        ),
        (
            {"@id": "https://example.org/atid", "identifier": "https://doi.org/10.1234/abc"},
            "example_org_atid",
        ),
        ({"identifier": "https://doi.org/10.1234/abc"}, "10.1234/abc"),
    ],
    ids=["sameAs-before-@id", "@id-before-DOI", "DOI-last"],
)
def test_dataset_url_source_without_url_falls_back_to_sameas_then_id_then_doi(
    extra: dict[str, str], expected: str
) -> None:
    """Without ``url``: ``sameAs``, then ``@id``, then the DOI; the discovery URL is never used."""
    payload = json.dumps({"@context": {"@vocab": "https://schema.org/"}, "@type": "Dataset", "name": "d", **extra})
    harvested = first_harvest(
        GeneralSchemaOrgMapper(PlaceholderConfig(), identifier_source=IdentifierSource.dataset_url).map_graph(
            parse_jsonld(payload), MappingContext(source_url=as_source_url("https://doi.ipk-gatersleben.de/DOI/x/2"))
        )
    )
    assert root_identifier(harvested.arc_json) == expected


def test_dataset_url_source_without_url_or_doi_fails_even_with_discovery_url() -> None:
    """The discovery URL is never a fallback: no page URL and no DOI means no stable identifier."""
    graph = parse_jsonld('{"@context": {"@vocab": "https://schema.org/"}, "@type": "Dataset", "name": "no ids"}')
    mapper = GeneralSchemaOrgMapper(PlaceholderConfig(), identifier_source=IdentifierSource.dataset_url)
    with pytest.raises(ValueError, match="no stable identifier"):
        list(
            mapper.map_graph(graph, MappingContext(source_url=as_source_url("https://doi.ipk-gatersleben.de/DOI/x/2")))
        )


@pytest.mark.parametrize(
    "kwargs", [{}, {"identifier_source": IdentifierSource.source_url}], ids=["default", "source_url"]
)
def test_source_url_identifier_source_keeps_sanitized_discovery_url(kwargs: dict[str, Any]) -> None:
    """Without ``dataset_url`` the id is still the sanitized discovery URL (BonaRes, Publisso unchanged)."""
    graph = parse_jsonld(
        """
        {
          "@context": {"@vocab": "https://schema.org/"},
          "@type": "Dataset",
          "url": "https://doi.org/10.5447/ipk/2011/0",
          "name": "e!DAL dataset"
        }
        """
    )
    source_url = "https://doi.ipk-gatersleben.de:443/DOI/0b0cc0d9-0000-0000-0000-000000000000/2"
    harvested = first_harvest(
        GeneralSchemaOrgMapper(PlaceholderConfig(), **kwargs).map_graph(
            graph, MappingContext(source_url=as_source_url(source_url))
        )
    )
    assert root_identifier(harvested.arc_json) == LinkedDataMapper.sanitize_identifier(source_url)
    assert root_identifier(harvested.arc_json) != "doi_org_10_5447_ipk_2011_0"


def test_unknown_identifier_source_is_rejected_and_names_allowed_values() -> None:
    """A typo such as ``doi`` fails at config load, listing the allowed values."""
    with pytest.raises(ValidationError) as exc_info:
        MapperConfig.model_validate({"schema_org_general": {"identifier_source": "doi"}})
    message = str(exc_info.value)
    assert "source_url" in message
    assert "dataset_url" in message


@pytest.mark.parametrize(
    "kwargs", [{}, {"identifier_source": IdentifierSource.dataset_url}], ids=["source_url", "dataset_url"]
)
def test_multi_dataset_page_ids_do_not_depend_on_identifier_source(kwargs: dict[str, Any]) -> None:
    """A page with several Datasets keeps its per-subject ids whatever ``identifier_source`` says."""
    schema = Namespace("https://schema.org/")
    graph = Graph()
    for subject, title in (
        (URIRef("https://example.org/dataset/alpha"), "Dataset Alpha"),
        (URIRef("https://example.org/dataset/beta"), "Dataset Beta"),
    ):
        graph.add((subject, RDF.type, schema.Dataset))
        graph.add((subject, schema.name, Literal(title)))

    harvested = list(
        GeneralSchemaOrgMapper(PlaceholderConfig(), **kwargs).map_graph(
            graph,
            MappingContext(
                source_url=as_source_url("https://example.org/catalog/page"),
                harvest_source_id="catalog_page_1",
            ),
        )
    )
    assert [root_identifier(item.arc_json) for item in harvested] == [
        "example_org_dataset_alpha",
        "example_org_dataset_beta",
    ]


def test_mapper_rejects_unknown_identifier_source_value() -> None:
    """A typo passed straight to the mapper must raise, not silently behave like ``source_url``."""
    with pytest.raises(ValueError, match="identifier_source"):
        GeneralSchemaOrgMapper(PlaceholderConfig(), identifier_source="dataset-url")  # type: ignore[arg-type]
