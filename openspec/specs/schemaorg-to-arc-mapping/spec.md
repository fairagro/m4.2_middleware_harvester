# Schema.org to ARC Mapping

## Purpose

Transforms a Schema.org RDF graph (parsed from JSON-LD embedded in HTML pages or inline in API responses) into ARC
investigation components (ISA). The graph may contain one or more `schema:Dataset` entities, optionally nested within
`schema:DataCatalog`, with associated `schema:DataDownload` distributions.

**Authoritative Mapping Source:** [docs/mappers/schemaorg.md](../../../docs/mappers/schemaorg.md) defines the conceptual
mapping rules. This spec captures the implementation contract.

**Skill Reference:** Agents must load `.agents/skills/arctrl/SKILL.md` when writing or modifying code that constructs
`ArcInvestigation`, `ArcStudy`, or `ArcAssay` objects.

## Requirements

### Requirement: Authoritative Schema.org mapping document path

The Schema.org→ARC field tables and conceptual mapping rules SHALL live in
[`docs/mappers/schemaorg.md`](../../../docs/mappers/schemaorg.md). This spec remains the implementation contract and
MUST NOT restate those field tables. Implementations SHALL honour the mapping document linked here.

#### Scenario: Spec points at central Schema.org mapping doc

- **WHEN** a contributor needs Schema.org source→ARC field placement rules
- **THEN** they use `docs/mappers/schemaorg.md` as the authoritative mapping source for this domain

### Requirement: Map each Schema.org Dataset to exactly one Investigation

The system SHALL map each `schema:Dataset` entity in the input graph to exactly one `Investigation` with title,
description, contacts, publications, ontology annotations, and investigation comments as defined in the authoritative
mapping source.

#### Scenario: Single Dataset per graph

- **GIVEN** an RDF graph containing exactly one `schema:Dataset` subject with `schema:name` "Soil Moisture Time Series
  2023"
- **WHEN** the mapper processes the graph
- **THEN** exactly one `Investigation` is produced with title "Soil Moisture Time Series 2023"

#### Scenario: Multiple Dataset entities on one page

- **GIVEN** an RDF graph containing two `schema:Dataset` subjects: Dataset A (`schema:name` "Dataset Alpha", `@id`
  "https://example.org/dataset/alpha") and Dataset B (`schema:name` "Dataset Beta", `@id`
  "https://example.org/dataset/beta")
- **WHEN** the mapper processes the graph
- **THEN** two mapping outputs are produced, one per Dataset, each with its own `Investigation.identifier` derived from
  that Dataset's identity cascade (page / harvest identifiers MUST NOT be used when more than one Dataset is present)
- **AND** the outputs are yielded in deterministic subject order (`StableGraph.subjects_of_types` / sort key),
  independent of RDF triple insertion order

#### Scenario: Dataset nested in DataCatalog

- **GIVEN** an RDF graph with a `schema:DataCatalog` subject that has `schema:hasPart` pointing to two `schema:Dataset`
  subjects
- **WHEN** the mapper processes the graph
- **THEN** two mapping outputs are produced (one per Dataset); the DataCatalog itself does not produce an Investigation

### Requirement: Reject graphs with no mappable Dataset

The system SHALL reject (mapping error) RDF graphs that contain no `schema:Dataset` subject (in either
`http://schema.org/` or `https://schema.org/` namespace).

#### Scenario: Empty graph

- **GIVEN** an RDF graph with no triples
- **WHEN** the mapper processes the graph
- **THEN** a mapping error is raised

#### Scenario: Only DataCatalog, no Dataset

- **GIVEN** an RDF graph containing only a `schema:DataCatalog` with no `schema:hasPart` linking to any `schema:Dataset`
- **WHEN** the mapper processes the graph
- **THEN** a mapping error is raised

### Requirement: Validate @context before mapping

The system SHALL ensure harvest-time acceptance of remote JSON-LD `@context` IRIs for Schema.org HTML/`jsonld` sources
is governed by `parser.allowed_context_url` and the shared context loader (not a hard-coded Schema.org-only parse-time
allowlist). Mapper-side vocabulary expectations for Schema.org graphs MAY remain, but MUST NOT reintroduce a second
hard-coded remote-context allowlist that rejects an IRI already accepted by the parser for that repository. `@import`
and nested remote `@context` loads discovered while resolving a root MUST be absolute `http(s)` IRIs resolved through
the shared loader cache. Relative imports remain rejected.

#### Scenario: Standard Schema.org HTTPS context

- **GIVEN** a JSON-LD payload with `"@context": "https://schema.org/"` and
  `parser.allowed_context_url: "https://schema.org/"`
- **WHEN** the record is harvested through `html_jsonld` or `jsonld`
- **THEN** context resolution uses the shared loader and mapping may proceed on the resulting graph

#### Scenario: Standard Schema.org HTTP context

- **GIVEN** a JSON-LD payload with `"@context": "http://schema.org/"` and
  `parser.allowed_context_url: "http://schema.org/"`
