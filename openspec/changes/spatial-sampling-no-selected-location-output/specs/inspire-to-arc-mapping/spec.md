# Spec Delta

## REMOVED Requirements

### Requirement: Study protocols MUST NOT invent Data entities

**Reason**: replaced by "Study protocols MUST NOT invent Data entities or samples", which drops the conditional
`Selected Location` input together with the Spatial Sampling output.

**Migration**: none; the requirement's other rules carry over unchanged.

## ADDED Requirements

### Requirement: Study protocols MUST NOT invent Data entities or samples

The INSPIRE Study protocol tables (Data Acquisition, Data Processing) MUST NOT contain `Input [Data]` or `Output [Data]`
columns whose values are not present in the `InspireRecord`. The Data Acquisition table MUST NOT have an
`Input [Sample Name]` column, because no protocol produces a sample from the record. Their parameter columns MUST still
be emitted. A Data Processing table MUST NOT be emitted when it would carry no value from the record. The Assay
annotation table's `Output [URI]` column is governed by the requirement "Assay output URI MUST NOT be invented".

#### Scenario: No fabricated File entities

- **WHEN** a BonaRes-style record with temporal extent, creation dates and lineage is mapped to an ARC
- **THEN** the RO-Crate `@graph` contains no `studies/*/resources/Raw Data` or `studies/*/resources/Processed Data` File
  entities

#### Scenario: Protocol parameters are kept

- **WHEN** the same record is mapped
- **THEN** the Data Acquisition and Data Processing protocols still carry Temporal Extent, Acquisition Date, Processing
  Description, Conformance, Output Format and Processing Date parameters where the record has them

#### Scenario: No Selected Location input for non-geographic records

- **WHEN** a `nonGeographicDataset` record with a temporal extent is mapped
- **THEN** the Data Acquisition table has no Input column and the RO-Crate `@graph` has no "Selected Location" Sample

#### Scenario: No Selected Location input without spatial info

- **WHEN** a geographic record without bounding box, CRS or resolution is mapped
- **THEN** no Spatial Sampling protocol is emitted and the Data Acquisition table has no Input column

#### Scenario: No Selected Location input when Spatial Sampling exists

- **WHEN** a geographic record with a bounding box and a temporal extent is mapped
- **THEN** Spatial Sampling is emitted with no Output column, the Data Acquisition table has no Input column, and the
  RO-Crate `@graph` has no "Selected Location" Sample

#### Scenario: No processing protocol without processing metadata

- **WHEN** a record's only processing-related value is a creation date
- **THEN** no Data Processing protocol is emitted

#### Scenario: Assay output unchanged

- **WHEN** a record with a `dataSetURI` or online resources is mapped
- **THEN** the Assay annotation table's `Output [URI]` column has the same value as before this change

## MODIFIED Requirements

### Requirement: Spatial Sampling table MUST NOT invent a source

The INSPIRE Study `Spatial Sampling` table MUST NOT contain an `Input [Source Name]` or an `Output [Sample Name]`
column, because no source field names a source material or a sample. Its parameter columns (`Bounding Box`,
`Coordinate Reference System`, spatial resolution) MUST be unchanged, and the table MUST still be omitted when the record
has no spatial information.

#### Scenario: Record with spatial information mapped without an invented source

- **GIVEN** a geographic INSPIRE record with a bounding box (BonaRes)
- **WHEN** it is mapped
- **THEN** the `Spatial Sampling` table has no `Input [Source Name]` and no `Output [Sample Name]` column, the RO-Crate
  `@graph` has no `#Source_Geographic_Region` and no `#Sample_Selected_Location` entity, and its parameter columns
  (`Bounding Box`, `Coordinate Reference System`, spatial resolution) keep their values
- **AND** the `Data Acquisition` table has no Input column and keeps its parameters

#### Scenario: Record without spatial information has no Spatial Sampling table

- **GIVEN** an INSPIRE record without spatial information
- **WHEN** it is mapped
- **THEN** the Study has no `Spatial Sampling` table
