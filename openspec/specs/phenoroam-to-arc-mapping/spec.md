# phenoroam-to-arc-mapping Specification

## Purpose

Map a typed PhenoRoam intermediate record (`PayloadKind.phenoroam_record`) to ARC Investigation / Study / Assay with
annotation tables, without inventing data-file Output entities from metadata-only harvests.

**Authoritative Mapping Source:** [docs/mappers/phenoroam.md](../../../docs/mappers/phenoroam.md) defines the conceptual
mapping rules. This spec captures the implementation contract.

## Requirements

### Requirement: Authoritative PhenoRoam mapping document path

The PhenoRoam→ARC field tables and conceptual mapping rules SHALL live in
[`docs/mappers/phenoroam.md`](../../../docs/mappers/phenoroam.md). This spec remains the implementation contract and
MUST NOT restate those field tables. Implementations SHALL honour the mapping document linked here.

#### Scenario: Spec points at central PhenoRoam mapping doc

- **WHEN** a contributor needs PhenoRoam `phenoroam_record` source→ARC field placement rules
- **THEN** they use `docs/mappers/phenoroam.md` as the authoritative mapping source for this domain

### Requirement: Provide a phenoroam_general DataMapper

The system SHALL provide a shared DataMapper registered as `mapper.type: phenoroam_general` that accepts
`PayloadKind.phenoroam_record` and returns one or more `HarvestedArc` values. The mapper MUST map `pr:` vocabulary
directly to ARC — it MUST NOT convert through Schema.org or RDF as an intermediate.

#### Scenario: Minimal record yields HarvestedArc

- **WHEN** a `phenoroam_record` payload with title, description, and identifier is mapped
- **THEN** mapping succeeds and yields a `HarvestedArc` whose Investigation carries that title and description

### Requirement: Resolve a stable unique identifier without requiring DOI

The mapper SHALL set Investigation.identifier from a unique `itemUUID` when present and non-empty after trim; otherwise
it SHALL use a resolvable PhenoRoam landing-page URL derived from that UUID (or the OAI identifier). The mapper MUST NOT
require a DOI for a successful map.

#### Scenario: itemUUID becomes the investigation identifier

- **WHEN** the record carries a non-empty `itemUUID`
- **THEN** Investigation.identifier is derived from that UUID (after shared identifier sanitization)

#### Scenario: Missing UUID falls back to landing URL

- **WHEN** `itemUUID` is missing or blank but an OAI / catalog id is available
- **THEN** Investigation.identifier is derived from the landing-page URL form, not left empty

### Requirement: Map Study and Investigation nesting from pr blocks

When `pr:blockStudy` / `pr:blockInvestigation` (under study parent) are present, the mapper SHALL populate ARC Study and
Investigation metadata from those titles/descriptions. An Assay SHALL exist for process/annotation tables even when no
data files are harvested.

#### Scenario: Nested study and investigation titles appear in ARC

- **WHEN** the record contains `blockStudy` and nested `blockInvestigation` with titles
- **THEN** the mapped ARC exposes corresponding Study and Investigation title information

### Requirement: Contacts use shared display-name split and given-name policy

Person contacts from `pr:blockPerson` (responsible and other contacts) MUST be split with
`middleware.payload.person_names.split_display_name` and MUST obey `person-contact-given-name` (non-empty given name or
Comment / fail-closed — same rules as INSPIRE and Schema.org). Affiliation from `itemAffiliation` MUST become
`Person.Affiliation` when a Person is emitted.

#### Scenario: Full name yields Person with given and family

- **WHEN** `itemName` is `Marion Deichmann` and affiliation is present
- **THEN** the Investigation contacts include a Person with non-empty given and family names and that affiliation

### Requirement: MUST NOT invent data-file Output entities from metadata links

The mapper MUST NOT create ISA Data File / Output entities (or equivalent fabricated file nodes) for `pr:listDatafiles`
/ `pr:itemLink` values. Remote file URLs MAY appear only as Investigation/Assay comments or annotation-table cells that
do not imply local file payloads. This aligns with not fabricating Raw/Processed Data entities from metadata-only
sources.

#### Scenario: Datafile links do not become file Outputs

- **WHEN** a record lists one or more non-empty `itemLink` download URLs
- **THEN** the mapped ARC MUST NOT contain invented data-file Output entities for those links; mapping still succeeds

### Requirement: Annotation tables carry harvestable metadata fields

The mapper SHALL represent keywords via Investigation Comments (see keyword-comments) and other harvestable metadata via
Assay annotation-table comments suitable for metadata-only ARCs. Geographic bounding boxes MUST follow the Study
`Bounding Box` contract (see "PhenoRoam bbox MUST become Study Bounding Box in south west north east order"), not an
Assay geographic comment. Licence/rights text is **not** an annotation-table field — see the ARC licence requirement.

#### Scenario: Keywords appear as Investigation Comments

- **WHEN** the record contains keywords
- **THEN** those keywords are present in the mapped ARC as Investigation Comments per `keyword-comments`

### Requirement: The ARC licence MUST come from pr:itemLicense