- **WHEN** the record is harvested through `html_jsonld` or `jsonld`
- **THEN** context resolution uses the shared loader and mapping may proceed on the resulting graph

#### Scenario: Mixed http/https in same graph

- **GIVEN** payloads that use different Schema.org IRI variants across records
- **WHEN** each repository sets `parser.allowed_context_url` to the IRI (or IRI list) used by that source
- **THEN** each record resolves under its configured URL (exact match; no cross-variant aliasing required)

#### Scenario: Known extension context (Bioschemas)

- **GIVEN** a remote Bioschemas context IRI appears only via `@import` from the allowlisted root context document
- **WHEN** the root `parser.allowed_context_url` is fetched and imports are cached
- **THEN** parse succeeds without requiring a second operator-configured URL for Bioschemas

#### Scenario: Unknown context when pinned

- **GIVEN** `parser.allowed_context_url` is set and a payload `@context` URL that does not equal it
- **WHEN** parse runs
- **THEN** the record fails closed at the parser (no mapping)

#### Scenario: Unset pin still resolves remote context

- **GIVEN** `parser.allowed_context_url` is unset and the payload `@context` is an absolute http(s) Schema.org IRI
- **WHEN** parse runs with a polite HTTP client
- **THEN** context resolution uses the shared loader and mapping may proceed on the resulting graph

#### Scenario: Relative @import rejected

- **GIVEN** a context document (payload or fetched root) contains a relative `@import`
- **WHEN** context resolution runs
- **THEN** resolution fails closed (relative imports are rejected)

#### Scenario: Parser allowlisted Schema.org context reaches mapping

- **GIVEN** a repository with `parser.allowed_context_url` set to the payload's Schema.org context IRI
- **WHEN** the payload parses to an `rdf_graph` and is passed to the Schema.org mapper
- **THEN** mapping is not rejected solely because the context IRI is absent from a hard-coded module allowlist

### Requirement: Support vocabulary extensions via declared extension namespaces

The system SHALL allow mappers to declare supported extension namespaces (beyond core Schema.org) that participate in
term aliasing and access without code changes to the shared RDF access layer.

#### Scenario: Mapper declares Bioschemas extension

- **GIVEN** a mapper configured with Bioschemas extension namespace
- **WHEN** the mapper processes a graph containing `bioschemas:Sample` entities
- **THEN** type checks and term accessors for "Sample" and "identifier" find the Bioschemas predicates

### Requirement: Investigation.identifier follows a documented, deterministic cascade

The system SHALL assign `Investigation.identifier` using the following precedence (highest first), and the chosen
identifier MUST be stable across harvests of the same logical dataset:

1. Harvest-source catalog identifier when supplied by discovery (e.g., MyCoRe Solr `id`) — only when the graph contains
   a single `schema:Dataset`
2. Sanitized discovered page URL when supplied by discovery — only when the graph contains a single `schema:Dataset`
3. Canonical HTTP(S) IRI from `schema:url` → `schema:sameAs` → subject `@id` (lexicographic minimum, casefold)
4. Canonical DOI from `schema:identifier` (including `schema:PropertyValue` with `propertyID` containing "doi") — only
   when no higher-precedence identifier exists

When a graph contains multiple `schema:Dataset` entities, steps 1–2 are skipped so each Investigation uses that
Dataset's own graph URI or DOI (steps 3–4).

The repository's `schema_org_general` mapper config SHALL accept `identifier_source` with the values `source_url`
(default) and `dataset_url`. With `source_url` the cascade above applies unchanged. With `dataset_url` steps 1–2 MUST be
skipped for every graph, so the identifier does not depend on the discovered URL; when steps 3–4 yield nothing the
record MUST fail with the existing "no stable identifier" error. Any other value MUST be rejected when the configuration
is loaded, naming the allowed values.

DOIs (including all extracted DOIs) MUST appear in `Publication` and/or `Investigation` Comments; they MUST NOT become
the primary `Investigation.identifier` when a harvest-source identifier (1 or 2) is available and used.

#### Scenario: Catalog identifier from discovery

- **GIVEN** a discovered record with catalog identifier "12345" and the graph contains a DOI "10.1234/example"
- **WHEN** the mapper assigns the identifier
- **THEN** `Investigation.identifier` = "12345"; the DOI appears in a Publication

#### Scenario: Discovered page URL only

- **GIVEN** a discovered record with page URL "https://repo.example.org/dataset/abc" (no catalog identifier), graph
  subject `@id` = "https://repo.example.org/dataset/abc#this"
- **WHEN** the mapper assigns the identifier
- **THEN** `Investigation.identifier` = sanitized "https://repo.example.org/dataset/abc"

#### Scenario: No discovery context, graph has URL and DOI

- **GIVEN** no discovery context, graph subject has `schema:url` "https://data.example.org/ds/1" and DOI "10.5678/ds1"
- **WHEN** the mapper assigns the identifier
- **THEN** `Investigation.identifier` = sanitized "https://data.example.org/ds/1"; DOI appears in Publication

