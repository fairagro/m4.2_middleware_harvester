"""Unit tests for PhenoroamMapper."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from mapper_test_helpers import assay_output_uri, comment_text, processing_parameters, root_dates

import middleware.parsing.register_builtin_parsers as _register_parsers
import middleware.payload.register_builtin_mappers as _register_mappers
from middleware.parsing.discovery import XmlDiscoveryResult
from middleware.parsing.parser.phenoroam_xml import PhenoroamXmlParser
from middleware.payload.data_mapper import DataMapper
from middleware.payload.kinds import PayloadKind
from middleware.payload.mapper_config import MapperConfig, MapperType, PhenoroamGeneralMapperConfig
from middleware.payload.mapping_context import MappingContext
from middleware.payload.parsed_payload import ParsedPayload
from middleware.payload.phenoroam.mapper import PhenoroamMapper
from middleware.payload.phenoroam.models import PhenoroamBBox, PhenoroamPerson, PhenoroamRecord, PhenoroamStudyBlock
from middleware.payload.placeholders import PlaceholderConfig

_ = (_register_parsers, _register_mappers)

_FIXTURE = Path(__file__).parent / "fixtures" / "phenoroam_metadata_sample.xml"
_BBOX_FIXTURE = Path(__file__).parent / "fixtures" / "phenoroam_metadata_bbox.xml"


def test_phenoroam_mapper_registered() -> None:
    assert DataMapper.registry[MapperType.phenoroam_general] is PhenoroamMapper
    assert PhenoroamMapper.accepts == PayloadKind.phenoroam_record


def test_uuid_becomes_investigation_identifier() -> None:
    record = PhenoroamRecord(
        item_uuid="5bc8b6f0-b74b-4100-8211-a564c8f3d7c2",
        title="Dataset title",
        description="Desc",
        responsible_contacts=[
            PhenoroamPerson(name="Marion Deichmann", affiliation="INRES, University of Bonn"),
        ],
    )
    arc = PhenoroamMapper().map_record(record)
    assert arc.Identifier == "5bc8b6f0-b74b-4100-8211-a564c8f3d7c2"


def test_missing_uuid_falls_back_to_landing_url() -> None:
    record = PhenoroamRecord(title="Dataset title", description="Desc")
    ctx = MappingContext(harvest_source_id="catalog-id-123")
    arc = PhenoroamMapper().map_record(record, ctx)
    assert "phenoroam_phenorob_de" in arc.Identifier
    assert "catalog-id-123" in arc.Identifier


def test_map_sets_landing_page_as_harvested_source_url() -> None:
    record = PhenoroamRecord(item_uuid="abc-uuid", title="Dataset")
    harvested = next(
        iter(
            PhenoroamMapper().map(
                ParsedPayload(kind=PayloadKind.phenoroam_record, value=record, identifier="abc-uuid"),
                MappingContext(harvest_source_id="abc-uuid"),
            )
        )
    )
    assert harvested.source_url == (
        "https://phenoroam.phenorob.de/geonetwork/srv/eng/catalog.search#/metadata/abc-uuid"
    )


def test_contacts_split_and_affiliation() -> None:
    record = PhenoroamRecord(
        item_uuid="abc",
        title="T",
        responsible_contacts=[
            PhenoroamPerson(
                name="Marion Deichmann",
                email="m.deichmann@uni-bonn.de",
                affiliation="INRES, University of Bonn",
            ),
        ],
    )
    arc = PhenoroamMapper().map_record(record)
    contacts = list(arc.Contacts)
    assert len(contacts) == 1
    assert contacts[0].FirstName == "Marion"
    assert contacts[0].LastName == "Deichmann"
    assert contacts[0].Affiliation == "INRES, University of Bonn"


def test_empty_given_name_fails_closed() -> None:
    record = PhenoroamRecord(
        item_uuid="abc",
        title="T",
        responsible_contacts=[PhenoroamPerson(name="AcmeCorp")],
    )
    with pytest.raises(ValueError, match="non-empty given name"):
        PhenoroamMapper().map_record(record)


def test_study_investigation_nesting() -> None:
    record = PhenoroamRecord(
        item_uuid="abc",
        title="Dataset title",
        description="Dataset desc",
        study=PhenoroamStudyBlock(
            study_title="Study title",
            study_description="Study desc",
            investigation_title="Investigation title",
            investigation_description="Investigation desc",
        ),
    )
    arc = PhenoroamMapper().map_record(record)
    assert arc.Title == "Investigation title"
    assert arc.Description == "Investigation desc"
    study = next(iter(arc.Studies))
    assert study.Title == "Study title"
    assert study.Description == "Study desc"


def test_study_title_falls_back_to_investigation_title() -> None:
    record = PhenoroamRecord(
        item_uuid="abc",
        study=PhenoroamStudyBlock(investigation_title="Investigation title"),
    )
    arc = PhenoroamMapper().map_record(record)
    study = next(iter(arc.Studies))
    assert study.Title == "Investigation title"


def test_whitespace_study_title_counts_as_missing() -> None:
    record = PhenoroamRecord(
        item_uuid="abc",
        study=PhenoroamStudyBlock(study_title="   ", investigation_title="Investigation title"),
    )
    arc = PhenoroamMapper().map_record(record)
    study = next(iter(arc.Studies))
    assert study.Title == "Investigation title"


def test_study_title_prefers_dataset_title_over_investigation_title() -> None:
    record = PhenoroamRecord(
        item_uuid="abc",
        title="Dataset title",
        study=PhenoroamStudyBlock(investigation_title="Investigation title"),
    )
    arc = PhenoroamMapper().map_record(record)
    study = next(iter(arc.Studies))
    assert study.Title == "Dataset title"


def test_datafile_links_are_comments_not_file_outputs() -> None:
    record = PhenoroamRecord(
        item_uuid="abc-uuid",
        title="Dataset",
        datafile_links=[
            "https://phenoroam.phenorob.de/file-uploader/download/public/1.zip",
            "https://phenoroam.phenorob.de/file-uploader/download/public/2.zip",
        ],
    )
    harvested = next(
        iter(
            PhenoroamMapper().map(
                ParsedPayload(kind=PayloadKind.phenoroam_record, value=record, identifier="abc-uuid"),
                MappingContext(harvest_source_id="abc-uuid"),
            )
        )
    )
    crate = json.loads(harvested.arc_json)
    graph = crate["@graph"] if isinstance(crate, dict) and "@graph" in crate else crate
    file_nodes = [
        node
        for node in graph
        if isinstance(node, dict)
        and (
            node.get("@type") == "File"
            or (isinstance(node.get("@type"), list) and "File" in node["@type"])
            or (isinstance(node.get("@id"), str) and "/resources/" in node["@id"])
        )
    ]
    assert file_nodes == []
    # Comment column value must still mention the remote links in serialized JSON.
    blob = harvested.arc_json
    assert "file-uploader/download/public/1.zip" in blob
    assert "Raw Data" not in blob
    assert "Processed Data" not in blob


def test_keywords_map_to_study_annotation_table() -> None:
    record = PhenoroamRecord(
        item_uuid="abc-uuid",
        title="Dataset",
        keywords=["nutrient deficiency", "RGB image", "soil mini plots"],
    )
    harvested = next(
        iter(
            PhenoroamMapper().map(
                ParsedPayload(kind=PayloadKind.phenoroam_record, value=record, identifier="abc-uuid"),
                MappingContext(harvest_source_id="abc-uuid"),
            )
        )
    )
    assert "Keywords" in harvested.arc_json
    for term in ("nutrient deficiency", "RGB image", "soil mini plots"):
        assert term in harvested.arc_json
        assert f"keyword [{term}]" in harvested.arc_json


def test_bbox_maps_to_study_bounding_box() -> None:
    record = PhenoroamRecord(
        item_uuid="abc-uuid",
        title="Dataset",
        bbox=PhenoroamBBox(west="6.9895", east="6.9922", south="50.6152", north="50.6165"),
    )
    harvested = next(
        iter(
            PhenoroamMapper().map(
                ParsedPayload(kind=PayloadKind.phenoroam_record, value=record, identifier="abc-uuid"),
                MappingContext(harvest_source_id="abc-uuid"),
            )
        )
    )
    assert "Bounding Box" in harvested.arc_json
    assert "50.6152 6.9895 50.6165 6.9922" in harvested.arc_json
    assert "Geographic Bounding Box" not in harvested.arc_json
    assert "W:6.9895" not in harvested.arc_json


def test_incomplete_bbox_omits_bounding_box() -> None:
    record = PhenoroamRecord(
        item_uuid="abc-uuid",
        title="Dataset",
        bbox=PhenoroamBBox(west="6.9895", east="6.9922"),
    )
    harvested = next(
        iter(
            PhenoroamMapper().map(
                ParsedPayload(kind=PayloadKind.phenoroam_record, value=record, identifier="abc-uuid"),
                MappingContext(harvest_source_id="abc-uuid"),
            )
        )
    )
    assert "Bounding Box" not in harvested.arc_json
    assert "Geographic Bounding Box" not in harvested.arc_json


@pytest.mark.asyncio
async def test_fixture_round_trip_parse_and_map() -> None:
    xml = _FIXTURE.read_text(encoding="utf-8")
    payload = await PhenoroamXmlParser().parse(
        XmlDiscoveryResult(identifier="5bc8b6f0-b74b-4100-8211-a564c8f3d7c2", xml=xml),
        client=None,
        config=object(),
    )
    harvested = list(
        PhenoroamMapper().map(
            payload,
            MappingContext(harvest_source_id="5bc8b6f0-b74b-4100-8211-a564c8f3d7c2"),
        )
    )
    assert len(harvested) == 1
    assert harvested[0].identifier == "5bc8b6f0-b74b-4100-8211-a564c8f3d7c2"
    assert harvested[0].source_url == (
        "https://phenoroam.phenorob.de/geonetwork/srv/eng/catalog.search#/metadata/5bc8b6f0-b74b-4100-8211-a564c8f3d7c2"
    )
    assert harvested[0].studies == 1
    assert harvested[0].assays == 1
    assert "Marion" in harvested[0].arc_json
    assert "nutrient deficiency, RGB image, soil mini plots" in harvested[0].arc_json


@pytest.mark.asyncio
async def test_bbox_fixture_round_trip_parse_and_map() -> None:
    xml = _BBOX_FIXTURE.read_text(encoding="utf-8")
    payload = await PhenoroamXmlParser().parse(
        XmlDiscoveryResult(identifier="bbox-record", xml=xml),
        client=None,
        config=object(),
    )
    assert isinstance(payload.value, PhenoroamRecord)
    assert payload.value.bbox is not None
    assert payload.value.keywords
    harvested = list(
        PhenoroamMapper().map(
            payload,
            MappingContext(harvest_source_id=payload.identifier),
        )
    )
    assert len(harvested) == 1
    blob = harvested[0].arc_json
    # Aggregate Keywords Comment (sorted); Study Data Collection Keywords parameter removed (#603).
    assert "Keywords" in blob
    for term in ("multi-temporal", "orthomosaic", "mixed cropping", "rgb imagery"):
        assert term in blob
        assert f"keyword [{term}]" in blob
    assert "Bounding Box" in blob
    assert "50.6152 6.9895 50.6165 6.9922" in blob
    assert "Geographic Bounding Box" not in blob
    # Live PhenoRoam attachments use empty-port hosts (``phenoroam.phenorob.de:``); keep them.
    assert "Datafile Link" in blob
    assert "cka_04_02_RGB_A.zip" in blob


def test_empty_port_datafile_links_are_kept() -> None:
    """Empty port after host is a known PhenoRoam typo — do not drop datafile comments."""
    link = "https://phenoroam.phenorob.de:/geonetwork/srv/api/records/abc/attachments/file.zip"
    record = PhenoroamRecord(
        item_uuid="abc-uuid",
        title="Dataset",
        datafile_links=[link],
        thumbnail_url=link.replace("file.zip", "thumb.png"),
    )
    harvested = next(
        iter(
            PhenoroamMapper().map(
                ParsedPayload(kind=PayloadKind.phenoroam_record, value=record, identifier="abc-uuid"),
                MappingContext(harvest_source_id="abc-uuid"),
            )
        )
    )
    assert link in harvested.arc_json
    assert "Datafile Link" in harvested.arc_json
    assert "Thumbnail" in harvested.arc_json


def test_map_rejects_wrong_kind_eagerly() -> None:
    with pytest.raises(ValueError, match="phenoroam_record"):
        PhenoroamMapper().map(
            ParsedPayload(kind=PayloadKind.rdf_graph, value=object(), identifier="x"),
            MappingContext(),
        )


def test_phenoroam_assay_does_not_invent_dataset_source_input() -> None:
    record = PhenoroamRecord(item_uuid="5bc8b6f0-b74b-4100-8211-a564c8f3d7c2", title="No source dataset")

    arc = PhenoroamMapper().map_record(record)

    assert "Source_Dataset_Source" not in str(arc.ToROCrateJsonString())


def _rocrate_license_text(arc_json: str) -> str | None:
    graph = json.loads(arc_json)["@graph"]
    root = next(node for node in graph if node.get("@id") == "./")
    license_id = root["license"]["@id"]
    node = next(node for node in graph if node.get("@id") == license_id)
    text = node.get("text")
    return str(text) if text is not None else None


def test_phenoroam_license_sets_arc_license_without_comment_dual_write() -> None:
    """#559 / #672: pr:itemLicense → ARC.License only; no Comment dual-write."""
    licence = "Creative Commons Attribution-ShareAlike 4.0 International"
    record = PhenoroamRecord(
        item_uuid="fbaac894-ce3f-4baf-89a6-c1caf9b3017c",
        title="Licensed dataset",
        license_text=licence,
    )

    arc_json = str(PhenoroamMapper().map_record(record).ToROCrateJsonString())

    assert _rocrate_license_text(arc_json) == licence
    assert comment_text(arc_json, "License") is None
    assert 'Comment {Name = "License"' not in arc_json


