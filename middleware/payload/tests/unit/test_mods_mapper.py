"""Unit tests for ModsMapper."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from arctrl import ARC
from mapper_test_helpers import assay_output_uri, comment_text

from middleware.parsing.parser.mods_xml import ModsXmlParser
from middleware.payload.mapping_context import MappingContext
from middleware.payload.mods.mapper import ModsMapper
from middleware.payload.mods.models import ModsName, ModsPlace, ModsRecord
from middleware.payload.placeholders import PlaceholderConfig

_FIXTURE_OBJECT = (
    Path(__file__).resolve().parents[4]
    / "dev_environment"
    / "fixtures"
    / "openagrar"
    / "api"
    / "v2"
    / "objects"
    / "openagrar_mods_00110150"
)


def test_mods_mapper_maps_doi_licence_title_creators() -> None:
    record = ModsRecord(
        object_id="fixture_mods_1",
        title="Trap nest experiment data",
        abstract="Dataset abstract",
        doi="10.5073/20250926-163035-0",
        date_issued="2026-08-03",
        license_uri="http://www.mycore.org/classifications/mir_licenses#cc_by_4.0",
        names=[
            ModsName(
                given="Jana",
                family="Furtwengler",
                orcid="0009-0004-2610-6724",
                gnd="1256061514",
                affiliation="JKI",
                role_codes=["aut"],
            ),
            ModsName(given="Elias", family="Böckmann", orcid="0000-0002-4782-0714", role_codes=["aut"]),
        ],
        datafile_names=["Raw_data.xlsx"],
    )
    context = MappingContext(
        source_url="https://www.openagrar.de/receive/fixture_mods_1",
        harvest_source_id="fixture_mods_1",
    )
    arc = ModsMapper(PlaceholderConfig()).map_record(record, context)
    assert "Trap nest" in (arc.Title or "")
    assert arc.Description == "Dataset abstract"
    assert arc.Identifier == "fixture_mods_1"
    assert arc.Publications and arc.Publications[0].DOI == "10.5073/20250926-163035-0"
    assert len(list(arc.Contacts)) == 2
    assert arc.Contacts[0].FirstName == "Jana"
    assert arc.Contacts[0].ORCID == "0009-0004-2610-6724"
    assert any((r.Name or "").casefold() == "author" for r in arc.Contacts[0].Roles)
    assert arc.Publications[0].Authors == "J. Furtwengler; E. Böckmann"
    assert arc.License is not None
    assert "creativecommons.org/licenses/by/4.0" in arc.License.Content


def test_mods_mapper_openagrar_fixture_parity_fields() -> None:
    if not _FIXTURE_OBJECT.is_file():
        pytest.skip("OpenAgrar object fixture missing")
    record = ModsXmlParser().parse_object_xml(
        _FIXTURE_OBJECT.read_bytes(),
        discovery_identifier="openagrar_mods_00110150",
    )
    context = MappingContext(
        source_url="https://www.openagrar.de/receive/openagrar_mods_00110150",
        harvest_source_id="openagrar_mods_00110150",
    )
    arc = ModsMapper(PlaceholderConfig()).map_record(record, context)
    assert arc.Title and "Pemphredon lethifer" in arc.Title
    assert arc.Identifier == "openagrar_mods_00110150"
    assert arc.Publications and arc.Publications[0].DOI == "10.5073/20250926-163035-0"
    assert arc.License is not None
    assert "creativecommons.org/licenses/by/4.0" in arc.License.Content
    assert any(c.FirstName == "Jana" for c in arc.Contacts)
    assert arc.PublicReleaseDate == "2026-08-03"


def test_mods_mapper_refuses_missing_title() -> None:
    with pytest.raises(ValueError, match="no title"):
        ModsMapper().map_record(ModsRecord(object_id="x", doi="10.1/x"))


def test_mods_keywords_become_investigation_comments() -> None:
    record = ModsRecord(
        object_id="fixture_mods_kw",
        title="Keyworded dataset",
        keywords=["Soil", "soil", "Water"],
    )
    context = MappingContext(
        source_url="https://www.openagrar.de/receive/fixture_mods_kw",
        harvest_source_id="fixture_mods_kw",
    )
    arc = ModsMapper(PlaceholderConfig()).map_record(record, context)
    by_name = {c.Name: c.Value for c in arc.Comments if c.Name}
    assert by_name["Keywords"] == "Soil, Water"
    assert by_name["keyword [Soil]"] == "Soil"
    assert by_name["keyword [Water]"] == "Water"
    assert "keyword [soil]" not in by_name
    assert all(table.Name != "Data Collection" for study in arc.Studies for table in study.Tables)


def test_mods_mapper_orcid_url_normalizes_to_bare_id() -> None:
    record = ModsRecord(
        object_id="orcid_url_1",
        title="ORCID URL creator",
        doi="10.1/orcid-url",
        names=[
            ModsName(
                given="Jane",
                family="Doe",
                orcid="https://orcid.org/0000-0002-1825-0097",
                role_codes=["aut"],
            )
        ],
    )
    arc = ModsMapper(PlaceholderConfig()).map_record(
        record,
        MappingContext(source_url="https://example.org/receive/orcid_url_1", harvest_source_id="orcid_url_1"),
    )
    assert arc.Contacts[0].ORCID == "0000-0002-1825-0097"


def test_mods_mapper_invalid_orcid_string_leaves_orcid_empty() -> None:
    record = ModsRecord(
        object_id="orcid_bad_1",
        title="Invalid ORCID creator",
        doi="10.1/orcid-bad",
        names=[ModsName(given="Jane", family="Doe", orcid="not-an-orcid", role_codes=["aut"])],
    )
    arc = ModsMapper(PlaceholderConfig()).map_record(
        record,
        MappingContext(source_url="https://example.org/receive/orcid_bad_1", harvest_source_id="orcid_bad_1"),
    )
    assert not arc.Contacts[0].ORCID


def test_mods_mapper_gnd_only_leaves_orcid_empty() -> None:
    record = ModsRecord(
        object_id="gnd_only_1",
        title="GND only creator",
        doi="10.1/gnd-only",
        names=[ModsName(given="Jane", family="Doe", gnd="123456789", role_codes=["aut"])],
    )
    arc = ModsMapper(PlaceholderConfig()).map_record(
        record,
        MappingContext(source_url="https://example.org/receive/gnd_only_1", harvest_source_id="gnd_only_1"),
    )
    person = arc.Contacts[0]
    assert not person.ORCID
    assert [(c.Name, c.Value) for c in person.Comments] == [("GND", "123456789")]


def test_mods_assay_does_not_invent_dataset_source_input() -> None:
    record = ModsRecord(object_id="fixture_mods_2", title="No source dataset", doi="10.5073/no-source")
    context = MappingContext(
        source_url="https://www.openagrar.de/receive/fixture_mods_2",
        harvest_source_id="fixture_mods_2",
    )

    arc = ModsMapper(PlaceholderConfig()).map_record(record, context)

    assert "Source_Dataset_Source" not in str(arc.ToROCrateJsonString())


def test_mods_assay_without_source_url_has_no_empty_output_uri() -> None:
    record = ModsRecord(object_id="no_url_1", title="No source URL", doi="10.5073/no-url")
    context = MappingContext(harvest_source_id="no_url_1")

    arc = ModsMapper(PlaceholderConfig()).map_record(record, context)

    graph = json.loads(arc.ToROCrateJsonString())["@graph"]
    assert [node for node in graph if node.get("@type") == "URI"] == []


def test_mods_assay_output_uri_is_unchanged() -> None:
    record = ModsRecord(object_id="with_url_1", title="With source URL", doi="10.5073/with-url")
    context = MappingContext(source_url="https://www.openagrar.de/receive/with_url_1", harvest_source_id="with_url_1")

    arc = ModsMapper(PlaceholderConfig()).map_record(record, context)

    assert assay_output_uri(arc.ToROCrateJsonString()) == "https://www.openagrar.de/receive/with_url_1"


def test_mods_assay_without_url_and_comments_has_no_annotation_table() -> None:
    record = ModsRecord(object_id="bare_1", title="No URL, no comments", doi="10.5073/bare")
    context = MappingContext(harvest_source_id="bare_1")

    arc = ModsMapper(PlaceholderConfig()).map_record(record, context)

    read_back = ARC.from_rocrate_json_string(arc.ToROCrateJsonString())
    assert [list(assay.Tables) for assay in read_back.Assays] == [[]]


def test_mods_assay_without_url_keeps_comment_columns_only() -> None:
    record = ModsRecord(
        object_id="named_1",
        title="No URL, with datafile",
        doi="10.5073/named",
        datafile_names=["readme.txt"],
    )
    context = MappingContext(harvest_source_id="named_1")

    arc = ModsMapper(PlaceholderConfig()).map_record(record, context)

    read_back = ARC.from_rocrate_json_string(arc.ToROCrateJsonString())
    (table,) = [table for assay in read_back.Assays for table in assay.Tables]
    assert [(str(col.header), [str(cell) for cell in col.cells]) for col in table.Columns] == [
        ("Comment [Datafile Name]", ["readme.txt"])
    ]


def test_mods_license_alone_sets_arc_license_without_assay_or_investigation_comment() -> None:
    """#674 / #672: license_uri → ARC.License only; no Comment dual-write."""
    licence = "https://creativecommons.org/licenses/by/4.0/"
    record = ModsRecord(object_id="licensed_1", title="No URL, licensed", doi="10.5073/licensed", license_uri=licence)
    context = MappingContext(harvest_source_id="licensed_1")

    arc = ModsMapper(PlaceholderConfig()).map_record(record, context)
    arc_json = str(arc.ToROCrateJsonString())

    read_back = ARC.from_rocrate_json_string(arc_json)
    assert [list(assay.Tables) for assay in read_back.Assays] == [[]]
    assert comment_text(arc_json, "License") is None
    assert arc.License is not None
    assert arc.License.Content == licence