#### Scenario: No discovery context, graph has only DOI

- **GIVEN** no discovery context, graph subject has only a DOI "10.9999/only-doi" in `schema:identifier`
- **WHEN** the mapper assigns the identifier
- **THEN** `Investigation.identifier` = "10.9999/only-doi" (DOI used as last resort)

#### Scenario: Two harvests of same logical dataset yield same identifier

- **GIVEN** the same logical dataset harvested twice with identical discovery catalog identifier
- **WHEN** both harvests are mapped
- **THEN** both produce identical `Investigation.identifier` values

#### Scenario: dataset_url ignores a landing-page URL from discovery

- **GIVEN** `identifier_source: dataset_url` and a record discovered at
  "https://doi.ipk-gatersleben.de:443/DOI/<uuid>/<uuid>/2" whose graph has `schema:url`
  "https://doi.org/10.5447/ipk/2011/0"
- **WHEN** the mapper assigns the identifier
- **THEN** `Investigation.identifier` = "doi_org_10_5447_ipk_2011_0"

#### Scenario: dataset_url is stable when the discovered URL changes

- **GIVEN** `identifier_source: dataset_url` and the same graph discovered under two different page URLs
- **WHEN** both are mapped
- **THEN** both produce the same `Investigation.identifier`

#### Scenario: dataset_url falls back through sameAs, @id and DOI

- **GIVEN** `identifier_source: dataset_url` and a graph without `schema:url`
- **WHEN** the mapper assigns the identifier
- **THEN** it is taken from `schema:sameAs`, else the subject `@id`, else the DOI, in that order; never from the
  discovered page URL

#### Scenario: dataset_url without URL or DOI fails

- **GIVEN** `identifier_source: dataset_url` and a graph with no HTTP(S) URL, `@id` or DOI
- **WHEN** the record is mapped
- **THEN** it fails with the "no stable identifier" error

#### Scenario: Default keeps today's identifier

- **GIVEN** a repository without `identifier_source` (or with `source_url`) and a discovered page URL
- **WHEN** the mapper assigns the identifier
- **THEN** `Investigation.identifier` = sanitized discovered page URL, as before

#### Scenario: Unknown identifier_source is rejected

- **GIVEN** a repository config with `identifier_source: doi`
- **WHEN** the configuration is loaded
- **THEN** validation fails and the message names `source_url` and `dataset_url`

#### Scenario: Multiple Datasets are unaffected by identifier_source

- **GIVEN** a graph with two `schema:Dataset` entities
- **WHEN** it is mapped with either `identifier_source` value
- **THEN** each Investigation identifier is the same as today (steps 3–4 for that Dataset)

### Requirement: Study Data Collection protocol uses keywords, not description

Dataset `schema:description` SHALL map only to `Investigation.Description` and `Study.Description` — it MUST NOT be
emitted as a Data Collection parameter. Keyword terms MUST be written as Investigation Comments per `keyword-comments`
(not as a Study Data Collection Keywords parameter). The Study MUST NOT gain a Data Collection protocol table solely to
carry keywords.

#### Scenario: Keywords create Data Collection protocol

- **GIVEN** a Dataset with `schema:keywords` "soil, moisture" and a non-empty `schema:description`
- **WHEN** the mapper builds the Study
- **THEN** no "Data Collection" table exists solely for Keywords, the description appears on Investigation/Study only,
  and Investigation Comments carry the keyword contract from `keyword-comments`

#### Scenario: Description alone does not create Data Collection

- **GIVEN** a Dataset with `schema:description` but no `schema:keywords`
- **WHEN** the mapper builds the Study
- **THEN** no "Data Collection" protocol table is created

### Requirement: Schema.org mapper MUST follow keyword-comments contract

`GeneralSchemaOrgMapper` MUST emit Investigation keyword Comments for `schema:keywords` literals according to
`keyword-comments` (aggregate + per-term; plain labels use `keyword [<label>]`). `docs/mappers/schemaorg.md` MUST match.

#### Scenario: Plain schema keywords become per-term Comments

- **WHEN** a Dataset has keywords `Soil` and `Water`
- **THEN** the Investigation MUST include `Keywords` aggregate and `keyword [Soil]` / `keyword [Water]` Comments

### Requirement: Handle schema:DataDownload distributions as comments

The system SHALL map each `schema:DataDownload` linked via `schema:distribution` on the Dataset that has a non-empty
`contentUrl` into distribution metadata comments (not additional Assay output columns). Multiple Measurement output
columns per row are not ARCtrl-compatible; the Assay Measurement table keeps a single landing-page `Output [URI]` and
records file access as comments.

For each eligible distribution the system SHALL:

1. Append an Investigation comment named `"Distribution"` with label `encodingFormat: contentUrl` when `encodingFormat`
   is present, otherwise just `contentUrl`.
2. Include the same labels in one Measurement table comment column named `"Distribution"`, joined with `"; "` when
   multiple distributions exist.

Entries without `contentUrl` MUST be skipped.

#### Scenario: Dataset with single DataDownload