def test_phenoroam_missing_license_keeps_arctrl_default() -> None:
    record = PhenoroamRecord(item_uuid="abc-uuid", title="No licence")

    arc_json = str(PhenoroamMapper().map_record(record).ToROCrateJsonString())

    assert _rocrate_license_text(arc_json) == "ALL RIGHTS RESERVED BY THE AUTHORS"
    assert comment_text(arc_json, "License") is None


def test_phenoroam_placeholder_license_falls_back_to_arctrl_default() -> None:
    """#749: ``mapper.placeholders`` applies to the licence (parity with MODS)."""
    config = MapperConfig(
        phenoroam_general=PhenoroamGeneralMapperConfig(),
        placeholders=PlaceholderConfig(values=frozenset({"No information provided"})),
    )
    record = PhenoroamRecord(
        item_uuid="abc-uuid",
        title="Placeholder licence",
        license_text="No information provided",
    )

    arc_json = str(PhenoroamMapper.from_config(config).map_record(record).ToROCrateJsonString())

    assert _rocrate_license_text(arc_json) == "ALL RIGHTS RESERVED BY THE AUTHORS"


def test_phenoroam_real_license_kept_when_placeholders_configured() -> None:
    licence = "Creative Commons Attribution-ShareAlike 4.0 International"
    config = MapperConfig(
        phenoroam_general=PhenoroamGeneralMapperConfig(),
        placeholders=PlaceholderConfig(values=frozenset({"No information provided"})),
    )
    record = PhenoroamRecord(item_uuid="abc-uuid", title="Real licence", license_text=licence)

    arc_json = str(PhenoroamMapper.from_config(config).map_record(record).ToROCrateJsonString())

    assert _rocrate_license_text(arc_json) == licence