def test_mods_keywords_data_collection_invents_no_source_or_sample() -> None:
    record = ModsRecord(
        object_id="fixture_mods_3",
        title="Keyworded dataset",
        doi="10.5073/keywords",
        keywords=["barley", "drought"],
    )
    context = MappingContext(
        source_url="https://www.openagrar.de/receive/fixture_mods_3",
        harvest_source_id="fixture_mods_3",
    )

    arc_json = str(ModsMapper(PlaceholderConfig()).map_record(record, context).ToROCrateJsonString())

    assert "Source_Research_Subject" not in arc_json
    assert "#Sample_" not in arc_json
    assert '"keyword [barley]"' in arc_json
    assert '"keyword [drought]"' in arc_json


def _location_term(arc: ARC) -> tuple[str, str | None]:
    """Return (name, accession) of the single ``Location`` cell in the ``Spatial Sampling`` study table."""
    tables = [t for study in arc.Studies for t in study.Tables if t.Name == "Spatial Sampling"]
    assert len(tables) == 1
    table = tables[0]
    assert table.TryGetInputColumn() is None
    assert table.TryGetOutputColumn() is None
    assert table.ColumnCount == 1
    column = table.GetColumn(0)
    assert str(column.header) == "Parameter [Location]"
    term = column.cells[0].AsTerm
    return term.Name, term.TermAccessionNumber