- **GIVEN** a Dataset with `schema:distribution` → `schema:DataDownload` having `contentUrl`
  "https://repo.example.org/data/file.csv" and `encodingFormat` "text/csv"
- **WHEN** the mapper creates Investigation and Assay
- **THEN** Investigation has a `"Distribution"` comment `"text/csv: https://repo.example.org/data/file.csv"`
- **AND** the Measurement table has a `"Distribution"` comment column with that same label
- **AND** the Measurement `Output [URI]` remains the dataset landing-page URI (not the download `contentUrl`)

#### Scenario: Dataset with multiple DataDownload

- **GIVEN** a Dataset with two `schema:distribution` entries that both have `contentUrl` (e.g. CSV and JSON)
- **WHEN** the mapper creates Investigation and Assay
- **THEN** Investigation has one `"Distribution"` comment per entry
- **AND** the Measurement table has a single `"Distribution"` comment column whose cell joins both labels with `"; "`
- **AND** no extra Assay output columns are created for the downloads

#### Scenario: DataDownload without contentUrl is skipped

- **GIVEN** a `schema:DataDownload` under `schema:distribution` with `encodingFormat` but empty or missing `contentUrl`
- **WHEN** the mapper processes distributions
- **THEN** that entry is omitted from Investigation and Measurement `"Distribution"` comments

### Requirement: Title fallback cascade when schema:name is missing

The system SHALL resolve the `Investigation`/`Study`/`Assay` title using the following cascade, stopping at the first
non-empty (trimmed) value:

1. `schema:name`
2. `schema:headline`
3. The first non-empty `schema:alternativeHeadline` in casefold-alphabetical order — the same deterministic ordering
   used for other multi-value text fields. Document order MUST NOT be relied on: RDF assigns no order to repeated
   predicates (no `@list` is involved), so the order in which the source document listed the values does not survive
   into the graph. Reading raw graph objects yields rdflib store order, which is an implementation detail and has been
   observed to differ between running from source and running the shipped PyInstaller binary; the same record would then
   map to different titles in development and in production.
4. (`html_jsonld`-sourced Datasets only) An HTML page-title hint: the fetched page's `citation_title` meta content, else
   its `<title>` text

When step 2, 3, or 4 is used, the system MUST append an Investigation Comment named `"Title Source"` identifying which
fallback won, MUST log a WARNING-level message, and MUST attach a corresponding dataset warning message on the yielded
`HarvestedArc`. Neither the log message, the report warning message, nor any ARC field MAY contain an rdflib
parser-local blank-node label (the subject MUST be identified by its IRI when it has one, else by the resolved title).

The HTML title hint (step 4) MUST be computed lazily — it MUST NOT be computed for records whose title already resolved
at step 1, 2, or 3.

#### Scenario: schema:name present, no fallback used

- **GIVEN** a `schema:Dataset` with a non-empty `schema:name`
- **WHEN** the mapper processes the Dataset
- **THEN** the title is `schema:name`
- **AND** no `"Title Source"` Comment is added, no warning is logged, and the yielded `HarvestedArc` carries no
  title-fallback warning

#### Scenario: headline fallback

- **GIVEN** a `schema:Dataset` with empty/missing `schema:name` and a non-empty `schema:headline`
- **WHEN** the mapper processes the Dataset
- **THEN** the title is the `schema:headline` value
- **AND** an Investigation Comment `"Title Source"` = `"headline"` is added
- **AND** a WARNING is logged
- **AND** the yielded `HarvestedArc` carries a dataset warning describing the title fallback

#### Scenario: alternativeHeadline fallback is order-stable across environments

- **GIVEN** a `schema:Dataset` with no `schema:name`/`schema:headline` and `schema:alternativeHeadline`
  `["Zebra finch population study", "Alpha note about metadata"]` in that document order
- **WHEN** the mapper processes the Dataset
- **THEN** the title is `"Alpha note about metadata"` (the casefold-alphabetically first entry), not
  `"Zebra finch population study"` (the document-first entry)
- **AND** the same value is chosen whether the harvester runs from source or as the packaged binary
- **AND** the yielded `HarvestedArc` carries a dataset warning describing the title fallback

#### Scenario: HTML title hint fallback (html_jsonld sources only)

- **GIVEN** an `html_jsonld`-sourced `schema:Dataset` with no usable
  `schema:name`/`schema:headline`/`schema:alternativeHeadline`, and the fetched HTML page has
  `<meta name="citation_title" content="Citation Title From Page">`
- **WHEN** the mapper processes the Dataset
- **THEN** the title is `"Citation Title From Page"`
- **AND** an Investigation Comment `"Title Source"` = `"html_title"` is added
- **AND** the yielded `HarvestedArc` carries a dataset warning describing the title fallback

#### Scenario: HTML title hint is not computed when an earlier step resolves

- **GIVEN** an `html_jsonld`-sourced `schema:Dataset` with a non-empty `schema:name`
- **WHEN** the mapper processes the Dataset
- **THEN** the HTML title hint is never computed (no second HTML parse pass)