`PhenoroamMapper` MUST set `ARC.License` from `license_text` (`pr:itemLicense`) via
`middleware.payload.arc_license.license_from_value`. Empty or whitespace-only values MUST leave ARCtrl's default "ALL
RIGHTS RESERVED BY THE AUTHORS". Values that match the repository's `mapper.placeholders` MUST be treated as absent and
also leave that default; without configured placeholders no value counts as a placeholder. The mapper MUST NOT
dual-write that licence as Investigation `Comment("License")`, Assay `Comment [License]`, a Study/Assay Parameter
`License`, or any other annotation-table licence field (#559, parent #672, #749).

#### Scenario: itemLicense becomes ARC.License

- **WHEN** a record has `license_text` `Creative Commons Attribution-ShareAlike 4.0 International`
- **THEN** the RO-Crate licence node text MUST be `Creative Commons Attribution-ShareAlike 4.0 International`
- **AND** the ARC MUST NOT include Investigation `Comment("License")` or Assay `Comment [License]` for that value

#### Scenario: Missing itemLicense keeps the ARCtrl default

- **WHEN** a record has no `license_text`
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"

#### Scenario: Configured placeholder licence keeps the ARCtrl default

- **GIVEN** a PhenoRoam repository whose `mapper.placeholders.values` contains `No information provided`
- **WHEN** a record has `license_text` `No information provided`
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"

#### Scenario: Real licence is kept when placeholders are configured

- **GIVEN** a PhenoRoam repository whose `mapper.placeholders.values` contains `No information provided`
- **WHEN** a record has `license_text` `Creative Commons Attribution-ShareAlike 4.0 International`
- **THEN** the RO-Crate licence node text MUST be `Creative Commons Attribution-ShareAlike 4.0 International`

#### Scenario: Without configured placeholders the value is kept

- **GIVEN** a PhenoRoam repository without `mapper.placeholders`
- **WHEN** a record has `license_text` `None`
- **THEN** the RO-Crate licence node text MUST be `None`

#### Scenario: Unrendered template licence keeps the ARCtrl default when enabled

- **GIVEN** a PhenoRoam repository with `mapper.placeholders.unrendered_templates: true`
- **WHEN** a record has `license_text` `$licenseURL`
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"

### Requirement: Phenoroam mapper MUST follow keyword-comments contract

`PhenoroamMapper` MUST emit Investigation keyword Comments for phenoroam keywords according to `keyword-comments`. It
MUST NOT add a Study `Data Collection` Keywords parameter for those terms. `docs/mappers/phenoroam.md` MUST match.

#### Scenario: Phenoroam keywords become Investigation Comments only

- **WHEN** a phenoroam record has keywords `Soil` and `Water`
- **THEN** the Investigation MUST include keyword Comments per `keyword-comments`, and the Study MUST NOT have a Data
  Collection Keywords parameter

### Requirement: Assay table MUST NOT invent an input source

The PhenoROAM Assay `Measurement` table MUST NOT contain an `Input [Source Name]` column, because no source field names
the material the dataset was produced from. `Output [URI]` and the Assay comments are not affected.

#### Scenario: Record mapped without an invented input

- **GIVEN** a PhenoROAM record with a catalogue identifier
- **WHEN** it is mapped
- **THEN** the Assay table has no `Input [Source Name]` column, the RO-Crate `@graph` has no `#Source_Dataset_Source`
  entity, and `Output [URI]` is its landing URL

### Requirement: Data Collection table MUST NOT invent a source or sample

The PhenoROAM Study `Data Collection` table MUST NOT contain an `Input [Source Name]` or an `Output [Sample Name]`
column, because no source field names the material studied or the sample produced. The `Keywords` parameter MUST be
unchanged, and the table MUST still be omitted when the record has no value for any of them.

#### Scenario: Record with keywords mapped without invented samples

- **GIVEN** a PhenoROAM record with keywords
- **WHEN** it is mapped
- **THEN** the `Data Collection` table has no `Input [Source Name]` or `Output [Sample Name]` column, the RO-Crate
  `@graph` has no `#Source_Research_Subject` or `#Sample_` entity, and the `Keywords` parameter keeps its values

#### Scenario: Record without those fields has no Data Collection table

- **GIVEN** a PhenoROAM record with no keywords
- **WHEN** it is mapped
- **THEN** the Study has no `Data Collection` table

### Requirement: PhenoRoam bbox MUST become Study Bounding Box in south west north east order

When `PhenoroamRecord.bbox` has west, south, east, and north that each parse as floats, `phenoroam_general` MUST add a
Study Spatial Sampling protocol table with parameter `Bounding Box` whose value is `south west north east` (same grammar
as INSPIRE; compatible with schema.org `GeoShape.box`). The mapper MUST NOT emit the Assay annotation comment
`Geographic Bounding Box` for that bbox. When any required side is missing or unparseable, the mapper MUST omit Study
`Bounding Box` (and MUST NOT emit the Assay geographic bbox comment either). `docs/mappers/phenoroam.md` MUST document
this contract.

#### Scenario: Full bbox becomes Study Bounding Box

- **WHEN** a record has bbox west `6.9895`, east `6.9922`, south `50.6152`, north `50.6165`
- **THEN** the Study Spatial Sampling `Bounding Box` ParameterValue MUST be `50.6152 6.9895 50.6165 6.9922`
- **AND** the Assay table MUST NOT include a `Geographic Bounding Box` comment

#### Scenario: Incomplete bbox omits Bounding Box

- **WHEN** a record has only west and east on `bbox`
- **THEN** the mapped ARC MUST NOT include a Study `Bounding Box` parameter or an Assay `Geographic Bounding Box`
  comment

### Requirement: Spatial Sampling table MUST NOT invent a source

The PhenoROAM Study `Spatial Sampling` table MUST NOT contain an `Input [Source Name]` or an `Output [Sample Name]`
column, because no source field names a source material or a sample. Its parameter columns (`Bounding Box`) MUST be
unchanged, and the table MUST still be omitted when the record has no spatial information.

#### Scenario: Record with spatial information mapped without an invented source

- **GIVEN** a PhenoROAM record with a complete bbox
- **WHEN** it is mapped
- **THEN** the `Spatial Sampling` table has no `Input [Source Name]` and no `Output [Sample Name]` column, the RO-Crate
  `@graph` has no `#Source_Geographic_Region` and no `#Sample_Selected_Location` entity, and its parameter columns
  (`Bounding Box`) keep their values

#### Scenario: Record without spatial information has no Spatial Sampling table

- **GIVEN** a PhenoROAM record without spatial information
- **WHEN** it is mapped
- **THEN** the Study has no `Spatial Sampling` table

### Requirement: The metadata change date MUST NOT become a dataset date

`PhenoroamMapper` MUST NOT use `md_change_date` (`pr:itemMDChangeDate`), the date the metadata record last changed, as
`Investigation.SubmissionDate`, `Investigation.PublicReleaseDate` or any other dataset date. When `md_change_date` is
non-empty, the mapper MUST write it as Investigation `Comment("Metadata Date")`, as the INSPIRE mapper does for
`gmd:dateStamp`. PhenoRoam records carry no dataset creation date, so `Investigation.SubmissionDate` MUST stay empty and
the mapper MUST NOT invent one (#749).

#### Scenario: Metadata change date does not become SubmissionDate

- **GIVEN** a PhenoRoam record with `pr:itemMDChangeDate` `2024-08-13`
- **WHEN** it is mapped
- **THEN** `Investigation.SubmissionDate` MUST be empty
- **AND** the RO-Crate root MUST NOT have a `dateCreated`

#### Scenario: Metadata change date is kept as a Metadata Date Comment

- **GIVEN** a PhenoRoam record with `pr:itemMDChangeDate` `2024-08-13`
- **WHEN** it is mapped
- **THEN** the Investigation MUST carry `Comment("Metadata Date")` with value `2024-08-13`

#### Scenario: No metadata change date gives no Comment and no SubmissionDate

- **GIVEN** a PhenoRoam record without `pr:itemMDChangeDate`
- **WHEN** it is mapped
- **THEN** the Investigation MUST NOT carry a `Metadata Date` Comment
- **AND** `Investigation.SubmissionDate` MUST be empty

#### Scenario: arc-export fixtures and mapping doc agree

- **WHEN** the PhenoRoam arc-export fixtures are regenerated
- **THEN** none of them MUST have a root `dateCreated`
- **AND** each MUST carry the `Metadata Date` Comment
- **AND** `docs/mappers/phenoroam.md` MUST map `md_change_date` to `Investigation.Comment("Metadata Date")`

### Requirement: The Study title MUST NOT be invented

`PhenoroamMapper` MUST title the Study from the record: the study title (`study.study_title`), else the dataset `title`,
else the investigation title (`study.investigation_title`). Whitespace-only values MUST count as missing. The mapper
MUST NOT use an invented literal such as `"PhenoRoam Study"` as the Study title (#749).

#### Scenario: Investigation title is the last fallback

- **GIVEN** a PhenoRoam record with an investigation title but no study title and no dataset title
- **WHEN** it is mapped
- **THEN** `Study.Title` MUST equal the investigation title
- **AND** `Study.Title` MUST NOT be `"PhenoRoam Study"`

#### Scenario: Dataset title comes before the investigation title

- **GIVEN** a PhenoRoam record with a dataset title and an investigation title but no study title
- **WHEN** it is mapped
- **THEN** `Study.Title` MUST equal the dataset title

#### Scenario: Whitespace-only study title counts as missing

- **GIVEN** a PhenoRoam record whose study title is only whitespace
- **WHEN** it is mapped
- **THEN** `Study.Title` MUST be taken from the fallback cascade

#### Scenario: Mapping doc and principles agree

- **WHEN** `docs/mappers/phenoroam.md` describes the Study title
- **THEN** it MUST give the cascade study title → `title` → investigation title, with no literal default
- **AND** `openspec/principles.md` MUST NOT list the PhenoRoam Study title as known debt
