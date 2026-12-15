"""e!DAL keeps its ARC identity when the sitemap URL changes (#753): golden crate for ``10.5447/ipk/2011/0``."""

from __future__ import annotations

import json
from pathlib import Path

from rdflib import Graph

from middleware.payload.linked_data_mapper import MappingContext, as_source_url
from middleware.payload.linked_data_mapper.general_schema_org_mapper import GeneralSchemaOrgMapper
from middleware.payload.mapper_config import IdentifierSource
from middleware.payload.placeholders import PlaceholderConfig

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
_SOURCE = _FIXTURES / "edal_source" / "10_5447_ipk_2011_0.jsonld"
_GOLDEN = _FIXTURES / "arc_export" / "edal" / "10_5447_ipk_2011_0" / "ro-crate-metadata.json"
_LANDING_URL = (
    "https://doi.ipk-gatersleben.de/DOI/14f89a21-e457-4a88-aa35-fc4018c92ec4/f3fe4501-240b-42a8-862c-619fb79628ef/2"
)


def _crate_from_landing_url(identifier_source: IdentifierSource) -> str:
    """Map the captured page as discovered at its landing URL (remote schema.org context replaced by @vocab)."""
    payload = _SOURCE.read_text(encoding="utf-8").replace(
        '"@context": "http://schema.org"', '"@context": {"@vocab": "http://schema.org/"}'
    )
    graph = Graph()
    graph.parse(data=payload, format="json-ld")
    mapper = GeneralSchemaOrgMapper(PlaceholderConfig(unrendered_templates=True), identifier_source=identifier_source)
    (harvested,) = mapper.map_graph(graph, MappingContext(source_url=as_source_url(_LANDING_URL)))
    return harvested.arc_json


def _without_serialisation_time(crate: str) -> str:
    """Drop ``sdDatePublished`` (the time the crate was written); keep everything else byte for byte."""
    data = json.loads(crate)
    for node in data["@graph"]:
        node.pop("sdDatePublished", None)
    return json.dumps(data, ensure_ascii=False, indent=2)


def test_dataset_url_from_landing_url_reproduces_committed_edal_crate() -> None:
    """With ``dataset_url`` a landing-URL discovery yields the crate committed under the old sitemap URL."""
    crate = _crate_from_landing_url(IdentifierSource.dataset_url)
    golden = _GOLDEN.read_text(encoding="utf-8")
    assert _without_serialisation_time(crate) == _without_serialisation_time(golden)


def test_source_url_from_landing_url_does_not_reproduce_committed_edal_crate() -> None:
    """Control: without ``dataset_url`` the same discovery gives a different id (the duplicate-ARC bug)."""
    crate = _crate_from_landing_url(IdentifierSource.source_url)
    root = next(node for node in json.loads(crate)["@graph"] if node["@id"] == "./")
    assert root["identifier"] != "doi_org_10_5447_ipk_2011_0"
    assert _without_serialisation_time(crate) != _without_serialisation_time(_GOLDEN.read_text(encoding="utf-8"))
