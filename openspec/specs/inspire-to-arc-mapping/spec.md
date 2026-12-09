# INSPIRE-to-ARC Mapping

## Purpose

Transforms the fully populated `InspireRecord` object into ARC investigation components (ISA).

**Authoritative Mapping Source:** [docs/mappers/inspire.md](../../../docs/mappers/inspire.md) defines the conceptual
mapping rules. This spec captures the implementation contract.

**Skill Reference:** Agents must load `.agents/skills/arctrl/SKILL.md` when writing or modifying code that constructs
`ArcInvestigation`, `ArcStudy`, or `ArcAssay` objects.

## Requirements

### Requirement: Authoritative INSPIRE mapping document path

The INSPIRE→ARC field tables and conceptual mapping rules SHALL live in
[`docs/mappers/inspire.md`](../../../docs/mappers/inspire.md). This spec remains the implementation contract and MUST
NOT restate those field tables. Implementations SHALL honour the mapping document linked here.

#### Scenario: Spec points at central INSPIRE mapping doc

- **WHEN** a contributor needs INSPIRE/`InspireRecord` source→ARC field placement rules
- **THEN** they use `docs/mappers/inspire.md` as the authoritative mapping source for this domain

### Requirement: Map each InspireRecord to exactly one ArcInvestigation with title, description,…

The system SHALL map each `InspireRecord` to exactly one `ArcInvestigation` with title, description, contacts,
publications, and ontology annotations as defined in the authoritative mapping source. The mapping implementation SHALL
live in `middleware.payload` as the shared `inspire_general` `DataMapper` (accepting `PayloadKind.inspire_record`).
Protocol plugins MUST NOT embed a second ISO→ARC implementation.

#### Scenario: Satisfies — Map each InspireRecord to exactly one ArcInvestigation with title, description,…

- **WHEN** the conditions described by this requirement apply
- **THEN** Map each `InspireRecord` to exactly one `ArcInvestigation` with title, description, contacts, publications,
  and ontology annotations as defined in the authoritative mapping source

#### Scenario: Shared mapper owns the mapping

- **WHEN** an INSPIRE (or future ISO) harvest path maps a record to ARC
- **THEN** mapping is performed by the registered `inspire_general` DataMapper in `middleware.payload`

### Requirement: Create one ArcStudy per record containing a Spatial Sampling protocol…

The system SHALL create one `ArcStudy` per record containing a Spatial Sampling protocol (omitted for
`nonGeographicDataset`) and a Data Acquisition protocol.

#### Scenario: Satisfies — Create one ArcStudy per record containing a Spatial Sampling protocol…

- **WHEN** the conditions described by this requirement apply
- **THEN** Create one `ArcStudy` per record containing a Spatial Sampling protocol (omitted for `nonGeographicDataset`)
  and a Data Acquisition protocol

### Requirement: Create one ArcAssay per record for Measurement output

