"""Regression tests for ISO 19139 records with and without a geographic extent.

These guard the ``csw-harvesting`` requirement "Records without a geographic extent are harvested".
They parse hand-written XML through the real OWSLib ``MD_Metadata`` (a mock identification would
hide the missing ``bbox`` attribute OWSLib leaves out when ``gmd:extent`` is absent).
"""

from lxml import etree  # type: ignore[import-untyped]
from owslib.iso import MD_Metadata  # type: ignore[import-untyped]

from middleware.inspire.config import IsoParserConfig
from middleware.inspire.iso_parser import IsoParser
from middleware.payload.inspire.models import InspireRecord
from middleware.payload.inspire.value_bounds import ValueBounds
from middleware.payload.placeholders import PlaceholderConfig

_EXTENT = """
      <gmd:extent>
        <gmd:EX_Extent>
          <gmd:geographicElement>
            <gmd:EX_GeographicBoundingBox>
              <gmd:westBoundLongitude><gco:Decimal>10.5</gco:Decimal></gmd:westBoundLongitude>
              <gmd:eastBoundLongitude><gco:Decimal>12.5</gco:Decimal></gmd:eastBoundLongitude>
              <gmd:southBoundLatitude><gco:Decimal>50.5</gco:Decimal></gmd:southBoundLatitude>
              <gmd:northBoundLatitude><gco:Decimal>52.5</gco:Decimal></gmd:northBoundLatitude>
            </gmd:EX_GeographicBoundingBox>
          </gmd:geographicElement>
        </gmd:EX_Extent>
      </gmd:extent>"""

_ISO_TEMPLATE = """<gmd:MD_Metadata xmlns:gmd="http://www.isotc211.org/2005/gmd"
    xmlns:gco="http://www.isotc211.org/2005/gco">
  <gmd:fileIdentifier><gco:CharacterString>uuid-no-extent</gco:CharacterString></gmd:fileIdentifier>
  <gmd:dateStamp><gco:Date>2026-01-01</gco:Date></gmd:dateStamp>
  <gmd:identificationInfo>
    <gmd:MD_DataIdentification>
      <gmd:citation>
        <gmd:CI_Citation>
          <gmd:title><gco:CharacterString>A dataset</gco:CharacterString></gmd:title>
        </gmd:CI_Citation>
      </gmd:citation>
      <gmd:abstract><gco:CharacterString>An abstract</gco:CharacterString></gmd:abstract>{extent}
    </gmd:MD_DataIdentification>
  </gmd:identificationInfo>
</gmd:MD_Metadata>"""


def _parser() -> IsoParser:
    return IsoParser(IsoParserConfig(value_bounds=ValueBounds(), placeholders=PlaceholderConfig()))


def _parse(extent: str = "") -> InspireRecord:
    xml = etree.fromstring(_ISO_TEMPLATE.format(extent=extent).encode())  # noqa: S320
    return _parser().parse_record(MD_Metadata(xml), "uuid-no-extent")


def test_record_without_extent_has_no_spatial_extent() -> None:
    """A record without ``gmd:extent`` parses; OWSLib leaves ``bbox`` unset on the identification."""
    record = _parse()

    assert record.spatial_extent is None


def test_record_with_extent_keeps_bounding_box() -> None:
    """A record with a bounding box still yields west, south, east, north."""
    record = _parse(_EXTENT)

    assert record.spatial_extent == [10.5, 50.5, 12.5, 52.5]
