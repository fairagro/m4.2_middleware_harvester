# Spec Delta

## ADDED Requirements

### Requirement: Cartographic coordinates MUST become a Spatial Sampling Coordinates parameter

`mods_general` SHALL map the record's cartographic coordinates to a `Coordinates` parameter of the study table
`Spatial Sampling`, following the Regal target (`docs/mappers/regal.md`, Spatial coverage). The term MUST be the source
text verbatim, without reordering axes; several values MUST be joined by "; " in MODS order with exact duplicates
removed. `Location` and `Coordinates` MUST share one `Spatial Sampling` table, which MUST exist when either is present
and MUST NOT have an input or output (#353). A record without coordinates MUST NOT get a `Coordinates` column. Field
rules are in `docs/mappers/mods.md`.

#### Scenario: One coordinates value

- **WHEN** a record has the coordinates "10.6445614102995 54.29067207419652"
- **THEN** the `Spatial Sampling` table MUST have a `Coordinates` term "10.6445614102995 54.29067207419652"

#### Scenario: Coordinates and a place

- **WHEN** a record has the place "Nordsee" and the coordinates "7.5 54.2"
- **THEN** the ARC MUST have one `Spatial Sampling` table with both `Location` "Nordsee" and `Coordinates` "7.5 54.2"

#### Scenario: Coordinates without a place

- **WHEN** a record has coordinates and no geographic subjects
- **THEN** the ARC MUST have a `Spatial Sampling` table with only the `Coordinates` parameter

#### Scenario: Several values with a duplicate

- **WHEN** a record has the coordinates "7.5 54.2", "8.1 53.9", "7.5 54.2"
- **THEN** the `Coordinates` term MUST be "7.5 54.2; 8.1 53.9"

#### Scenario: No coordinates

- **WHEN** a record has no coordinates
- **THEN** the ARC MUST NOT have a `Coordinates` column, and its `Spatial Sampling` table (if any) MUST be as without
  this requirement

#### Scenario: OpenAgrar fixture

- **WHEN** the fixture `openagrar_mods_00091410` is harvested and exported
- **THEN** its ARC MUST carry `Coordinates` = "10.6445614102995 54.29067207419652" and no `Location`