def _record_with_places(*places: ModsPlace) -> ModsRecord:
    return ModsRecord(object_id="fixture_mods_geo", title="Geo dataset", places=list(places))


def test_mods_single_gnd_place_becomes_location_with_uri() -> None:
    record = _record_with_places(ModsPlace(label="Nordsee", uri="http://d-nb.info/gnd/4042579-4"))

    arc = ModsMapper(PlaceholderConfig()).map_record(record, MappingContext(harvest_source_id="fixture_mods_geo"))

    assert _location_term(arc) == ("Nordsee", "http://d-nb.info/gnd/4042579-4")


def test_mods_single_place_without_uri_becomes_label_only_location() -> None:
    record = _record_with_places(ModsPlace(label="Karlsruhe, Germany"))

    arc = ModsMapper(PlaceholderConfig()).map_record(record, MappingContext(harvest_source_id="fixture_mods_geo"))

    name, accession = _location_term(arc)
    assert name == "Karlsruhe, Germany"
    assert not accession


def test_mods_several_places_are_joined_deduplicated_without_uri() -> None:
    record = _record_with_places(
        ModsPlace(label="Deutschland", uri="http://d-nb.info/gnd/4011882-4"),
        ModsPlace(label="Braunschweig", uri="http://d-nb.info/gnd/4008016-3"),
        ModsPlace(label="Deutschland", uri="http://d-nb.info/gnd/4011882-4"),
    )

    arc = ModsMapper(PlaceholderConfig()).map_record(record, MappingContext(harvest_source_id="fixture_mods_geo"))

    name, accession = _location_term(arc)
    assert name == "Deutschland, Braunschweig"
    assert not accession