def test_phenoroam_license_none_kept_without_placeholders_config() -> None:
    """No ``mapper.placeholders`` configured: no hidden default, ``None`` stays the licence."""
    config = MapperConfig(phenoroam_general=PhenoroamGeneralMapperConfig())
    record = PhenoroamRecord(item_uuid="abc-uuid", title="None licence", license_text="None")

    arc_json = str(PhenoroamMapper.from_config(config).map_record(record).ToROCrateJsonString())

    assert _rocrate_license_text(arc_json) == "None"


def test_phenoroam_unrendered_template_license_falls_back_to_arctrl_default() -> None:
    config = MapperConfig(
        phenoroam_general=PhenoroamGeneralMapperConfig(),
        placeholders=PlaceholderConfig(unrendered_templates=True),
    )
    record = PhenoroamRecord(item_uuid="abc-uuid", title="Template licence", license_text="$licenseURL")

    arc_json = str(PhenoroamMapper.from_config(config).map_record(record).ToROCrateJsonString())

    assert _rocrate_license_text(arc_json) == "ALL RIGHTS RESERVED BY THE AUTHORS"


def test_phenoroam_assay_output_uri_is_unchanged() -> None:
    record = PhenoroamRecord(item_uuid="abc-uuid", title="With catalog id")

    arc = PhenoroamMapper().map_record(record)

    assert assay_output_uri(arc.ToROCrateJsonString()) == (
        "https://phenoroam.phenorob.de/geonetwork/srv/eng/catalog.search#/metadata/abc-uuid"
    )


