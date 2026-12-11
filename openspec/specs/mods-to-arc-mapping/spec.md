# mods-to-arc-mapping Specification

## Purpose

Map intermediate `mods_record` payloads to ARC. Authoritative field tables live in `docs/mappers/mods.md`; this spec
defines the mapper contract and coverage bar for the OpenAgrar cutover.

## Requirements

### Requirement: Provide mods_general DataMapper

The system SHALL register mapper type `mods_general` as a `DataMapper` that accepts `PayloadKind.mods_record`, lives in
`middleware.payload`, and maps each record to ARC per `docs/mappers/mods.md`. The mapper MUST NOT perform MyCoRe
discovery or HTTP fetches.

#### Scenario: mods_general accepts mods_record

- **WHEN** mapper type `mods_general` is selected
- **THEN** the implementation accepts `PayloadKind.mods_record` and returns `HarvestedArc` value(s) for a mappable
  record

#### Scenario: Mapper does not call MyCoRe APIs

- **WHEN** `mods_general` runs
- **THEN** it operates only on an already-built `mods_record` payload

### Requirement: Cover OpenAgrar parity fields

For OpenAgrar-class MODS research-data records, `mods_general` SHALL map at least: title, abstract/description, creators
(with optional GND/ORCID identifiers and affiliation when present), DOI identifier, licence / use-and- reproduction URI,
and publication / issued date — sufficient to meet or exceed the ARC coverage previously obtained via
`schema_org_general` on OpenAgrar HTML JSON-LD for the same objects, plus DOI and licence when present in MODS.
`Investigation.Identifier` SHALL prefer the MyCoRe object id (`harvest_source_id` / record object id) over the DOI so
existing OpenAgrar ARCs are updated in place.

#### Scenario: DOI and licence surface when present in MODS

- **WHEN** MODS contains a DOI identifier and an accessCondition / licence URI
- **THEN** the harvested ARC includes corresponding publication DOI and licence information per `docs/mappers/mods.md`

#### Scenario: Object id wins over DOI for Investigation.Identifier

- **WHEN** both a MyCoRe object id and a DOI are available
- **THEN** `Investigation.Identifier` is derived from the object id (not the DOI)

### Requirement: The ARC licence MUST come from license_uri

