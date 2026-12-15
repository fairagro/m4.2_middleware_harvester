# Spec Delta

## ADDED Requirements

### Requirement: IsoParser MUST parse ISO records without a geographic extent

When an ISO 19139 record's identification has no `gmd:extent` (OWSLib then never sets `MD_DataIdentification.bbox`),
`IsoParser` MUST produce an `InspireRecord` with no `spatial_extent` instead of failing the record. A record with a
bounding box MUST keep its four-value `spatial_extent` unchanged.

#### Scenario: Record without gmd:extent parses with no spatial extent

- **WHEN** an ISO 19139 record whose identification has no `gmd:extent` is parsed through OWSLib `MD_Metadata`
- **THEN** `IsoParser` MUST return an `InspireRecord` whose `spatial_extent` is absent
- **AND** no `RecordProcessingError` MUST be raised for the missing extent

#### Scenario: Record with a bounding box keeps its extent

- **WHEN** an ISO 19139 record has a `gmd:EX_GeographicBoundingBox` with west 10.0, east 11.0, south 48.0, north 49.0
- **THEN** `spatial_extent` MUST be `[10.0, 48.0, 11.0, 49.0]`
