# Spec Delta

## ADDED Requirements

### Requirement: Geographic subjects MUST become a Spatial Sampling Location

`mods_general` SHALL map the record's geographic subjects to a study table `Spatial Sampling` with one `Location`
parameter cell, following the Regal target (`docs/mappers/regal.md`, Spatial coverage). With exactly one place the term
MUST be its label with its URI as term accession when the place has one. With several places the term MUST be the
labels, exact duplicates removed and in MODS order, joined by ", ", with no term accession. The table MUST NOT have an
input or output (#353). A record without geographic subjects MUST NOT get a `Spatial Sampling` table. Field rules are in
`docs/mappers/mods.md`.

#### Scenario: One GND place

- **WHEN** a record has the single place "Nordsee" with URI `http://d-nb.info/gnd/4042579-4`
- **THEN** the ARC MUST have a `Spatial Sampling` table whose `Location` term is "Nordsee" with accession
  `http://d-nb.info/gnd/4042579-4` and term source `GND`, and the exported RO-Crate MUST carry the URI as
  `valueReference` (arctrl drops an accession that has no term source)

#### Scenario: Place without URI

- **WHEN** a record has the single place "Karlsruhe, Germany" with no URI
- **THEN** the `Location` term MUST be "Karlsruhe, Germany" with no accession

#### Scenario: Several places with a duplicate

- **WHEN** a record has the places "Deutschland", "Braunschweig", "Deutschland"
- **THEN** the `Location` term MUST be "Deutschland, Braunschweig" with no accession

#### Scenario: No geographic subjects

- **WHEN** a record has no geographic subjects
- **THEN** the ARC MUST NOT have a `Spatial Sampling` table

#### Scenario: OpenAgrar fixture

- **WHEN** the fixture `openagrar_mods_00108436` is harvested and exported
- **THEN** its ARC MUST carry `Location` = "Deutschland" with accession `http://d-nb.info/gnd/4011882-4`