`ModsMapper` MUST set `ARC.License` from `license_uri` via `middleware.payload.arc_license.license_from_value` (after
MyCoRe `mir_licenses#…` → Creative Commons deed URL resolution when known). Empty values and placeholders MUST leave
ARCtrl's default "ALL RIGHTS RESERVED BY THE AUTHORS". The mapper MUST NOT dual-write that licence as Investigation
`Comment("License")`, Assay `Comment [License]`, a Study/Assay Parameter `License`, or any other annotation-table
licence field (#674, parent #672).

#### Scenario: mir_licenses URI becomes ARC.License

- **WHEN** a record has `license_uri` `http://www.mycore.org/classifications/mir_licenses#cc_by_4.0`
- **THEN** the RO-Crate licence node text MUST be `https://creativecommons.org/licenses/by/4.0/`
- **AND** the ARC MUST NOT include Investigation `Comment("License")` or Assay `Comment [License]` for that value

#### Scenario: Missing license_uri keeps the ARCtrl default

- **WHEN** a record has no `license_uri`
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"

### Requirement: Authoritative mapping doc

The system SHALL publish `docs/mappers/mods.md` as the authoritative MODS→ARC field contract. Feature specs MUST link to
it and MUST NOT duplicate full field tables.

#### Scenario: Spec links to docs/mappers/mods.md

- **WHEN** this capability cites field placement rules
- **THEN** it references `docs/mappers/mods.md` rather than copying the full table

### Requirement: MODS mapper MUST follow keyword-comments contract

`ModsMapper` MUST emit Investigation keyword Comments for MODS topics/keywords according to `keyword-comments`. It MUST
NOT add a Study `Data Collection` Keywords parameter for those terms. `docs/mappers/mods.md` MUST match.

#### Scenario: MODS topics become Investigation Comments only

- **WHEN** a MODS record has topics `Soil` and `Water`
- **THEN** the Investigation MUST include keyword Comments per `keyword-comments`, and the Study MUST NOT have a Data
  Collection Keywords parameter

### Requirement: Creator ORCID identifiers MUST become Person.ORCID via orcid_id

When a MODS `name` carries a `nameIdentifier` of type ORCID (parsed onto the intermediate contact), `mods_general` MUST
set ARCtrl `Person.ORCID` to the bare iD returned by `middleware.payload.person_contacts.orcid_id` for that value (URL
or bare iD). Values that do not normalize MUST NOT be written to `Person.ORCID`. GND and other non-ORCID identifiers
MUST remain Person Comments per `docs/mappers/mods.md`. The mapping doc MUST state that ORCID goes to `Person.ORCID`,
not an `ORCID` Comment.

#### Scenario: ORCID URL normalizes to bare iD

- **WHEN** a MODS creator has `nameIdentifier` type `orcid` with value `https://orcid.org/0000-0002-1825-0097`
- **THEN** the contact's `Person.ORCID` MUST be `0000-0002-1825-0097`

#### Scenario: Non-ORCID nameIdentifier is not Person.ORCID

- **WHEN** a MODS creator has only a non-ORCID `nameIdentifier` (e.g. GND)
- **THEN** `Person.ORCID` MUST stay empty and the GND MUST remain a Person Comment when mapped

### Requirement: Assay table MUST NOT invent an input source

The MODS Assay `Measurement` table MUST NOT contain an `Input [Source Name]` column, because no source field names the
material the dataset was produced from. `Output [URI]` and the Assay comments are not affected.

#### Scenario: Record mapped without an invented input

- **GIVEN** a MODS record harvested from an http(s) source URL
- **WHEN** it is mapped
- **THEN** the Assay table has no `Input [Source Name]` column, the RO-Crate `@graph` has no `#Source_Dataset_Source`
  entity, and `Output [URI]` is that source URL

### Requirement: Data Collection table MUST NOT invent a source or sample

The MODS Study `Data Collection` table MUST NOT contain an `Input [Source Name]` or an `Output [Sample Name]` column,
because no source field names the material studied or the sample produced. The `Keywords` parameter MUST be unchanged,
and the table MUST still be omitted when the record has no value for any of them.

#### Scenario: Record with keywords mapped without invented samples

- **GIVEN** a MODS record with keywords
- **WHEN** it is mapped
- **THEN** the `Data Collection` table has no `Input [Source Name]` or `Output [Sample Name]` column, the RO-Crate
  `@graph` has no `#Source_Research_Subject` or `#Sample_` entity, and the `Keywords` parameter keeps its values

#### Scenario: Record without those fields has no Data Collection table

- **GIVEN** a MODS record with no keywords
- **WHEN** it is mapped
- **THEN** the Study has no `Data Collection` table

### Requirement: Assay Output URI MUST NOT be empty

The MODS Assay `Measurement` table MUST have an `Output [URI]` column only when a URL is known for the record, and MUST
NOT write an empty `Output [URI]` value. When the table would then have no columns, the Assay MUST NOT have an
annotation table.

#### Scenario: Record without a URL

- **GIVEN** a MODS record whose source URL is missing or not http(s)
- **WHEN** it is mapped
- **THEN** the Assay table has no `Output [URI]` column and the RO-Crate `@graph` has no `URI` entity with an empty
  value

#### Scenario: Record with a URL

- **GIVEN** a MODS record harvested from an http(s) source URL
- **WHEN** it is mapped
- **THEN** `Output [URI]` is that source URL, unchanged

#### Scenario: Record without a URL and without comments

- **GIVEN** a MODS record whose source URL is missing or not http(s), and no field that yields an Assay comment
- **WHEN** it is mapped
- **THEN** the Assay has no annotation table

#### Scenario: Record without a URL but with comments

- **GIVEN** a MODS record whose source URL is missing or not http(s), with a datafile name
- **WHEN** it is mapped
- **THEN** the Assay table has one row with only the comment columns

#### Scenario: Licence alone does not create an Assay comment table

- **GIVEN** a MODS record whose source URL is missing or not http(s), with a licence and no other Assay comment fields
- **WHEN** it is mapped
- **THEN** the Assay has no annotation table
- **AND** the RO-Crate licence node still carries the licence text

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
