# ckanext-dcat-to-arc-mapping Specification

## Purpose

Shared RDF DataMapper that maps one DCAT-AP `dcat:Dataset` graph in the CKAN `ckanext-dcat` flavour to an ARC.

**Authoritative Mapping Source:** [docs/mappers/ckanext-dcat.md](../../../docs/mappers/ckanext-dcat.md) defines the
conceptual mapping rules. This spec captures the implementation contract.

## Requirements

### Requirement: Authoritative CKAN ckanext-dcat mapping document path

The CKAN `ckanext-dcat` DCAT-AP→ARC field tables and conceptual mapping rules SHALL live in
[`docs/mappers/ckanext-dcat.md`](../../../docs/mappers/ckanext-dcat.md). This spec remains the implementation contract
and MUST NOT restate those field tables. Implementations SHALL honour the mapping document linked here.

#### Scenario: Spec points at central ckanext-dcat mapping doc

- **WHEN** a contributor needs CKAN `ckanext-dcat` source→ARC field placement rules
- **THEN** they use `docs/mappers/ckanext-dcat.md` as the authoritative mapping source for this domain

### Requirement: Register a ckanext_dcat DataMapper

The system SHALL register a DataMapper under `MapperType.ckanext_dcat` (`mapper.type: ckanext_dcat`) accepting
`rdf_graph`. The mapper type child MUST NOT accept `catalog_name` or `catalog_url` (unknown keys fail closed). Catalog /
RDI provenance MUST NOT be configured on the harvester mapper; it is owned by the middleware API `known_rdis` registry.
Optional `spatial_extent_max_chars` (positive integer; default 15_000) caps WKT length for the Spatial Extent comment.

#### Scenario: Composes with the jsonld parser

- **WHEN** a generic repository uses nested `protocol.dcat_ap.entry_url` (or deprecated flat `protocol_type: dcat_ap` +
  `sitemap_url`), `parser.type: jsonld` and `mapper.type: ckanext_dcat`
- **THEN** config validation succeeds and each discovered dataset yields a `HarvestedArc`

#### Scenario: catalog fields are rejected

- **WHEN** a `mapper.ckanext_dcat` (or lifted flat) block sets `catalog_name` or `catalog_url`
- **THEN** configuration validation fails

### Requirement: Map dcat:Dataset to ARC Investigation, Study and Assay