def test_mods_without_places_has_no_spatial_sampling_table() -> None:
    record = ModsRecord(object_id="fixture_mods_geo", title="No places", keywords=["barley"])

    arc = ModsMapper(PlaceholderConfig()).map_record(record, MappingContext(harvest_source_id="fixture_mods_geo"))

    assert [t.Name for study in arc.Studies for t in study.Tables] == []
    assert "Spatial Sampling" not in str(arc.ToROCrateJsonString())


def test_mods_gnd_place_keeps_its_uri_in_the_ro_crate_export() -> None:
    """Arctrl drops a term accession on export unless the term has a source, so GND URIs get ``GND``."""
    record = _record_with_places(ModsPlace(label="Nordsee", uri="http://d-nb.info/gnd/4042579-4"))

    arc = ModsMapper(PlaceholderConfig()).map_record(record, MappingContext(harvest_source_id="fixture_mods_geo"))

    graph = json.loads(str(arc.ToROCrateJsonString()))["@graph"]
    locations = [node for node in graph if node.get("name") == "Location"]
    assert len(locations) == 1
    assert locations[0]["value"] == "Nordsee"
    assert locations[0]["valueReference"] == "http://d-nb.info/gnd/4042579-4"


def _spatial_sampling_terms(arc: ARC) -> dict[str, str]:
    """Map each ``Spatial Sampling`` parameter header to the name of its single term cell."""
    tables = [t for study in arc.Studies for t in study.Tables if t.Name == "Spatial Sampling"]
    assert len(tables) == 1
    table = tables[0]
    return {str(table.GetColumn(i).header): table.GetColumn(i).cells[0].AsTerm.Name for i in range(table.ColumnCount)}


def test_mods_single_coordinates_value_becomes_verbatim_coordinates_parameter() -> None:
    record = ModsRecord(
        object_id="fixture_mods_geo",
        title="Coordinates dataset",
        coordinates=["10.6445614102995 54.29067207419652"],
    )

    arc = ModsMapper(PlaceholderConfig()).map_record(record, MappingContext(harvest_source_id="fixture_mods_geo"))

    assert _spatial_sampling_terms(arc)["Parameter [Coordinates]"] == "10.6445614102995 54.29067207419652"


def test_mods_coordinates_without_places_have_no_location_column() -> None:
    record = ModsRecord(
        object_id="fixture_mods_geo",
        title="Coordinates only",
        coordinates=["10.6445614102995 54.29067207419652"],
    )

    arc = ModsMapper(PlaceholderConfig()).map_record(record, MappingContext(harvest_source_id="fixture_mods_geo"))

    assert list(_spatial_sampling_terms(arc)) == ["Parameter [Coordinates]"]


def test_mods_place_and_coordinates_share_one_spatial_sampling_table() -> None:
    record = ModsRecord(
        object_id="fixture_mods_geo",
        title="Place and coordinates",
        places=[ModsPlace(label="Nordsee", uri="http://d-nb.info/gnd/4042579-4")],
        coordinates=["10.6445614102995 54.29067207419652"],
    )

    arc = ModsMapper(PlaceholderConfig()).map_record(record, MappingContext(harvest_source_id="fixture_mods_geo"))

    assert _spatial_sampling_terms(arc) == {
        "Parameter [Location]": "Nordsee",
        "Parameter [Coordinates]": "10.6445614102995 54.29067207419652",
    }


def test_mods_several_coordinates_are_deduplicated_and_joined_in_order() -> None:
    record = ModsRecord(
        object_id="fixture_mods_geo",
        title="Several coordinates",
        coordinates=[
            "10.6445614102995 54.29067207419652",
            "9.9 52.1",
            "10.6445614102995 54.29067207419652",
        ],
    )

    arc = ModsMapper(PlaceholderConfig()).map_record(record, MappingContext(harvest_source_id="fixture_mods_geo"))

    assert _spatial_sampling_terms(arc)["Parameter [Coordinates]"] == "10.6445614102995 54.29067207419652; 9.9 52.1"


def test_mods_places_without_coordinates_have_no_coordinates_column() -> None:
    record = _record_with_places(ModsPlace(label="Nordsee", uri="http://d-nb.info/gnd/4042579-4"))

    arc = ModsMapper(PlaceholderConfig()).map_record(record, MappingContext(harvest_source_id="fixture_mods_geo"))

    assert list(_spatial_sampling_terms(arc)) == ["Parameter [Location]"]
    assert "Coordinates" not in str(arc.ToROCrateJsonString())