### Requirement: Fail closed on missing required fields

The system SHALL raise a mapping error (not invent fallbacks) when:

- A `schema:Dataset` has no usable title after the full title-fallback cascade (see "Title fallback cascade when
  schema:name is missing")
- A Person contact (creator/author/contributor) would have an empty given name
- The identifier cascade yields no usable identifier

#### Scenario: Dataset without any usable title

- **GIVEN** a `schema:Dataset` with no `schema:name`, `schema:headline`, or non-empty `schema:alternativeHeadline`, and
  no HTML title hint available (or a non-`html_jsonld` source)
- **WHEN** the mapper processes the Dataset
- **THEN** a mapping error is raised indicating the missing required field
- **AND** no `"Untitled"` placeholder title is invented

#### Scenario: Person contact without given name

- **GIVEN** a `schema:creator` that is a `schema:Person` with only `schema:familyName` "Müller"
- **WHEN** the mapper processes the contact
- **THEN** a mapping error is raised indicating the missing given name

### Requirement: Deterministic ordering of multi-value fields

The system SHALL produce deterministic (harvest-stable) ordering for all multi-value fields: keywords (trim/dedup/sort
casefold), contacts (sort by family, given, display, then stable node key), publications (DOI order), DOIs (casefold
lexicographic minimum is canonical). When a graph yields multiple `schema:Dataset` subjects, the mapper SHALL emit
Investigation outputs via `StableGraph.subjects_of_types` (deterministic subject order), independent of RDF triple
insertion order.

#### Scenario: Keywords with mixed case and duplicates

- **GIVEN** a Dataset with `schema:keywords` ["Agriculture", "agriculture", "Soil", "soil"]
- **WHEN** the mapper extracts keywords
- **THEN** the Investigation comment "Keywords" contains "Agriculture, Soil" (deduped, casefold-sorted, original casing
  of first occurrence preserved)

#### Scenario: Contacts from unordered RDF

- **GIVEN** two harvests of the same graph where `schema:creator` order differs
- **WHEN** both are mapped
- **THEN** the Investigation Contacts list has identical order in both harvests

#### Scenario: Multi-Dataset yield order is insertion-independent

- **GIVEN** two graphs with the same two `schema:Dataset` subjects inserted in opposite order
- **WHEN** both are mapped
- **THEN** the sequence of Investigation identifiers is identical across both harvests

### Requirement: Serialize the resulting ARC as valid RO-Crate JSON-LD

The system SHALL serialize the resulting ARC as valid RO-Crate JSON-LD.

#### Scenario: Successful mapping

- **GIVEN** a valid Dataset graph with all required fields
- **WHEN** mapping completes
- **THEN** the output is valid RO-Crate JSON-LD; `studies` = 1; `assays` = 1

### Requirement: Implement mapping in a dedicated Schema.org mapper

The system SHALL implement mapping in a dedicated mapper distinct from Regal or INSPIRE mappers.

#### Scenario: Mapper selection by payload type

- **GIVEN** a repository configuration for Schema.org payload
- **WHEN** the plugin constructs the mapper
- **THEN** the returned mapper is the Schema.org mapper implementation

### Requirement: The ARC licence MUST come from schema:license

`GeneralSchemaOrgMapper` MUST set `ARC.License` from `schema:license` via `middleware.payload.arc_license`: a
CreativeWork node with `url` gives `name (url)` (or the URL when it has no name); otherwise the URL or text value is the
licence content. The licence MUST keep ARCtrl's default `LICENSE` path; the URL MUST NOT be the licence path or RO-Crate
`@id`. Empty values and the repository's configured placeholders (`mapper.placeholders`: `values`, and unrendered
templates such as `$licenseURL` when `unrendered_templates` is set) MUST NOT become a licence; without a licence the
ARCtrl default "ALL RIGHTS RESERVED BY THE AUTHORS" stays. The mapper MUST NOT dual-write that licence as Investigation
`Comment("License")`, Assay `Comment [License]`, a Study/Assay Parameter `License`, or any other annotation-table
licence field (#571, parent #672). Placeholder values MUST NOT become the `Language`, `Version` or `URL` Investigation
Comments. `RegalMapper` MUST apply the same placeholders to its ARC licence. Without configured placeholders, every
non-empty value MUST be kept.

#### Scenario: URL licence

- **WHEN** a Dataset has `schema:license <https://creativecommons.org/licenses/by/4.0/>`
- **THEN** the RO-Crate licence node text MUST be `https://creativecommons.org/licenses/by/4.0/`
- **AND** the ARC MUST NOT include Investigation `Comment("License")` or Assay `Comment [License]` for that value

#### Scenario: Placeholder licence

- **WHEN** the repository sets `mapper.placeholders.unrendered_templates: true`
- **AND** a Dataset has `schema:license "$licenseURL"`
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"
- **AND** the ARC MUST NOT contain `$licenseURL`

#### Scenario: Per-RDI placeholder

- **WHEN** the repository's `mapper.placeholders.values` is ["Lizenz folgt"] and a Dataset has
  `schema:license "Lizenz folgt"` and `schema:version "None"`
- **THEN** the ARC MUST NOT contain "Lizenz folgt" and MUST keep the `Version` Comment "None"

### Requirement: Person contacts MUST keep their ORCID

`GeneralSchemaOrgMapper` MUST set `Person.ORCID` (bare iD, via `middleware.payload.person_contacts.orcid_id`) from the
Person `@id` when it is an orcid.org URL, else from `schema:identifier`: an ORCID string or URL, or a `PropertyValue`
whose `value` is an orcid.org URL or whose `propertyID` names ORCID. Contacts MUST be added via `add_contact`, so a
repeated ORCID adds its role to the existing contact. When a `creator` without ORCID and an `author` with ORCID match by
name, the merged contact MUST keep the ORCID.

#### Scenario: e!DAL author with ORCID

- **WHEN** an `author` has `@id` `https://orcid.org/0000-0003-4387-4923` and an `identifier` PropertyValue (`propertyID`
  `orcid`)
- **THEN** the contact's `Person.ORCID` MUST be `0000-0003-4387-4923` and its RO-Crate `@id`
  `http://orcid.org/0000-0003-4387-4923`

#### Scenario: Non-ORCID identifiers

- **WHEN** a Person has a non-orcid.org `@id` or a bare iD-shaped value under another `propertyID`
- **THEN** `Person.ORCID` MUST stay empty

#### Scenario: Creator and author merge keeps ORCID

- **WHEN** the same person is a `creator` without ORCID and an `author` with ORCID
- **THEN** there MUST be one contact, and it MUST carry the ORCID

### Requirement: One contact per person across creator, author and contributor

`GeneralSchemaOrgMapper` MUST add every `creator`, `author` and `contributor` Person via
`add_contact(..., match_name=True)`. A Person that has the same ORCID as an existing contact, or else the same given and
family name (case-insensitive) while not both carry different ORCIDs, MUST add its role to that contact instead of
creating another.

#### Scenario: e!DAL author array repeats contributors

- **WHEN** a Dataset has 5 `creator`s, 8 `author`s (the 5 creators plus 3 contributors) and the 3 `contributor`s
- **THEN** the Investigation MUST have 8 contacts: the 5 creators with role author and the 3 contributors with roles
  author and contributor

#### Scenario: Contributor only

- **WHEN** a Person is only a `contributor`
- **THEN** its contact MUST have only the role contributor

#### Scenario: Same name, different ORCIDs

- **WHEN** two Persons share given and family name but have different ORCIDs
- **THEN** they MUST stay two contacts

### Requirement: Dates MUST be ISO 8601

`GeneralSchemaOrgMapper` MUST pass `datePublished`, `dateModified` and `dateCreated` through
`middleware.payload.iso_dates.iso_date` before writing them to an Investigation or Study date. ISO 8601 dates and
date-times MUST pass unchanged. Java `Date.toString()` values with an unambiguous zone abbreviation MUST become an ISO
date-time with that zone's offset, keeping the local day, MUST log a warning, and MUST attach a corresponding dataset
warning on the yielded `HarvestedArc`. Other values MUST NOT be written as a date: they MUST log a warning, be kept as
the Investigation Comment `Unparsed <term>`, and MUST attach a corresponding dataset warning on the yielded
`HarvestedArc`. Investigation and Study `PublicReleaseDate` (RO-Crate `datePublished`) is the first of `datePublished`,
`dateModified`, `dateCreated` that is a date. `SubmissionDate` (RO-Crate `dateCreated`) is `dateCreated` only.

#### Scenario: e!DAL Java date

- **WHEN** `datePublished` is `Sat Jan 01 00:00:00 CET 2011`
- **THEN** Investigation and Study `PublicReleaseDate` MUST be `2011-01-01T00:00:00+01:00`, `SubmissionDate` MUST be
  empty and the RO-Crate root MUST NOT have `dateCreated` (not even an empty string)
- **AND** the yielded `HarvestedArc` carries a dataset warning about the date normalisation

#### Scenario: ISO year

- **WHEN** `datePublished` is `2011`
- **THEN** `PublicReleaseDate` MUST be `2011` and no warning is logged
- **AND** the yielded `HarvestedArc` carries no date warning for that term

#### Scenario: Not a date

- **WHEN** `datePublished` is `sometime in 2011` and there is no other date
- **THEN** `PublicReleaseDate` MUST be empty and the Comment `Unparsed datePublished` MUST hold `sometime in 2011`
- **AND** the yielded `HarvestedArc` carries a dataset warning about the unparsed date

#### Scenario: Creation and publication dates

- **WHEN** `datePublished` is `2011-01-01` and `dateCreated` is `2010-06-30`
- **THEN** the RO-Crate root `datePublished` MUST be `2011-01-01` and `dateCreated` MUST be `2010-06-30`, also after the
  API reads the RO-Crate and writes it with `ARC.Write`

#### Scenario: No publication date

- **WHEN** there is no `datePublished`, `dateModified` is `2014` and `dateCreated` is `2010`
- **THEN** `PublicReleaseDate` MUST be `2014`

### Requirement: Person affiliation MUST fall back to a flat address

`GeneralSchemaOrgMapper` MUST set `Person.Affiliation` from `schema:affiliation` (Organization `name` or string). When
there is no affiliation and `schema:address` is a plain string, the affiliation MUST be its first non-empty
comma-separated segment, and `Person.Address` MUST keep the full string. A plain-string address made only of commas and
whitespace MUST be absent. A `PostalAddress` MUST be flattened as
`streetAddress, postalCode, addressLocality, addressRegion, addressCountry` (missing parts skipped). A `PostalAddress`
MUST NOT give an affiliation unless the repository's `schema_org_general` mapper setting
`affiliation_from_street_address` is `true` (default `false`); then, when there is no affiliation, the affiliation MUST
be the first non-empty comma-separated segment of `streetAddress`, and `Person.Address` MUST be unchanged.

#### Scenario: e!DAL flat address

- **WHEN** a Person has no affiliation and the address "Leibniz Institute of Plant Genetics and Crop Plant Research
  (IPK), Seeland OT Gatersleben, Corrensstraße 3, D-06466, Germany"
- **THEN** the affiliation MUST be "Leibniz Institute of Plant Genetics and Crop Plant Research (IPK)" and the address
  MUST be the full string

#### Scenario: Explicit affiliation

- **WHEN** a Person has an affiliation Organization named "Thünen Institute" and a flat address
- **THEN** the affiliation MUST be "Thünen Institute"

#### Scenario: Empty flat address

- **WHEN** a Person's address is `" ,  , "`
- **THEN** the Person MUST have neither an address nor an affiliation

#### Scenario: e!DAL structured street address with the setting on

- **WHEN** `affiliation_from_street_address` is `true` and a Person has no affiliation and a `PostalAddress` with
  `streetAddress` "Leibniz Institute of Plant Genetics and Crop Plant Research (IPK), Seeland OT Gatersleben,
  Corrensstraße 3", `postalCode` "06466" and `addressCountry` "Germany"
- **THEN** the affiliation MUST be "Leibniz Institute of Plant Genetics and Crop Plant Research (IPK)" and the address
  MUST be "Leibniz Institute of Plant Genetics and Crop Plant Research (IPK), Seeland OT Gatersleben, Corrensstraße 3,
  06466, Germany"

#### Scenario: Structured address with the setting off

- **WHEN** `affiliation_from_street_address` is not set and a Person has no affiliation and a `PostalAddress` with
  `streetAddress` "Corrensstraße 3"
- **THEN** the Person MUST have no affiliation

#### Scenario: Explicit affiliation wins over the street address

- **WHEN** `affiliation_from_street_address` is `true` and a Person has an affiliation Organization named "Thünen
  Institute" and a `PostalAddress` with a `streetAddress`
- **THEN** the affiliation MUST be "Thünen Institute"

#### Scenario: Empty street address with the setting on

- **WHEN** `affiliation_from_street_address` is `true` and a Person has no affiliation and a `PostalAddress` whose
  `streetAddress` is missing or `" ,  , "`
- **THEN** the Person MUST have no affiliation

### Requirement: Source dateModified MUST reach the RO-Crate root

`GeneralSchemaOrgMapper` MUST add the Investigation Comment `dateModified` (ARCtrl writes it as the RO-Crate root
`dateModified`) from `schema:dateModified`, normalised by `middleware.payload.iso_dates.iso_date`. A value that is not a
date MUST NOT produce the Comment. The harvest time MUST NOT be used.

#### Scenario: Dataset with dateModified

- **WHEN** a Dataset has `dateModified` "2019-03-04"
- **THEN** the RO-Crate root `dateModified` MUST be "2019-03-04"

#### Scenario: No dateModified

- **WHEN** a Dataset has no `dateModified`
- **THEN** the RO-Crate root MUST NOT have `dateModified`

### Requirement: A bare-DOI @id MUST give the dataset DOI

The `html_jsonld` and `jsonld` parsers MUST turn every JSON-LD `@id` that is a bare DOI (`10.<registrant>/<suffix>`)
into `https://doi.org/<doi>` before parsing, so it is never resolved against the working directory.
`GeneralSchemaOrgMapper` MUST then use that DOI as the dataset DOI (Publication DOI) when `schema:identifier` has none.
The Investigation identifier MUST NOT change.

#### Scenario: e!DAL landing page

- **WHEN** the page `https://doi.org/10.5447/ipk/2011/0` has a Dataset with `"@id": "10.5447/ipk/2011/0"` and no
  `schema:identifier`
- **THEN** the RO-Crate MUST have a `PropertyValue` named `DOI` with value `10.5447/ipk/2011/0`, and the Investigation
  identifier MUST stay `doi_org_10_5447_ipk_2011_0`

### Requirement: Data Processing protocol MUST NOT invent input or output entities

The schema.org mapper's Study "Data Processing" protocol table MUST NOT contain `Input` or `Output` columns whose values
are not present in the source record. Its parameter columns MUST still be emitted. The Assay annotation table's
`Output [URI]` column is not affected by this requirement.

#### Scenario: No fabricated entities

- **WHEN** a schema.org Dataset with a publisher is mapped to an ARC
- **THEN** the RO-Crate `@graph` contains no `Raw Data` or `Published Dataset` File entities

#### Scenario: Protocol parameters are kept

- **WHEN** the same record is mapped
- **THEN** the Data Processing protocol still carries the Processing Description parameter

#### Scenario: Assay output unchanged

- **WHEN** any record is mapped
- **THEN** the Assay annotation table's `Output [URI]` column has the same value as before this change

### Requirement: The Investigation MUST carry the dataset landing page as a Landing Page comment

`GeneralSchemaOrgMapper` MUST add the Investigation comment `Landing Page` with the `schema:url` value, so that
consumers of the ARC can read the landing page under the same key for every RDI. The configured placeholders
(`mapper.placeholders`) apply as for the `URL` comment: an empty or placeholder value MUST NOT produce the comment. The
existing `URL` comment is kept with the same value until the basic-layout export no longer needs it.

#### Scenario: Landing page present

- **WHEN** a Dataset has `schema:url <https://repo.example.org/dataset/abc>`
- **THEN** the Investigation has the comment `Landing Page` = `https://repo.example.org/dataset/abc`
- **AND** the comment `URL` has the same value

#### Scenario: No landing page

- **WHEN** a Dataset has no `schema:url`, or its value matches a configured placeholder
- **THEN** the Investigation has no `Landing Page` comment

### Requirement: Assay table MUST NOT invent an input source

The schema.org Assay `Measurement` table MUST NOT contain an `Input [Source Name]` column, because no source field names
the material the dataset was produced from. `Output [URI]` and the Assay comments are not affected.

#### Scenario: Record mapped without an invented input

- **GIVEN** a schema.org `Dataset` with `url` `https://example.org/ds/1`
- **WHEN** it is mapped
- **THEN** the Assay table has no `Input [Source Name]` column, the RO-Crate `@graph` has no `#Source_Dataset_Source`
  entity, and `Output [URI]` is `https://example.org/ds/1`

### Requirement: Data Collection table MUST NOT invent a source or sample

The schema.org Study `Data Collection` table MUST NOT contain an `Input [Source Name]` or an `Output [Sample Name]`
column, because no source field names the material studied or the sample produced. The `Keywords` parameter MUST be
unchanged, and the table MUST still be omitted when the record has no value for any of them.

#### Scenario: Record with keywords mapped without invented samples

- **GIVEN** a schema.org record with keywords
- **WHEN** it is mapped
- **THEN** the `Data Collection` table has no `Input [Source Name]` or `Output [Sample Name]` column, the RO-Crate
  `@graph` has no `#Source_Research_Subject` or `#Sample_` entity, and the `Keywords` parameter keeps its values

#### Scenario: Record without those fields has no Data Collection table

- **GIVEN** a schema.org record with no keywords
- **WHEN** it is mapped
- **THEN** the Study has no `Data Collection` table

### Requirement: Assay Output URI MUST NOT be empty

The schema.org Assay `Measurement` table MUST have an `Output [URI]` column only when a URL is known for the record, and
MUST NOT write an empty `Output [URI]` value. When the table would then have no columns, the Assay MUST NOT have an
annotation table.

#### Scenario: Record without a URL

- **GIVEN** a schema.org Dataset with no `url`, `sameAs`, http(s) `@id`, DOI or source URL
- **WHEN** it is mapped
- **THEN** the Assay table has no `Output [URI]` column and the RO-Crate `@graph` has no `URI` entity with an empty
  value

#### Scenario: Record with a URL

- **GIVEN** a schema.org Dataset with `url` `https://example.org/ds/1`
- **WHEN** it is mapped
- **THEN** `Output [URI]` is `https://example.org/ds/1`, unchanged

#### Scenario: Record without a URL and without comments

- **GIVEN** a schema.org Dataset with no `url`, `sameAs`, http(s) `@id`, DOI or source URL, and no field that yields an
  Assay comment
- **WHEN** it is mapped
- **THEN** the Assay has no annotation table

#### Scenario: Record without a URL but with comments

- **GIVEN** a schema.org Dataset with no `url`, `sameAs`, http(s) `@id`, DOI or source URL, with a publisher
- **WHEN** it is mapped
- **THEN** the Assay table has one row with only the comment columns

#### Scenario: Licence alone does not create an Assay comment table

- **GIVEN** a schema.org Dataset with no `url`, `sameAs`, http(s) `@id`, DOI or source URL, with a licence and no other
  Assay comment fields
- **WHEN** it is mapped
- **THEN** the Assay has no annotation table
- **AND** the RO-Crate licence node still carries the licence text