def test_phenoroam_keywords_data_collection_invents_no_source_or_sample() -> None:
    record = PhenoroamRecord(
        item_uuid="5bc8b6f0-b74b-4100-8211-a564c8f3d7c2",
        title="Keyworded dataset",
        keywords=["nutrient deficiency", "RGB image"],
    )

    arc_json = str(PhenoroamMapper().map_record(record).ToROCrateJsonString())

    assert "Source_Research_Subject" not in arc_json
    assert "#Sample_" not in arc_json
    assert '"keyword [nutrient deficiency]"' in arc_json
    assert '"keyword [RGB image]"' in arc_json


def test_phenoroam_spatial_sampling_invents_no_geographic_region_source() -> None:
    record = PhenoroamRecord(
        item_uuid="abc-uuid",
        title="Dataset",
        bbox=PhenoroamBBox(west="6.9895", east="6.9922", south="50.6152", north="50.6165"),
    )

    arc_json = str(PhenoroamMapper().map_record(record).ToROCrateJsonString())

    assert "Source_Geographic_Region" not in arc_json
    assert processing_parameters(arc_json, "Spatial Sampling") == {"Bounding Box": "50.6152 6.9895 50.6165 6.9922"}


def test_phenoroam_spatial_sampling_invents_no_selected_location_sample() -> None:
    """Spatial Sampling keeps ``Bounding Box`` but no hardcoded ``Selected Location`` sample (#353)."""
    record = PhenoroamRecord(
        item_uuid="abc-uuid",
        title="Dataset",
        bbox=PhenoroamBBox(west="6.9895", east="6.9922", south="50.6152", north="50.6165"),
    )

    arc_json = str(PhenoroamMapper().map_record(record).ToROCrateJsonString())

    assert "Selected_Location" not in arc_json
    assert "Selected Location" not in arc_json
    table = PhenoroamMapper._create_spatial_sampling_table(record)  # pylint: disable=protected-access
    assert table is not None
    headers = [str(header) for header in table.Headers]
    assert not any(header.startswith(("Input", "Output")) for header in headers)
    assert "Parameter [Bounding Box]" in headers


