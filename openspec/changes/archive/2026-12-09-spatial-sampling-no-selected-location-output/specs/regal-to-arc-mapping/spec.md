# Spec Delta

## MODIFIED Requirements

### Requirement: Spatial Sampling table MUST NOT invent a source

The Regal Study `Spatial Sampling` table MUST NOT contain an `Input [Source Name]` or an `Output [Sample Name]` column,
because no source field names a source material or a sample. Its parameter columns (`Location`, `Coordinates`) MUST be
unchanged, and the table MUST still be omitted when the record has no spatial information.

#### Scenario: Record with spatial information mapped without an invented source

- **GIVEN** a Regal record with `recordingLocation` and/or `recordingCoordinates` (Publisso)
- **WHEN** it is mapped
- **THEN** the `Spatial Sampling` table has no `Input [Source Name]` and no `Output [Sample Name]` column, the RO-Crate
  `@graph` has no `#Source_Geographic_Region` and no `#Sample_Selected_Location(s)` entity, and its parameter columns
  (`Location`, `Coordinates`) keep their values

#### Scenario: Record without spatial information has no Spatial Sampling table

- **GIVEN** a Regal record without spatial information
- **WHEN** it is mapped
- **THEN** the Study has no `Spatial Sampling` table