The mapper SHALL build an ARC Investigation from the `dcat:Dataset` (title, description, identifier slug derived from
the dataset IRI) with Investigation comments for source identifier, modified date, keywords, language, publisher,
contact point and spatial extent. It MUST NOT write `Investigation.Comment("Data Catalog")` from mapper config. It SHALL
add one Study (`<id>_study`) with a dataset-processing table and one Assay (`<id>_assay`) with a distribution table; the
Assay has no table when the distribution table would have no columns (see "Assay table MUST NOT invent an input
source").

#### Scenario: Dataset with distribution

- **WHEN** a dataset graph has a title and one `dcat:Distribution`
- **THEN** the ARC root carries the title and a stable identifier derived from the dataset IRI

#### Scenario: No Data Catalog comment from mapper

- **WHEN** a dataset is mapped successfully
- **THEN** the Investigation MUST NOT carry a `Comment("Data Catalog")` produced by `CkanextDcatMapper`

### Requirement: Fail closed on missing dcat:Dataset title

The mapper MUST require a non-empty `dcterms:title` (after trim) for Investigation / Study / Assay titles. It MUST NOT
invent display titles such as `Untitled`. When the title is missing or blank, mapping MUST fail closed with a mapping
error (no `HarvestedArc`). Identifier fallbacks MUST NOT invent `untitled` when sanitization and the title slug are both
empty.

#### Scenario: Dataset without dcterms:title fails mapping

- **WHEN** a `dcat:Dataset` graph has no non-empty `dcterms:title`
- **THEN** mapping MUST raise a mapping error and MUST NOT return a HarvestedArc

### Requirement: Unwrap ckanext-dcat raw CKAN JSON-string fields

The mapper SHALL unwrap organisation literals that are raw CKAN JSON strings — a bare object or a single-element array
with `*_name` / `*_email` keys — into a display name with email, and use any other literal verbatim.

#### Scenario: Maintainer JSON string

- **WHEN** a literal is `{"maintainer_name": "A", "maintainer_email": "a@x"}`
- **THEN** the mapped value is `A <a@x>`

### Requirement: dcterms:issued MUST be datePublished

`CkanextDcatMapper` MUST set Investigation and Study `PublicReleaseDate` (RO-Crate `datePublished`) from
`dcterms:issued`, else `dcterms:modified`. `SubmissionDate` (RO-Crate `dateCreated`) MUST stay empty.

#### Scenario: Issued date

- **WHEN** a dataset has `dcterms:issued` "2025-11-25T11:58:28"
- **THEN** the RO-Crate root `datePublished` MUST be "2025-11-25T11:58:28" and the root MUST NOT have `dateCreated`

#### Scenario: Only a modified date

- **WHEN** a dataset has no `dcterms:issued` and `dcterms:modified` "2026-01-02"
- **THEN** the RO-Crate root `datePublished` MUST be "2026-01-02"

### Requirement: Dataset Processing protocol MUST NOT invent input or output entities

The ckanext-dcat mapper's Study "Dataset Processing" protocol table MUST NOT contain `Input` or `Output` columns whose
values are not present in the source record. Its remaining parameter columns MUST still be emitted where applicable. The
Assay annotation table's `Output [URI]` column is governed by "Assay Output URI MUST come from a distribution URL". The
protocol MUST NOT carry a Keywords parameter; keywords belong on Investigation Comments per `keyword-comments`.

#### Scenario: No fabricated entities

- **WHEN** a ckanext-dcat dataset with keywords and languages is mapped to an ARC
- **THEN** the RO-Crate `@graph` contains no `Published Dataset` File entity and no `Raw Data` Source

#### Scenario: Protocol parameters are kept

- **WHEN** the same record is mapped
- **THEN** the Dataset Processing protocol still carries the Processing Description and Language parameters where the
  dataset has them, and MUST NOT carry a Keywords parameter

#### Scenario: Assay output unchanged

- **WHEN** a record with a distribution access or download URL is mapped
- **THEN** the Assay annotation table's `Output [URI]` column has the same value as before this change; records without
  such a URL follow "Assay Output URI MUST come from a distribution URL"

### Requirement: The ARC licence MUST come from dcterms:license

`CkanextDcatMapper` MUST set `ARC.License` from `dcterms:license` on the `dcat:Dataset` and/or its `dcat:Distribution`
resources via `LinkedDataMapper.license` (`middleware.payload.arc_license.license_from_value`). A literal or IRI value
MUST be used as given. A blank-node value (e.g. a `dct:LicenseDocument` without a URL) MUST contribute its `dct:title`,
or its `dct:identifier` when it has no title; a blank node with neither MUST contribute nothing. When several distinct
values are present they MUST be unique-sorted and joined with `"; "`. Empty values and placeholders MUST leave ARCtrl's
default "ALL RIGHTS RESERVED BY THE AUTHORS". The mapper MUST NOT dual-write that licence as Investigation
`Comment("License")`, Assay `Comment [License]`, a Study/Assay Parameter `License`, or any other annotation-table
licence field (#530, parent #672). When the source DCAT graph has no licence (e.g. some SRADI exports), the ARCtrl
default remains — the harvester MUST NOT invent a licence from CKAN `package_show`.

#### Scenario: Distribution licence becomes ARC.License

- **WHEN** a dataset has a distribution with `dcterms:license` `https://opendefinition.org/od/2.1/en/`
- **THEN** the RO-Crate licence node text MUST be `https://opendefinition.org/od/2.1/en/`
- **AND** the ARC MUST NOT include Investigation `Comment("License")` or Assay `Comment [License]` for that value

#### Scenario: Missing dcterms:license keeps the ARCtrl default

- **WHEN** a dataset and its distributions have no `dcterms:license`
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"

#### Scenario: Blank LicenseDocument title becomes ARC.License

- **WHEN** a distribution (or the dataset) has `dcterms:license` pointing to a blank `dct:LicenseDocument` with
  `dct:title` "Other (Not Open)" and `dct:identifier` "other-closed"
- **THEN** the RO-Crate licence node text MUST be "Other (Not Open)"
- **AND** the ARC MUST NOT include Investigation `Comment("License")` or Assay `Comment [License]` for that value

#### Scenario: Blank LicenseDocument without title uses its identifier

- **WHEN** the blank `dct:LicenseDocument` has `dct:identifier` "other-closed" and no `dct:title`
- **THEN** the RO-Crate licence node text MUST be "other-closed"

#### Scenario: Blank LicenseDocument without title or identifier keeps the default

- **WHEN** `dcterms:license` points to a blank node with neither `dct:title` nor `dct:identifier`, and there is no other
  licence value
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"

#### Scenario: IRI and blank-node licences are joined

- **WHEN** one distribution has `dcterms:license` `https://www.apache.org/licenses/LICENSE-2.0` and another a blank
  `dct:LicenseDocument` with `dct:title` "Other (Not Open)"
- **THEN** the RO-Crate licence node text MUST be both values unique-sorted and joined with `"; "`

### Requirement: ckanext-dcat mapper MUST follow keyword-comments contract

`CkanextDcatMapper` MUST emit Investigation keyword Comments for `dcat:keyword` values according to `keyword-comments`
(aggregate separator `", "`). `docs/mappers/ckanext-dcat.md` MUST match.

#### Scenario: DCAT keywords become Investigation Comments

- **WHEN** a dataset has `dcat:keyword` values `Soil` and `Water`
- **THEN** the Investigation MUST include aggregate `Keywords` and per-term `keyword [Soil]` / `keyword [Water]`

### Requirement: The Investigation MUST carry the dataset landing page as a Landing Page comment

The `ckanext_dcat` mapper MUST add exactly one Investigation comment `Landing Page` when a landing page is known, so
that ARC consumers read it under the same key as for the schema.org and Regal mappers. The value MUST be the first
http(s) `dcat:landingPage` in a deterministic order; when there is none, it MUST be the `dcat:Dataset` IRI if that IRI
is http(s). Otherwise the mapper MUST add no `Landing Page` comment and mapping MUST still succeed. The mapper MUST NOT
add a `URL` comment.

#### Scenario: Explicit landing page

- **GIVEN** a `dcat:Dataset` with `dcat:landingPage` `https://repo.example.org/page/abc`
- **WHEN** it is mapped
- **THEN** the Investigation has the comment `Landing Page` = `https://repo.example.org/page/abc`

#### Scenario: Dataset IRI as landing page

- **GIVEN** a `dcat:Dataset` with IRI `https://ckan.example.org/dataset/abc` and no `dcat:landingPage`
- **WHEN** it is mapped
- **THEN** the Investigation has the comment `Landing Page` = `https://ckan.example.org/dataset/abc`

#### Scenario: Several landing pages

- **GIVEN** a `dcat:Dataset` with two http(s) `dcat:landingPage` values
- **WHEN** it is mapped twice
- **THEN** the Investigation has exactly one `Landing Page` comment, with the same value both times

#### Scenario: No usable landing page

- **GIVEN** a `dcat:Dataset` whose IRI is not http(s) (for example `urn:uuid:…`) and that has no http(s)
  `dcat:landingPage`
- **WHEN** it is mapped
- **THEN** the Investigation has no `Landing Page` comment and mapping succeeds

#### Scenario: No URL comment

- **WHEN** any `dcat:Dataset` is mapped
- **THEN** the Investigation has no `URL` comment

### Requirement: Assay Output URI MUST come from a distribution URL

The ckanext-dcat mapper MUST set the Assay `Measurement` table's `Output [URI]` to the first distribution
`dcat:accessURL` or `dcat:downloadURL` when there is one. When the dataset has no such URL, the table MUST NOT contain
an `Output [URI]` column and MUST NOT fall back to the `dcat:Dataset` IRI; it MUST still contain one row with the
distribution comments the dataset has. The Investigation `Landing Page` comment is not affected.

#### Scenario: Dataset without a distribution URL

- **GIVEN** a `dcat:Dataset` with IRI `https://ckan.example.org/dataset/abc` and no distribution access or download URL
- **WHEN** it is mapped
- **THEN** the Assay table has no `Output [URI]` column and the RO-Crate has no `URI` entity for
  `https://ckan.example.org/dataset/abc`

#### Scenario: Dataset with a distribution URL

- **GIVEN** a `dcat:Dataset` with a distribution whose `dcat:accessURL` is `https://data.example.org/file.csv`
- **WHEN** it is mapped
- **THEN** the Assay table's `Output [URI]` is `https://data.example.org/file.csv`

#### Scenario: Table and landing page kept without a URL

- **GIVEN** a `dcat:Dataset` with an http(s) IRI and one titled distribution without an access or download URL
- **WHEN** it is mapped
- **THEN** the Assay table has one row with a `Distribution Title` comment and no `Input [Source Name]` column, and the
  Investigation keeps its `Landing Page` comment

### Requirement: Assay table MUST NOT invent an input source

The ckanext-dcat Assay `Measurement` table MUST NOT contain an `Input [Source Name]` column, because no DCAT-AP property
names the material the distribution was produced from. When the table has no `Output [URI]` and no comment columns, the
Assay MUST NOT have an annotation table. Licence is not a Measurement comment (see ARC licence requirement).
`Output [URI]` and the remaining distribution comments are not affected.

#### Scenario: Dataset with a distribution URL

- **GIVEN** a `dcat:Dataset` with a distribution whose `dcat:accessURL` is `https://data.example.org/file.csv`
- **WHEN** it is mapped
- **THEN** the Assay table has no `Input [Source Name]` column, the RO-Crate `@graph` has no `#Source_Dataset_Source`
  entity, and `Output [URI]` is `https://data.example.org/file.csv`

#### Scenario: Dataset without distributions

- **GIVEN** a `dcat:Dataset` with an http(s) IRI and no `dcat:distribution`
- **WHEN** it is mapped
- **THEN** the Assay has no annotation table and the Investigation keeps its `Landing Page` comment

### Requirement: Spatial Extent MUST carry the WKT geometry

When a `dcat:Dataset` has `dct:spatial`, the ckanext-dcat mapper MUST add the Investigation comment `Spatial Extent`.
Its text MUST be the distinct `locn:geometry` literals typed `gsp:wktLiteral` of the `dct:spatial` location(s),
verbatim, sorted and joined with `"; "`. When there is no such literal, or the joined text is longer than
`mapper.ckanext_dcat.spatial_extent_max_chars` (default 15,000), the text MUST be the placeholder
`Geographic extent provided by the source RDI (see the RDI record).`; over the cap the mapper MUST log a WARNING naming
the dataset and the length and MUST attach a corresponding dataset warning on the yielded `HarvestedArc`. A dataset
without `dct:spatial` MUST NOT get the comment.

#### Scenario: Point geometry

- **GIVEN** a `dcat:Dataset` whose `dct:spatial` location has `locn:geometry "POINT (11.69 48.40)"^^gsp:wktLiteral`
- **WHEN** it is mapped
- **THEN** the Investigation comment `Spatial Extent` is `POINT (11.69 48.40)`
- **AND** the yielded `HarvestedArc` carries no spatial-cap warning

#### Scenario: Geometry over the cap

- **GIVEN** a `dcat:Dataset` whose WKT literal is longer than `spatial_extent_max_chars`
- **WHEN** it is mapped
- **THEN** `Spatial Extent` is the placeholder, the WKT is not in the ARC, and a WARNING names the dataset and the
  length
- **AND** the yielded `HarvestedArc` carries a dataset warning about the truncated spatial extent

#### Scenario: No WKT literal

- **GIVEN** a `dcat:Dataset` whose `dct:spatial` location has only a GeoJSON `locn:geometry`
- **WHEN** it is mapped
- **THEN** `Spatial Extent` is the placeholder

#### Scenario: Several WKT literals

- **GIVEN** a `dcat:Dataset` whose location has the WKT literals `POINT (2 2)` and `POINT (1 1)`
- **WHEN** it is mapped
- **THEN** `Spatial Extent` is `POINT (1 1); POINT (2 2)`

#### Scenario: No dct:spatial

- **GIVEN** a `dcat:Dataset` without `dct:spatial`
- **WHEN** it is mapped
- **THEN** the Investigation has no `Spatial Extent` comment

#### Scenario: Configured cap

- **GIVEN** `mapper.ckanext_dcat.spatial_extent_max_chars: 50` and a 100-character WKT literal
- **WHEN** the dataset is mapped
- **THEN** `Spatial Extent` is the placeholder
- **AND** the yielded `HarvestedArc` carries a dataset warning about the truncated spatial extent

### Requirement: ARC contacts MUST come from dcterms:creator

`CkanextDcatMapper` MUST add one ARC contact with role `author` for each `dcterms:creator` of the `dcat:Dataset`. The
given and family name MUST be split from `foaf:name` with the shared display-name splitter, and the e-mail MUST be the
`foaf:mbox` value without its `mailto:` prefix; a creator without `foaf:mbox` MUST have no e-mail. A creator whose name
yields no given name MUST NOT become a contact; it MUST be recorded as Investigation `Comment("Creator Organization")`
and the record MUST still map. A dataset without `dcterms:creator` MUST have no contacts (#528).

#### Scenario: Creator with name and e-mail becomes an author contact

- **WHEN** a dataset has a `dcterms:creator` `foaf:Person` with `foaf:name` "Sebastian Burkhart" and `foaf:mbox`
  `mailto:sebastian.burkhart@hswt.de`
- **THEN** the Investigation MUST have a contact with first name "Sebastian", last name "Burkhart", e-mail
  "sebastian.burkhart@hswt.de" and role `author`

#### Scenario: Creator without e-mail

- **WHEN** a dataset has a `dcterms:creator` `foaf:Person` with `foaf:name` "Marija Knezevic" and no `foaf:mbox`
- **THEN** the contact MUST have no e-mail

#### Scenario: Creator without a given name becomes a Creator Organization comment

- **WHEN** a dataset has a `dcterms:creator` with `foaf:name` "FAO"
- **THEN** the Investigation MUST have no contact for it, MUST carry `Comment("Creator Organization")` "FAO", and the
  record MUST map

#### Scenario: Dataset without creator

- **WHEN** a dataset has no `dcterms:creator`
- **THEN** the Investigation MUST have no contacts

### Requirement: Release date MUST be an ISO 8601 date

`CkanextDcatMapper` MUST set the Investigation and Study `PublicReleaseDate` to the first of `dcterms:issued`,
`dcterms:modified` that is an ISO 8601 date or date-time, unchanged. A value that is not an ISO 8601 date MUST be
skipped. When neither is a date, `PublicReleaseDate` MUST be unset.

#### Scenario: Valid issued date passes through

- **WHEN** a dataset has `dcterms:issued` "2025-11-25T11:50:01.747313"
- **THEN** Investigation and Study `PublicReleaseDate` MUST be "2025-11-25T11:50:01.747313"

#### Scenario: No issued falls back to modified

- **WHEN** a dataset has no `dcterms:issued` and a valid `dcterms:modified`
- **THEN** `PublicReleaseDate` MUST be the `dcterms:modified` value

#### Scenario: Non-date issued falls back to modified

- **WHEN** `dcterms:issued` is not an ISO 8601 date and `dcterms:modified` is a valid date
- **THEN** `PublicReleaseDate` MUST be the `dcterms:modified` value

#### Scenario: No valid date

- **WHEN** `dcterms:issued` and `dcterms:modified` are both missing or not dates
- **THEN** `PublicReleaseDate` MUST be unset

#### Scenario: Golden files agree

- **WHEN** the SRADI arc-export fixtures are regenerated
- **THEN** they match this behaviour

### Requirement: dcterms:modified MUST be dateModified

`CkanextDcatMapper` MUST write `dcterms:modified` as the Investigation Comment `dateModified`, unchanged when it is an
ISO 8601 date or date-time, so ARCtrl writes it as the RO-Crate root `dateModified`. It MUST NOT write a `Modified`
Comment. When `dcterms:modified` is missing or not an ISO 8601 date, there MUST be no `dateModified` Comment and no root
`dateModified`.

#### Scenario: Modified date-time reaches the root

- **WHEN** a dataset has `dcterms:modified` "2025-11-25T11:50:01.747313"
- **THEN** the Investigation MUST carry `Comment("dateModified")` "2025-11-25T11:50:01.747313" and the RO-Crate root
  `dateModified` MUST be "2025-11-25T11:50:01.747313"

#### Scenario: No Modified comment

- **WHEN** a dataset with `dcterms:modified` is mapped
- **THEN** the Investigation MUST NOT carry a `Comment("Modified")`

#### Scenario: Missing or non-date modified

- **WHEN** a dataset has no `dcterms:modified`, or one that is not an ISO 8601 date
- **THEN** the Investigation MUST NOT carry a `dateModified` Comment and the RO-Crate root MUST NOT have `dateModified`

#### Scenario: Golden files and doc agree

- **WHEN** the SRADI arc-export fixtures are regenerated
- **THEN** each has a root `dateModified`, none has a `Modified` Comment, and `docs/mappers/ckanext-dcat.md` maps
  `dcterms:modified` to the `dateModified` Comment

### Requirement: Study Bounding Box MUST come from the WKT geometry

When a `dcat:Dataset`'s `dct:spatial` location has `locn:geometry` literals typed `gsp:wktLiteral`, the ckanext-dcat
mapper MUST add a Study `Spatial Sampling` table with one `Bounding Box` parameter, formatted `south west north east` by
`middleware.payload.geo.bounding_box`. The box MUST be the minimum and maximum of every coordinate pair of every
literal, read in lon/lat order (Z and M values ignored). It MUST be computed from the full geometry, independent of
`spatial_extent_max_chars`. A literal without a CRS prefix or with the CRS84 prefix MUST be used; when any literal does
not parse, has another CRS prefix, or has a latitude outside [-90, 90] or a longitude outside [-180, 180], the Study
MUST NOT get the table, the mapper MUST log a WARNING naming the dataset, and MUST attach a dataset warning on the
yielded `HarvestedArc`; the dataset MUST still be harvested. Without a WKT literal, or when every literal is `EMPTY`,
the Study MUST NOT get the table and no warning is raised.

#### Scenario: Polygon

- **GIVEN** a location with `locn:geometry "POLYGON ((11.6 48.3, 11.7 48.3, 11.7 48.4, 11.6 48.3))"^^gsp:wktLiteral`
- **WHEN** it is mapped
- **THEN** the Study has a `Spatial Sampling` table whose `Bounding Box` is `48.3 11.6 48.4 11.7`

#### Scenario: Several geometries

- **GIVEN** a location with a `MULTIPOLYGON` literal and a second `POINT` literal outside it
- **WHEN** it is mapped
- **THEN** the `Bounding Box` covers all coordinates of both literals

#### Scenario: Point

- **GIVEN** a location with `locn:geometry "POINT (11.69 48.40)"^^gsp:wktLiteral`
- **WHEN** it is mapped
- **THEN** the `Bounding Box` is `48.4 11.69 48.4 11.69`

#### Scenario: Geometry over the cap

- **GIVEN** a WKT literal longer than `spatial_extent_max_chars`
- **WHEN** it is mapped
- **THEN** `Spatial Extent` is the placeholder
- **AND** the Study `Bounding Box` is computed from the full geometry

#### Scenario: No WKT or empty geometry

- **GIVEN** a location with no WKT literal, or only `POLYGON EMPTY`
- **WHEN** it is mapped
- **THEN** the Study has no `Spatial Sampling` table and the `HarvestedArc` carries no bounding-box warning

#### Scenario: Unusable WKT

- **GIVEN** a WKT literal that does not parse, has the prefix `<http://www.opengis.net/def/crs/EPSG/0/4326>`, or has a
  latitude of 120
- **WHEN** it is mapped
- **THEN** the Study has no `Spatial Sampling` table, a WARNING names the dataset, the `HarvestedArc` carries a dataset
  warning, and the ARC is still yielded

#### Scenario: CRS84 prefix

- **GIVEN** a literal `"<http://www.opengis.net/def/crs/OGC/1.3/CRS84> POINT (11.69 48.40)"^^gsp:wktLiteral`
- **WHEN** it is mapped
- **THEN** the `Bounding Box` is `48.4 11.69 48.4 11.69`