def test_md_change_date_is_not_mapped_to_submission_date() -> None:
    """#749: pr:itemMDChangeDate is a metadata timestamp, never the dataset creation date."""
    record = PhenoroamRecord(item_uuid="abc-uuid", title="Dataset", md_change_date="2024-08-13")

    arc = PhenoroamMapper().map_record(record)

    assert not arc.SubmissionDate
    assert "dateCreated" not in root_dates(arc.ToROCrateJsonString())


def test_md_change_date_becomes_metadata_date_comment() -> None:
    """#749: the metadata change date is kept as Comment("Metadata Date"), like INSPIRE dateStamp."""
    record = PhenoroamRecord(item_uuid="abc-uuid", title="Dataset", md_change_date="2024-08-13")

    arc = PhenoroamMapper().map_record(record)

    assert [(c.Name, c.Value) for c in arc.Comments if c.Name == "Metadata Date"] == [("Metadata Date", "2024-08-13")]


def test_missing_md_change_date_leaves_no_metadata_date_or_submission_date() -> None:
    """#749: no itemMDChangeDate → no Metadata Date comment and no invented date."""
    record = PhenoroamRecord(item_uuid="abc-uuid", title="Dataset")

    arc = PhenoroamMapper().map_record(record)

    assert not arc.SubmissionDate
    assert not [c for c in arc.Comments if c.Name == "Metadata Date"]