The system SHALL create one `ArcAssay` per record for the Measurement annotation table (dataset URI / online resources).
The Assay MUST have no annotation table when that table would have no columns (see "Assay table MUST NOT invent an input
source"). The Data Processing protocol table MUST live on the Study, not on the Assay.

#### Scenario: Assay is Measurement-only; Data Processing is on the Study

- **WHEN** an InspireRecord with a `dataSetURI` is mapped
- **THEN** the Study contains the Data Processing protocol table and the Assay contains the Measurement annotation table
  (not a Data Processing protocol)

### Requirement: Serialize the resulting ARC via arc.ToROCrateJsonString() and return the JSON…

The system SHALL serialize the resulting ARC via `arc.ToROCrateJsonString()` and return the JSON string.

#### Scenario: Satisfies — Serialize the resulting ARC via arc.ToROCrateJsonString() and return the JSON…

- **WHEN** the conditions described by this requirement apply
- **THEN** Serialize the resulting ARC via `arc.ToROCrateJsonString()` and return the JSON string

### Requirement: Skip the Spatial Sampling protocol when record.hierarchy == "nonGeographicDataset"

The system SHALL skip the Spatial Sampling protocol when `record.hierarchy == "nonGeographicDataset"`.

#### Scenario: Satisfies — Skip the Spatial Sampling protocol when record.hierarchy == "nonGeographicDataset"

- **WHEN** the conditions described by this requirement apply
- **THEN** Skip the Spatial Sampling protocol when `record.hierarchy == "nonGeographicDataset"`

### Requirement: Skip records whose hierarchy is not in ["dataset", "series", "nonGeographicDataset"]

The system SHALL skip records whose hierarchy is not in `["dataset", "series", "nonGeographicDataset"]`.

#### Scenario: Satisfies — Skip records whose hierarchy is not in ["dataset", "series", "nonGeographicDataset"]

- **WHEN** the conditions described by this requirement apply
- **THEN** Skip records whose hierarchy is not in `["dataset", "series", "nonGeographicDataset"]`

### Requirement: Publication authors MUST come from author-role contacts in initial-space-last form

`InspireMapper` MUST fill `Publication.authors` from Investigation contacts whose role is `author`, matched
case-insensitively (the CSW role `author` is stored as NCIT label `Author`), in contact order. Each author MUST be
formatted `F. Last` (or the single available name part) and joined by `; `, via the shared
`middleware.payload.person_contacts.publication_authors` helper also used by the Regal and Schema.org mappers. The
`Last, F.` form MUST NOT be used, because the RO-Crate writer splits `Publication.authors` on `,`.

#### Scenario: Author role is matched despite the NCIT label

- **WHEN** a record has a contact `John Doe` with role `author` and a DOI resource identifier
- **THEN** the DOI Publication MUST have authors `J. Doe`

#### Scenario: Several authors survive RO-Crate serialization

- **WHEN** a record has author contacts `John Doe` and `Rita Roe` and a DOI resource identifier
- **THEN** the Publication authors MUST be `J. Doe; R. Roe`, and the RO-Crate MUST contain exactly one `#Author_*` node,
  `#Author_J. Doe; R. Roe`

### Requirement: The ARC licence MUST come from gmd:otherConstraints

`InspireMapper` MUST set `ARC.License` via `middleware.payload.inspire.license.inspire_license`, keeping ARCtrl's
default `LICENSE` path. The licence content MUST be, in order: the first GDI-DE JSON licence with an http(s) `url`, as
`name (url)` or the URL alone without a name; the first GeoNode licence text `Name (id): description`; the first text
that contains a URL on a known licence host; else the first `gmx:Anchor/@xlink:href` that is not an
`inspire.ec.europa.eu` code-list URI. A GeoNode `Not Specified` entry, access notes and other free text MUST NOT become
a licence; then the ARCtrl default "ALL RIGHTS RESERVED BY THE AUTHORS" stays.

#### Scenario: GDI-DE JSON licence

- **WHEN** `otherConstraints` contains free text naming CC BY 4.0 followed by
  `{"id": "cc-by/4.0", "name": "Creative Commons Namensnennung – 4.0 International (CC BY 4.0)", "url": "https://creativecommons.org/licenses/by/4.0/"}`
- **THEN** the RO-Crate licence node text MUST be
  `Creative Commons Namensnennung – 4.0 International (CC BY 4.0) (https://creativecommons.org/licenses/by/4.0/)`

#### Scenario: GeoNode licence text

- **WHEN** `otherConstraints` is `CC-BY (CC-BY): https://creativecommons.org/licenses/by/4.0/ (…/legalcode)` followed by
  a disclaimer
- **THEN** the RO-Crate licence node text MUST be the `CC-BY (CC-BY): …` constraint

#### Scenario: No licence specified

- **WHEN** `otherConstraints` is `Not Specified: The original author did not specify a license.`
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"

#### Scenario: Written ARC keeps the licence as a file

- **WHEN** the RO-Crate is read with `ARC.from_rocrate_json_string` and written with `ARC.Write`
- **THEN** the ARC MUST contain a `LICENSE` file with the licence text and no directory named after a URL

### Requirement: Licence-bearing otherConstraints MUST NOT dual-write as Comments

`InspireMapper` MUST NOT publish licence-bearing `gmd:otherConstraints` text or non-registry licence
`gmx:Anchor/@xlink:href` values as Investigation Comments (`Other Constraints` / `Other Constraints URLs`). Those values
feed `ARC.License` only (#485, parent #672). Non-licence access notes and INSPIRE code-list anchors MAY remain as
Comments. The mapper MUST NOT invent Investigation `Comment("License")`, Assay `Comment [License]`, or a Study/Assay
Parameter `License`.

#### Scenario: GDI-DE JSON licence is only on ARC.License

- **WHEN** `otherConstraints` contains a GDI-DE JSON licence with name and URL plus an access note
  `available on request from the data owner`
- **THEN** the RO-Crate licence node text MUST be `name (url)` for that JSON
- **AND** Investigation Comments MUST NOT include the JSON (or its URL) under `Other Constraints` /
  `Other Constraints URLs`
- **AND** the access note MAY appear under `Other Constraints`

#### Scenario: Licence anchor URL is only on ARC.License

- **WHEN** `otherConstraints` has a `gmx:Anchor/@xlink:href` `https://creativecommons.org/licenses/by/4.0/`
- **THEN** the RO-Crate licence node text MUST be that URL
- **AND** Investigation Comments MUST NOT list that URL under `Other Constraints URLs`

#### Scenario: GDI-DE JSON wins over a bare licence URL

- **WHEN** `otherConstraints` contains a GDI-DE JSON licence with name and URL and `otherConstraints` URLs also list
  that same http(s) licence URL
- **THEN** the RO-Crate licence node text MUST be `name (url)` from the JSON, not the bare URL alone

### Requirement: The dataset date MUST come from the citation, not gmd:dateStamp

`InspireMapper` MUST set Investigation and Study `PublicReleaseDate` (RO-Crate `datePublished`) from the citation
`CI_Date` entries: the earliest `publication` date, else the latest `revision` date, else the earliest `creation` date;
without any of these it MUST stay empty. Investigation and Study `SubmissionDate` (RO-Crate `dateCreated`) MUST be the
earliest `creation` date, and empty without one. `gmd:dateStamp` MUST NOT be used as a dataset date; it MUST be kept as
the Investigation Comment `Metadata Date`.

#### Scenario: BonaRes record

- **WHEN** a record has `dateStamp` 2026-08-18T12:06:54Z and a citation `publication` date 2026-05-19T16:11:37Z
- **THEN** `PublicReleaseDate` MUST be 2026-05-19T16:11:37Z, `SubmissionDate` MUST be empty and the `Metadata Date`
  Comment 2026-08-18T12:06:54Z

#### Scenario: No publication date

- **WHEN** a record has `creation` and `revision` dates only
- **THEN** `PublicReleaseDate` MUST be the latest `revision` date and `SubmissionDate` the earliest `creation` date

#### Scenario: No citation date

- **WHEN** a record has no typed citation date
- **THEN** `PublicReleaseDate` and `SubmissionDate` MUST be empty

### Requirement: DOIs MUST be bare and normalised

`InspireMapper` MUST pass each citation resource identifier code (else its URL) through
`middleware.payload.dois.normalize_doi`, which strips any number of `doi:`, `https://doi.org/`, `https://dx.doi.org/`
and `https://www.doi.org/` prefixes and returns the bare `10.<registrant>/<suffix>` DOI. Each distinct DOI
(case-insensitive) MUST become one Publication with that bare DOI. Codes that are not DOIs MUST NOT become Publications.
The Schema.org and Regal mappers MUST use the same helper.

#### Scenario: GeoNode stacked prefixes

- **WHEN** a resource identifier code is `doi:https://doi.org/10.4228/zalf.vjcp-vep3` with URL
  `https://dx.doi.org/https://doi.org/10.4228/zalf.vjcp-vep3`
- **THEN** the RO-Crate citation `identifier` MUST be `10.4228/zalf.vjcp-vep3`

#### Scenario: Not a DOI

- **WHEN** a resource identifier code is an ISBN or `doi:https://www.ncbi.nlm.nih.gov/…`
- **THEN** no Publication MUST be created for it

### Requirement: Organisation-only creators MUST use `Creator Organization`

An organisation-only `CI_ResponsibleParty` (or an individualName without a given name) whose role is `author`,
`originator` or `principalInvestigator` MUST become the Investigation Comment `Creator Organization` (see
`person-contact-given-name`). Other roles MUST keep the Comment named after the role.

#### Scenario: Thünen Atlas

- **WHEN** a record's only contacts are the organisation `Thünen-Institut Zentrum für Informationsmanagement` as
  originator, author and pointOfContact
- **THEN** the Investigation MUST have one Comment `Creator Organization` and one Comment `Point of Contact` for it, and
  no Person contact

#### Scenario: Owner is not a creator

- **WHEN** an organisation-only contact has role `owner`
- **THEN** it MUST be the Comment `Owner`, not `Creator Organization`

### Requirement: Placeholder values in optional INSPIRE fields MUST be treated as absent

`InspireRecord` and its nested models MUST treat a value of an optional field as absent when the whole value matches the
repository's `inspire.placeholders` (case-insensitive, surrounding whitespace ignored): a scalar MUST fall back to the
field default and list items MUST be removed. `IsoParser` MUST take a single `IsoParserConfig` (`value_bounds`,
`placeholders`), which the INSPIRE plugin `Config` extends, and MUST validate records with the context returned by
`middleware.payload.inspire.models.validation_context(value_bounds, placeholders)`. The context key names MUST stay
private to `models.py`. `InspirePlugin` MUST NOT read placeholders from the mapper config. Only without a validation
context (direct model construction) the `PlaceholderConfig` model defaults MUST apply, which match nothing. Required
fields (`identifier`, `title`, `abstract`) MUST keep their value.

#### Scenario: GeoNode "None" in optional elements

- **WHEN** the repository's `inspire.placeholders.values` is ["None", "No information provided"]
- **AND** a record has `purpose` "None", `supplementalInformation` "No information provided" and `graphicOverview`
  ["None", "https://example.com/thumb.png"]
- **THEN** `purpose` and `supplemental_information` MUST be `None` and `graphic_overviews` MUST be
  ["https://example.com/thumb.png"], and the record MUST validate

#### Scenario: Placeholder abstract

- **WHEN** the repository's `inspire.placeholders.values` is ["No abstract provided"]
- **AND** a record has the abstract "No abstract provided"
- **THEN** `abstract` MUST stay "No abstract provided"

#### Scenario: Only configured values

- **WHEN** the repository's `inspire.placeholders.values` is ["Keine Angabe"]
- **THEN** `purpose` "keine angabe" MUST be absent and `edition` "None" MUST be kept

#### Scenario: Nothing configured

- **WHEN** the repository has no `inspire.placeholders`
- **THEN** `purpose` "None" MUST be kept

### Requirement: The latest revision date MUST be dateModified

`InspireMapper` MUST add the Investigation Comment `dateModified` (RO-Crate root `dateModified`) from the latest
citation `CI_Date` of type `revision`. `gmd:dateStamp` MUST NOT be used; without a revision date there MUST be no
`dateModified`.

#### Scenario: Two revision dates

- **WHEN** a record has revision dates 2021-05-05 and 2023-07-07
- **THEN** the RO-Crate root `dateModified` MUST be "2023-07-07"

#### Scenario: Only a dateStamp

- **WHEN** a record has `dateStamp` 2026-08-18 and no revision date
- **THEN** the RO-Crate root MUST NOT have `dateModified`

### Requirement: Assay output URI MUST NOT be invented

The INSPIRE Assay annotation table MUST have an `Output [URI]` column only when the `InspireRecord` has a `dataSetURI`
or at least one online resource. The value is the `dataSetURI` when present, otherwise the first online resource URL. A
record with neither MUST produce an Assay table without an `Output [URI]` column and MUST NOT produce any placeholder
URI. The table keeps its single row with the Graphic Overview comment where present.

#### Scenario: No URI available

- **WHEN** a record with no `dataSetURI` and no online resources is mapped
- **THEN** the Assay table has no `Output [URI]` column and the RO-Crate `@graph` has no `@type: URI` entity whose `@id`
  ends in `_dataset`

#### Scenario: dataSetURI present

- **WHEN** a record with a `dataSetURI` is mapped
- **THEN** `Output [URI]` is the `dataSetURI`

#### Scenario: Only online resources

- **WHEN** a record with online resources and no `dataSetURI` is mapped
- **THEN** `Output [URI]` is the first online resource URL and the Online Resource comments skip it

#### Scenario: Row kept without URI

- **WHEN** a record with no URI but a graphic overview is mapped
- **THEN** the Assay table has one row with the Graphic Overview comment and no `Input [Source Name]` column

### Requirement: Assay table MUST NOT invent an input source

The INSPIRE Assay `Measurement` table MUST NOT contain an `Input [Source Name]` column, because no INSPIRE field names
the material the measurement started from. When the table has no `Output [URI]` and no comment columns, the Assay MUST
NOT have an annotation table. `Output [URI]` and the comment columns are not affected.

#### Scenario: Record with a dataset URI

- **GIVEN** an InspireRecord with a `dataSetURI`
- **WHEN** it is mapped
- **THEN** the Assay table has no `Input [Source Name]` column, the RO-Crate `@graph` has no `#Source_Dataset_Source`
  entity, and `Output [URI]` is the `dataSetURI`

#### Scenario: Record without Assay data

- **GIVEN** an InspireRecord with no `dataSetURI`, no online resources and no graphic overview
- **WHEN** it is mapped
- **THEN** the Assay has no annotation table

### Requirement: InspireMapper MUST emit Assay Sensor Acquisition protocol from acquisition_information

When `InspireRecord.acquisition_information` yields at least one non-empty parameter value after mapping,
`InspireMapper` MUST add an Assay protocol table named `Sensor Acquisition` with **parameter columns only** (no invented
Input/Output Data or Sample columns). Platform labels MUST be taken from each platform’s description if non-empty, else
its identifier; instrument labels MUST be taken from each instrument’s type if non-empty, else its identifier. Multiple
labels MUST be joined with `"; "` in harvest-stable order (trim; drop empty; casefold-dedupe; sort casefold then
original). Parameter names MUST be `Platform` and/or `Instrument` when the corresponding joined value is non-empty. When
acquisition is absent or yields no parameters, the mapper MUST NOT add a `Sensor Acquisition` table. Assay
`TechnologyPlatform` MUST remain the existing hardcoded annotation in this requirement. `docs/mappers/inspire.md` MUST
describe this protocol mapping.

#### Scenario: Acquisition present emits parameter-only protocol

- **WHEN** a record has platform description `Sentinel-2` and instrument type `MSI`
- **THEN** the Assay MUST have a table `Sensor Acquisition` with parameters `Platform` = `Sentinel-2` and `Instrument` =
  `MSI`, and MUST NOT have invented Input/Output columns on that table

#### Scenario: No acquisition omits the protocol

- **WHEN** a record has empty `acquisition_information`
- **THEN** the Assay MUST NOT have a table named `Sensor Acquisition`

### Requirement: InspireMapper MUST emit Investigation Comment Keywords from keyword term names

When `InspireRecord.keywords` is non-empty after parsing and validation, `InspireMapper` MUST emit Investigation keyword
Comments per the `keyword-comments` capability: per-term Comments from each retained `KeywordTerm` (label = name; term
URI = `url` when present) and the aggregate `Keywords` Comment from subject/plain names. Names MUST be trimmed; empty
names MUST be dropped. Thesaurus title MUST NOT be required to emit Comments and MUST NOT be written into Comment text
in this requirement. When `keywords` is empty, the mapper MUST NOT emit keyword Comments. `docs/mappers/inspire.md` MUST
describe aggregate + per-term Comments (including URI when present).

#### Scenario: Keyword names become one Comment

- **WHEN** a record with keyword terms named `Soil`, `soil`, and `Agriculture` is mapped
- **THEN** the Investigation MUST have Comment `Keywords` with text `Agriculture, Soil` (one representative spelling per
  casefold key; sorted)

#### Scenario: Empty keywords omit the Comment

- **WHEN** a record with an empty `keywords` list is mapped
- **THEN** the Investigation MUST NOT have a Comment named `Keywords`

#### Scenario: Per-term Comment uses URL when present

- **WHEN** a record has keyword name `Germany` with url `http://example.org/agrovoc/germany`
- **THEN** the Investigation MUST have Comment `keyword [http://example.org/agrovoc/germany]` with text `Germany`

### Requirement: Person ORCIDs from contact online resources MUST be Person.ORCID

When mapping an ISO `CI_ResponsibleParty` to an ARC Person, `InspireMapper` MUST set `Person.ORCID` to the bare ORCID iD
when `online_resource_url` (else `online_resource_name`, when that alone is ORCID-shaped) normalizes via
`middleware.payload.person_contacts.orcid_id`. When `Person.ORCID` is set from that resource, the mapper MUST NOT also
append a Person Comment whose value is that ORCID URL/iD (including Comments named `ORCID` or the online-resource name).
Non-ORCID online resources MUST keep the existing Person Comment behaviour (`online_resource_name` or `Online Resource`
→ URL). Field tables in `docs/mappers/inspire.md` MUST describe ORCID → `Person.ORCID` (not Comment-only).

#### Scenario: ORCID onlineResource becomes Person.ORCID

- **WHEN** a person contact has `online_resource_url` `https://orcid.org/0000-0002-1825-0097`
- **THEN** `Person.ORCID` MUST be `0000-0002-1825-0097` and the Person MUST NOT have a Comment whose value is that ORCID
  URL or bare iD

#### Scenario: Non-ORCID website stays a Comment

- **WHEN** a person contact has `online_resource_url` `https://example.org/people/jane`
- **THEN** `Person.ORCID` MUST stay empty and the Person MUST keep an online-resource Comment with that URL

#### Scenario: Bare ORCID iD in online resource name

- **WHEN** a person contact has no usable `online_resource_url` but `online_resource_name` is `0000-0002-1825-0097`
- **THEN** `Person.ORCID` MUST be `0000-0002-1825-0097` and that iD MUST NOT be duplicated as a Person Comment

### Requirement: Study Bounding Box ParameterValue MUST use south west north east order

When `InspireRecord.spatial_extent` is a four-number bbox (`west`, `south`, `east`, `north` — OWSLib
`minx,miny,maxx,maxy`), `InspireMapper` MUST set the Study Spatial Sampling protocol parameter named `Bounding Box` to
the string `south west north east` (four numbers separated by single spaces; no brackets). That order is the ARC
contract (compatible with schema.org `GeoShape.box` for catalog export). The mapper MUST NOT write INSPIRE
west/south/east/north order or a bracketed list into that ParameterValue. `docs/mappers/inspire.md` MUST document this
contract and the conversion from `EX_GeographicBoundingBox`.

#### Scenario: INSPIRE bbox becomes south west north east string

- **WHEN** a record has `spatial_extent` `[10.0, 48.0, 11.0, 49.0]` (west, south, east, north)
- **THEN** the Spatial Sampling `Bounding Box` ParameterValue MUST be `48.0 10.0 49.0 11.0`

#### Scenario: No spatial extent omits Bounding Box

- **WHEN** a geographic record has no `spatial_extent` but still emits Spatial Sampling for other parameters
- **THEN** the protocol MUST NOT include a `Bounding Box` parameter

### Requirement: Spatial Sampling table MUST NOT invent a source

The INSPIRE Study `Spatial Sampling` table MUST NOT contain an `Input [Source Name]` or an `Output [Sample Name]`
column, because no source field names a source material or a sample. Its parameter columns (`Bounding Box`,
`Coordinate Reference System`, spatial resolution) MUST be unchanged, and the table MUST still be omitted when the
record has no spatial information.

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
