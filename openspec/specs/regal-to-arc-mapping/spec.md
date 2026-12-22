# Regal-to-ARC Mapping

## Purpose

Transforms a Regal `ResearchData` RDF graph (from inline `/find` JSON-LD) into ARC investigation components (ISA).

**Authoritative Mapping Source:** [docs/mappers/regal.md](../../../docs/mappers/regal.md) defines the conceptual mapping
rules. This spec captures the implementation contract.

**Skill Reference:** Agents must load `.agents/skills/arctrl/SKILL.md` when writing or modifying code that constructs
`ArcInvestigation`, `ArcStudy`, or `ArcAssay` objects.

## Requirements

### Requirement: Authoritative Regal mapping document path

The Regal→ARC field tables and conceptual mapping rules SHALL live in
[`docs/mappers/regal.md`](../../../docs/mappers/regal.md). This spec remains the implementation contract and MUST NOT
restate those field tables. Implementations SHALL honour the mapping document linked here.

#### Scenario: Spec points at central Regal mapping doc

- **WHEN** a contributor needs Regal source→ARC field placement rules
- **THEN** they use `docs/mappers/regal.md` as the authoritative mapping source for this domain

### Requirement: Map each Regal ResearchData graph to exactly one ArcInvestigation with…

The system SHALL map each Regal `ResearchData` graph to exactly one `ArcInvestigation` with title, description,
contacts, publications, and comments as defined in the authoritative mapping source.

#### Scenario: Satisfies — Map each Regal ResearchData graph to exactly one ArcInvestigation with…

- **WHEN** the conditions described by this requirement apply
- **THEN** Map each Regal `ResearchData` graph to exactly one `ArcInvestigation` with title, description, contacts,
  publications, and comments as defined in the authoritative mapping source

### Requirement: Create one ArcStudy per record containing a Data Collection protocol…

The system SHALL create one `ArcStudy` per record containing a Data Collection protocol (when applicable) and a Data
Processing protocol.

#### Scenario: Satisfies — Create one ArcStudy per record containing a Data Collection protocol…

- **WHEN** the conditions described by this requirement apply
- **THEN** Create one `ArcStudy` per record containing a Data Collection protocol (when applicable) and a Data
  Processing protocol

### Requirement: Create a Spatial Sampling protocol on the Study only when…

The system SHALL create a Spatial Sampling protocol on the Study only when `recordingCoordinates` and/or
`recordingLocation` are present.

#### Scenario: Satisfies — Create a Spatial Sampling protocol on the Study only when…

- **WHEN** the conditions described by this requirement apply
- **THEN** Create a Spatial Sampling protocol on the Study only when `recordingCoordinates` and/or `recordingLocation`
  are present

### Requirement: Create one ArcAssay per record with a single-row annotation table…

The system SHALL create one `ArcAssay` per record with a single-row annotation table (`Output [URI]`,
license/language/`hasPart` comments as specified).

#### Scenario: Satisfies — Create one ArcAssay per record with a single-row annotation table…

- **WHEN** the conditions described by this requirement apply
- **THEN** Create one `ArcAssay` per record with a single-row annotation table (`Output [URI]`,
  license/language/`hasPart` comments as specified)

### Requirement: Serialize the resulting ARC via arc.ToROCrateJsonString() and return the JSON…

The system SHALL serialize the resulting ARC via `arc.ToROCrateJsonString()` and return the JSON string.

#### Scenario: Satisfies — Serialize the resulting ARC via arc.ToROCrateJsonString() and return the JSON…

- **WHEN** the conditions described by this requirement apply
- **THEN** Serialize the resulting ARC via `arc.ToROCrateJsonString()` and return the JSON string

### Requirement: Reject (mapping error) graphs that are not Regal ResearchData or…

The system SHALL reject (mapping error) graphs that are not Regal ResearchData or that have neither a usable `@id` nor a
`doi`. An IRI `@id` outside the known Regal forms counts as a usable `@id` (see "A Regal `@id` outside the known Regal
forms MUST be used raw"); a blank-node subject, or a subject equal to `resource_base_url`, does not.

#### Scenario: Satisfies — Reject (mapping error) graphs that are not Regal ResearchData or…

- **WHEN** the conditions described by this requirement apply
- **THEN** Reject (mapping error) graphs that are not Regal ResearchData or that have neither a usable `@id` nor a `doi`

### Requirement: Implement mapping in a dedicated Regal mapper registered under the…

The system SHALL implement mapping in a dedicated Regal mapper registered under the Regal `payload_type`; do not reuse
`GeneralSchemaOrgMapper`.

#### Scenario: Satisfies — Implement mapping in a dedicated Regal mapper registered under the…

- **WHEN** the conditions described by this requirement apply
- **THEN** Implement mapping in a dedicated Regal mapper registered under the Regal `payload_type`; do not reuse
  `GeneralSchemaOrgMapper`

### Requirement: Edge case — missing title, empty hasPart, duplicate funding

The system SHALL handle these edge cases: when `dcterms:title` is missing, use `skos:prefLabel` if present; otherwise
fail closed (no `HarvestedArc`, no `"Untitled"` placeholder). Empty `hasPart` → omit Online Resource comment columns.
Duplicate funder information in flat and `joinedFunding` fields → prefer `joinedFunding`. Person/`prefLabel` given-name
rules are defined in the given-name requirement (not here).

#### Scenario: Missing title falls back to prefLabel

- **WHEN** a ResearchData record has no usable `dcterms:title` but has a non-empty `skos:prefLabel`
- **THEN** the Investigation title is that `skos:prefLabel`

#### Scenario: Missing title and prefLabel fails closed

- **WHEN** a ResearchData record has neither a usable `dcterms:title` nor `skos:prefLabel`
- **THEN** mapping MUST fail closed with a mapping error and MUST NOT invent an `"Untitled"` title

#### Scenario: Empty hasPart omits Online Resource columns

- **WHEN** `dcterms:hasPart` is absent or empty
- **THEN** Online Resource comment columns are omitted from the Assay annotation table

#### Scenario: joinedFunding wins over flat funder duplicates

- **WHEN** the same funder information appears in flat funding fields and `joinedFunding`
- **THEN** the mapper prefers `joinedFunding`

### Requirement: Regal Person contacts MUST satisfy given-name rules

`RegalMapper` MUST apply the `person-contact-given-name` rules to contacts derived from `dcterms:creator` /
`dcterms:contributor` (literal or labelled nodes). A `skos:prefLabel` without `", "` that yields an empty given name
MUST NOT produce a Person contact with empty first name; such a contact MUST cause fail-closed mapping failure for that
record unless the node is treated as an organization and represented via Comment / Affiliation instead of Person.

Authoritative field tables remain in [docs/mappers/regal.md](../../../docs/mappers/regal.md); this requirement overrides
any reading that allows empty FirstName on contacts.

#### Scenario: Comma-split prefLabel with given name succeeds

- **WHEN** a creator node has `prefLabel` `Fuerst, Julia`
- **THEN** the mapper MUST emit a Person with LastName `Fuerst` and FirstName `Julia`

#### Scenario: Org-style prefLabel without given name is not an empty-given Person

- **WHEN** a creator or contributor node has a `prefLabel` with no `", "` separator (entire label would become LastName
  with empty FirstName), and the node represents an organization/institution rather than a parseable person
- **THEN** the mapper MUST NOT append a Person with empty FirstName; it MUST either represent the agent via
  Investigation comment / Affiliation or fail closed per `person-contact-given-name`

#### Scenario: Person-like label without given name fails closed

- **WHEN** a creator would map to a Person with empty FirstName and is not represented as an organization
  comment/affiliation instead
- **THEN** `map_graph` MUST raise a mapping error and MUST NOT return a HarvestedArc

### Requirement: RegalMapper MUST use ResourceView for ARC-bound RDF field access

`RegalMapper` MUST obtain ResearchData field values used for ARC text (titles, descriptions, dates, contacts' RDF
properties, funding strings, keywords, licenses, labelled resources, opaque Investigation Comment text, and analogous
Study/Assay protocol parameters) via the StableGraph / ResourceView access layer supplied to `_map_graph`. It MUST wrap
the graph with a Regal label policy that includes `skos:prefLabel` for labelled-node resolution. It MUST NOT use
`graph.value` for ARC-bound string fields, MUST NOT persist `str(BNode)` into ARC text, and MUST NOT keep parallel
private copies of shared literal/resource / BNode-safe string helpers once ResourceView provides them. Regal-specific
ARC policy — PUBLISSO `Family, Given` splitting, `joinedFunding` preference over flat funding fields, resource base URL
/ compact Regal id handling, opaque known-predicate filtering, and Investigation identifier cascade — MUST remain in the
mapper. Authoritative field placement remains [`docs/mappers/regal.md`](../../../docs/mappers/regal.md).

#### Scenario: Title and description come from ResourceView accessors

- **WHEN** a Regal ResearchData graph is mapped after the ResourceView migration
- **THEN** Investigation title and description strings in the HarvestedArc MUST match ResourceView text / multi-literal
  policy and MUST NOT depend on raw `graph.value` selection for those fields

#### Scenario: Private string helpers are gone

- **WHEN** the Regal mapper implementation is reviewed after this change
- **THEN** it MUST NOT define private `_str` / `_strs` / `_term_text` / `_labelled_nodes` (or equivalent duplicate
  BNode-stringifying helpers) for ARC field extraction

#### Scenario: Existing Regal BNode and opaque stability tests remain green

- **WHEN** the existing Regal unit tests for funding BNode omission, opaque unlabelled blank-node skip, and double-map
  funding/comment stability run
- **THEN** they MUST pass without weakening blank-node or order invariants

### Requirement: Regal multi-value and contact order MUST be harvest-stable

When multiple RDF objects contribute to hash-relevant ARC content (Investigation Contacts from `dcterms:creator` /
`dcterms:contributor`, multi-value string fields joined into Comments or protocol parameters, labelled keyword /
institution lists, and opaque Investigation Comments for unknown predicates), `RegalMapper` MUST emit a deterministic
order that does not depend on rdflib iteration order or parser-local blank-node labels. `contributorOrder` is not used
for Contact sorting (see the contributorOrder requirement).

#### Scenario: Creator blank-node order permutation yields same Contacts

- **WHEN** the same logical Regal ResearchData payload with multiple blank-node creators is mapped twice with permuted
  RDF object order / freshly allocated blank-node identities
- **THEN** both mappings MUST produce the same ordered Investigation Contact names (and MUST NOT embed rdflib blank-node
  labels)

#### Scenario: Opaque unknown predicates are order-stable

- **WHEN** a Regal ResearchData subject has multiple unknown predicates with Literal or labelled objects and the triples
  are presented in different orders across two parses
- **THEN** both mappings MUST produce the same set and relative order of opaque Investigation Comment names and texts
  for those predicates

### Requirement: Regal opaque Comments MUST NOT embed rdflib blank-node labels

When mapping Regal `ResearchData` to ARC Investigation Comments from predicates that are not otherwise handled, the
mapper MUST NOT persist rdflib blank-node labels (`N` plus 32 hex digits, or `_:…`) as Comment text or Comment identity.
For a non-Literal object: if the node is a blank node and has no `skos:prefLabel`, the Comment MUST be omitted;
Literals, `http(s)`/`URIRef` objects, and nodes with `skos:prefLabel` MAY still become Comments. The same blank-node
rule MUST apply to analogous Regal label helpers that currently fall back to stringifying an object node (including
OAI/catalog/funding label paths that use `prefLabel or str(obj)`).

#### Scenario: Opaque unknown predicate with unlabelled blank node is skipped

- **WHEN** a Regal ResearchData subject has an unknown predicate whose object is a blank node without `skos:prefLabel`
- **THEN** mapping MUST NOT append an Investigation Comment for that predicate/object, and the resulting ARC JSON MUST
  NOT contain Comment text matching an rdflib blank-node label

#### Scenario: Opaque blank node with prefLabel remains

- **WHEN** a Regal ResearchData subject has an unknown predicate whose object is a blank node with `skos:prefLabel`
  `"Stable Label"`
- **THEN** mapping MUST append an Investigation Comment whose text is `Stable Label`

#### Scenario: Opaque Literal and URIRef remain

- **WHEN** a Regal ResearchData subject has an unknown predicate whose object is a Literal or a URIRef
- **THEN** mapping MUST append an Investigation Comment using the literal value or the URI string

### Requirement: Regal mapper string helpers MUST NOT persist rdflib blank-node labels

`RegalMapper` string extraction used for ARC fields (including Funding Program, Project ID, Funder, and any other values
obtained via StableGraph / ResourceView text accessors) MUST NOT return or embed rdflib blank-node labels (`N` plus 32
hex digits, or `_:…`). For each RDF object:

- Literal → use the literal text;
- URIRef → use the IRI string;
- blank node → use `skos:prefLabel` when present; otherwise omit that object.

Unlabelled blank nodes MUST be skipped rather than stringified. Authoritative field placement for funding remains
[`docs/mappers/regal.md`](../../../docs/mappers/regal.md) §6. Private Regal-only duplicates of this policy MUST NOT
remain after the ResourceView migration.

#### Scenario: Flat fundingProgram blank node without prefLabel is omitted

- **WHEN** a Regal ResearchData graph has `regal:fundingProgram` pointing at a blank node without `skos:prefLabel` (and
  no `joinedFunding` that supplies a stable program)
- **THEN** the mapped ARC MUST NOT contain a Funding Program value matching an rdflib blank-node label, and MUST NOT
  invent a program string from `str(BNode)`

#### Scenario: Flat fundingProgram blank node with prefLabel is kept

- **WHEN** a Regal ResearchData graph has `regal:fundingProgram` pointing at a blank node with `skos:prefLabel`
  `"NFDI Consortium"`
- **THEN** the mapped ARC MUST include Funding Program text `NFDI Consortium`

#### Scenario: Joined fundingProgramJoined blank node without prefLabel is omitted

- **WHEN** `joinedFunding` is present and `fundingProgramJoined` (or `projectIdJoined`) resolves to a blank node without
  `skos:prefLabel`
- **THEN** that program/project value MUST be omitted from Data Processing parameters and MUST NOT appear as an rdflib
  blank-node label in the ARC JSON

#### Scenario: Two mappings with fresh blank-node ids yield stable funding fields

- **WHEN** the same logical Regal funding payload (blank-node objects for program/project, with or without prefLabels as
  in the fixture) is mapped twice with freshly allocated blank-node identities
- **THEN** both mappings MUST produce the same Funding Program / Project ID / Funder string values (no harvest-unstable
  `N…` labels)

### Requirement: Regal contributorOrder MUST NOT become an Investigation Comment

The predicates `http://purl.org/lobid/lv#contributorOrder` (`lv:contributorOrder`, what the Publisso context declares,
as `@list`) and `http://hbz-nrw.de/regal#contributorOrder` (`regal:contributorOrder`) MUST be treated as known mapping
metadata and MUST NOT be emitted as an opaque Investigation Comment, whether the value is a literal, an `rdf:List` or a
blank node. `contributorOrder` MUST NOT be used to sort Contacts: in Publisso data it repeats the creator (then
contributor) `@list` order, which Contacts already keep.

#### Scenario: lv:contributorOrder pipe-string does not create a Comment

- **WHEN** a Regal ResearchData graph has `lv:contributorOrder` with a pipe-separated literal of agent IRIs, either
  directly or as the member of a JSON-LD `@list` (real `/find` record `frl:6420709`)
- **THEN** the mapped ARC MUST NOT contain an Investigation Comment named `contributorOrder` or the pipe-string

#### Scenario: contributorOrder blank node does not create a Comment

- **WHEN** a Regal ResearchData graph includes `regal:contributorOrder` pointing at a blank node without
  `skos:prefLabel`
- **THEN** the mapped ARC MUST NOT contain an Investigation Comment named `contributorOrder`, and Comment text / `@id`
  values MUST NOT match an rdflib blank-node label

#### Scenario: Two harvests of the same logical payload yield the same Comment set for contributorOrder

- **WHEN** the same Regal ResearchData payload (including `contributorOrder` blank nodes) is mapped twice with freshly
  allocated blank-node identities
- **THEN** both mappings MUST produce the same set of Investigation Comment names and texts with respect to
  `contributorOrder` (no harvest-unstable `contributorOrder` Comment)

### Requirement: Regal contacts MUST resolve rdf:List creator and contributor values in list order

The Publisso/Regal JSON-LD context declares `creator` and `contributor` with `"@container": "@list"`, so a parsed record
has one `dcterms:creator` / `dcterms:contributor` triple whose object is an `rdf:List` head. `RegalMapper` MUST map
every list member through the same contact path as a directly attached value (literal → label; resource →
`skos:prefLabel` "Family, Given", `Person.ORCID` for `orcid.org` IRIs, organization labels → Comment), and MUST keep
list order (source author order). Directly attached values (no list) keep their StableGraph order. A list head MUST NOT
be treated as an agent itself. A creator or contributor resource without `skos:prefLabel` MUST be skipped with a logged
warning (never silently, never with a blank-node label in the message or ARC) and MUST attach a corresponding dataset
warning on the yielded `HarvestedArc` when mapping still succeeds.

#### Scenario: Real Publisso creator list keeps order and ORCIDs

- **WHEN** the `/find` record `frl:6420709` (six creators as JSON-LD `@list`, four with ORCID `@id`) is mapped
- **THEN** the Investigation MUST have six author Contacts in source order (Janke, Willink, Hempel, Amon B., Römer, Amon
  T.) and `Person.ORCID` only on the four ORCID creators

#### Scenario: Contributor list with an organization label

- **WHEN** a `dcterms:contributor` list contains a person (`Hempel, Sabrina`) and an organization (`NFDI4Health`)
- **THEN** the person MUST become a contributor Contact and the organization a `Contributor` Investigation Comment

#### Scenario: Empty list

- **WHEN** `dcterms:creator` is `rdf:nil` (JSON-LD `"creator": []`)
- **THEN** no Contact is created and no warning is logged
- **AND** the yielded `HarvestedArc` carries no contact-skip warning for that empty list

#### Scenario: Unlabelled list member

- **GIVEN** a creator list member has no `skos:prefLabel` and the rest of the record still maps successfully
- **WHEN** the mapper processes contacts
- **THEN** it MUST be skipped with a warning, and the other members MUST still be mapped
- **AND** the yielded `HarvestedArc` carries a dataset warning about the skipped contact

### Requirement: Regal Publication authors MUST use initial-space-last form without commas

The RO-Crate writer splits `Publication.authors` on `,`. `RegalMapper` MUST format each author as `F. Last` joined by
`; ` (same rule as `GeneralSchemaOrgMapper` in `linked-data-mapper`), and MUST NOT use the `Last, F.` form.

#### Scenario: Publication authors for frl:6420709

- **WHEN** `frl:6420709` is mapped
- **THEN** the Publication authors string MUST be `D. Janke; D. Willink; S. Hempel; B. Amon; A. Römer; T. Amon` and no
  `#Author_*` node MUST start with a stray `" "` fragment

### Requirement: The ARC licence MUST come from the Regal license

`RegalMapper` MUST set `ARC.License` from the Regal `license` value via `LinkedDataMapper.license` /
`middleware.payload.arc_license.license_from_value`, keeping ARCtrl's default `LICENSE` path. Without a licence (or when
the value is a configured placeholder) the ARCtrl default stays. The mapper MUST NOT dual-write that licence as
Investigation `Comment("License")`, Assay `Comment [License]`, a Study/Assay Parameter `License`, or any other
annotation-table licence field (#673, parent #672).

#### Scenario: Publisso licence

- **WHEN** a record has `license` `http://opendatacommons.org/licenses/by/1.0/`
- **THEN** the RO-Crate licence node text MUST be `http://opendatacommons.org/licenses/by/1.0/`
- **AND** the ARC MUST NOT include Investigation `Comment("License")`, Assay `Comment [License]`, or a Data Processing
  Parameter `License` for that value

### Requirement: Regal person ORCIDs MUST be Person.ORCID

For agent `@id`s that are orcid.org URLs, `RegalMapper` MUST set `Person.ORCID` (bare iD, via
`middleware.payload.person_contacts.orcid_id`) instead of a Person `ORCID` Comment, and MUST add contacts via
`add_contact`, so an agent that is both creator and contributor is one contact with both roles.

#### Scenario: ORCID creator

- **WHEN** a creator has `@id` `https://orcid.org/0000-0003-2547-933X` and `prefLabel` `Fuerst, Julia`
- **THEN** the RO-Crate Person `@id` MUST be `http://orcid.org/0000-0003-2547-933X` and there MUST be no `ORCID` Comment

#### Scenario: Same ORCID as creator and contributor

- **WHEN** one ORCID agent is both `creator` and `contributor`
- **THEN** there MUST be one contact with the roles author and contributor

### Requirement: Regal language MUST be an ISO 639 code

`RegalMapper` MUST write the `Language` Investigation comment and Assay `Comment [Language]` column from
`dcterms:language` as the ISO 639 code taken from an `id.loc.gov/vocabulary/iso639-1/<code>` or
`id.loc.gov/vocabulary/iso639-2/<code>` IRI, in lower case. It MUST use the `prefLabel` only when the value has no such
IRI. Duplicate values MUST be written once, joined with `; `.

#### Scenario: Localised label with a LoC IRI

- **WHEN** a record has `language: [{"prefLabel": "Englisch", "@id": "http://id.loc.gov/vocabulary/iso639-2/eng"}]`
- **THEN** the `Language` comment MUST be `eng` and the ARC MUST NOT contain `Englisch`

#### Scenario: No LoC IRI

- **WHEN** a language value is a blank node with `prefLabel` "Plattdeutsch"
- **THEN** the `Language` comment MUST contain `Plattdeutsch`

### Requirement: Regal isDescribedBy.modified MUST be dateModified

`RegalMapper` MUST add the Investigation Comment `dateModified` (RO-Crate root `dateModified`) from `ore:isDescribedBy`
→ `dcterms:modified`, normalised by `iso_date`. Without it there MUST be no `dateModified`.

#### Scenario: Publisso record

- **WHEN** a record has `isDescribedBy.modified` "2024-09-04T09:34:30.938+0200"
- **THEN** the RO-Crate root `dateModified` MUST be "2024-09-04T09:34:30.938+0200"

### Requirement: Regal issued MUST be datePublished

`RegalMapper` MUST set Investigation and Study `PublicReleaseDate` (RO-Crate `datePublished`) from `dcterms:issued`.
`SubmissionDate` (RO-Crate `dateCreated`) MUST stay empty, since Regal has no creation date.

#### Scenario: Publisso record

- **WHEN** a record has `issued` "2024"
- **THEN** the RO-Crate root `datePublished` MUST be "2024" and the root MUST NOT have `dateCreated`

### Requirement: Data Processing protocol MUST NOT invent input or output entities

The Regal mapper's Study "Data Processing" protocol table MUST NOT contain `Input` or `Output` columns whose values are
not present in the source record. Its parameter columns MUST still be emitted. The Assay annotation table's
`Output [URI]` column is not affected by this requirement.

#### Scenario: No fabricated entities

- **WHEN** a Regal ResearchData record with funding and license metadata is mapped to an ARC
- **THEN** the RO-Crate `@graph` contains no `Raw Data` or `Published Dataset` File entities

#### Scenario: Protocol parameters are kept

- **WHEN** the same record is mapped
- **THEN** the Data Processing protocol still carries the Processing Description, Funder, Funding Program and Project ID
  parameters where the record has them (not License — see ARC licence requirement)

#### Scenario: Assay output unchanged

- **WHEN** any record is mapped
- **THEN** the Assay annotation table's `Output [URI]` column has the same value as before this change

### Requirement: The Investigation MUST carry the record landing page as a Landing Page comment

`RegalMapper` MUST add the Investigation comment `Landing Page` = `{resource_base_url}{@id}` for a Regal id (the same
expansion it already uses for the Assay `Output [URI]` fallback). For a raw `@id` the comment is the raw `@id` itself,
only when it is an `http(s)` IRI, and never prefixed with `resource_base_url`. The Assay `Output [URI]` column is not
affected by this requirement.

#### Scenario: Landing page from the record id

- **WHEN** a Regal record with `@id` `frl:6420709` is mapped and `resource_base_url` is
  `https://repository.publisso.de/resource/`
- **THEN** the Investigation has the comment `Landing Page` = `https://repository.publisso.de/resource/frl:6420709`

#### Scenario: Assay output unchanged

- **WHEN** a record with a Regal id (`frl:`, `edoweb:` or under `resource_base_url`) is mapped
- **THEN** the Assay annotation table's `Output [URI]` column has the same value as before this change

#### Scenario: Raw `@id` with a DOI keeps its landing page

- **WHEN** a record with an `http(s)` raw `@id` and a DOI is mapped
- **THEN** the Investigation has the comment `Landing Page` = the raw `@id`, and the identifier and `Output [URI]` stay
  DOI-based

### Requirement: Regal mapper MUST follow keyword-comments contract

`RegalMapper` MUST emit Investigation keyword Comments for `dcterms:subject` and optional `regal:ddc` according to
`keyword-comments`. Plain subjects without URI MUST use `keyword [<label>]` (not bare `keyword`). DDC MUST use
`keyword [DDC:<URI>]` only when a class URI is present. Aggregate `Keywords` MUST include subject labels only.
`docs/mappers/regal.md` MUST match. Study Data Collection may still list keywords as protocol parameters only if docs
explicitly keep them; this issue’s uniform SoT is Investigation Comments (prefer dropping duplicate Keywords protocol
parameter when it only mirrors Comments).

#### Scenario: Plain subject uses bracketed label name

- **WHEN** a ResearchData has a subject label `soil` with no `@id`
- **THEN** the Investigation MUST have Comment `keyword [soil]` with text `soil` and MUST NOT use bare name `keyword`

### Requirement: Assay table MUST NOT invent an input source

The Regal Assay `Measurement` table MUST NOT contain an `Input [Source Name]` column, because no source field names the
material the dataset was produced from. `Output [URI]` and the Assay comments are not affected.

#### Scenario: Record mapped without an invented input

- **GIVEN** a Regal ResearchData record with a DOI
- **WHEN** it is mapped
- **THEN** the Assay table has no `Input [Source Name]` column, the RO-Crate `@graph` has no `#Source_Dataset_Source`
  entity, and `Output [URI]` is unchanged

### Requirement: Data Collection table MUST NOT invent a source or sample

The Regal Study `Data Collection` table MUST NOT contain an `Input [Source Name]` or an `Output [Sample Name]` column,
because no source field names the material studied or the sample produced. Its parameter columns (`Keywords`,
`Data Origin`, `Temporal Extent`) MUST be unchanged, and the table MUST still be omitted when the record has no value
for any of them.

#### Scenario: Record with keywords, a data origin or a recording period mapped without invented samples

- **GIVEN** a Regal record with keywords, a data origin or a recording period
- **WHEN** it is mapped
- **THEN** the `Data Collection` table has no `Input [Source Name]` or `Output [Sample Name]` column, the RO-Crate
  `@graph` has no `#Source_Research_Subject` or `#Sample_` entity, and its parameter columns (`Keywords`, `Data Origin`,
  `Temporal Extent`) keep their values

#### Scenario: Record without those fields has no Data Collection table

- **GIVEN** a Regal record with no keywords, data origin or recording period
- **WHEN** it is mapped
- **THEN** the Study has no `Data Collection` table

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

### Requirement: A Regal `@id` outside the known Regal forms MUST be used raw

When the ResearchData `@id` is an IRI that is neither under `resource_base_url` nor a compact `frl:` / `edoweb:` id,
`RegalMapper` MUST treat it as a raw `@id` instead of a missing one. The Investigation identifier cascade MUST be Regal
id, then DOI, then the sanitised raw `@id`, then the title slug. The Assay `Output [URI]` MUST be the DOI URL, else the
landing page of a Regal id, else the raw `@id` unchanged. `resource_base_url` MUST NOT be prefixed onto a raw `@id`; the
Investigation `Landing Page` comment MUST be the raw `@id` only when it is an `http(s)` IRI. The `HarvestedArc` MUST
carry one warning naming the raw `@id` and `resource_base_url`. A record without `@id` and without DOI MUST still be
refused.

#### Scenario: http raw `@id` without DOI is mapped

- **WHEN** a record with `@id` `https://other.example/resource/abc` and no DOI is mapped
- **THEN** an ARC is produced whose Investigation identifier is the sanitised raw `@id`, whose Assay `Output [URI]` is
  `https://other.example/resource/abc` and whose Investigation has the comment `Landing Page` =
  `https://other.example/resource/abc`

#### Scenario: non-http raw `@id` has no landing page

- **WHEN** a record with `@id` `urn:x:1` and no DOI is mapped
- **THEN** the Investigation identifier is the sanitised `urn:x:1`, the Assay `Output [URI]` is `urn:x:1`, and there is
  no `Landing Page` comment

#### Scenario: DOI keeps precedence over a raw `@id`

- **WHEN** a record with a raw `@id` and a DOI is mapped
- **THEN** the Investigation identifier is the DOI slug and the Assay `Output [URI]` is `https://doi.org/{doi}`

#### Scenario: raw `@id` is reported

- **WHEN** a record with a raw `@id` is mapped
- **THEN** the `HarvestedArc` carries one warning naming the `@id` and `resource_base_url`

#### Scenario: known Regal ids are unchanged

- **WHEN** records with `frl:`, `edoweb:` or `resource_base_url` `@id`s are mapped
- **THEN** their ARCs are identical to the output before this change

#### Scenario: no `@id` and no DOI is still refused

- **WHEN** a record without `@id` and without DOI is mapped
- **THEN** mapping fails with an error

### Requirement: Regal AGROVOC subjects MUST be written as Investigation subject comments

For each `dcterms:subject` term whose URI starts with `http://aims.fao.org/aos/agrovoc/` or
`https://aims.fao.org/aos/agrovoc/` and that has a non-empty prefLabel, `RegalMapper` MUST add one Investigation comment
named `subject [<URI>]` whose text is the prefLabel. The URI MUST be written as the source has it. Each URI MUST appear
in at most one `subject [...]` comment per ARC. Subject terms with any other URI, or without a URI, MUST NOT produce a
`subject [...]` comment. The keyword comments (`Keywords`, `keyword [...]`, see
[`docs/mappers/regal.md`](../../../docs/mappers/regal.md)) MUST stay as they are without this requirement.

#### Scenario: AGROVOC subject becomes a subject comment

- **WHEN** a record with `dcterms:subject` `http://aims.fao.org/aos/agrovoc/c_158` (prefLabel set) is mapped
- **THEN** the Investigation has the comment `subject [http://aims.fao.org/aos/agrovoc/c_158]` with the prefLabel as
  text

#### Scenario: Keyword comments are unchanged

- **WHEN** a record with an AGROVOC subject is mapped
- **THEN** its `Keywords` and `keyword [<URI>]` comments are identical to the output before this change

#### Scenario: Non-AGROVOC subjects get no subject comment

- **WHEN** a record with ad-hoc, GND or DDC subject URIs, or subjects without a URI, is mapped
- **THEN** the Investigation has no `subject [...]` comment for them

#### Scenario: Repeated AGROVOC URI is written once

- **WHEN** a record lists the same AGROVOC URI twice
- **THEN** the Investigation has exactly one `subject [<URI>]` comment for it

#### Scenario: AGROVOC subject without a label is skipped

- **WHEN** a record has an AGROVOC subject URI without a prefLabel
- **THEN** no `subject [...]` comment is written for it and its keyword comment is as before this change

#### Scenario: https AGROVOC URI is kept as is

- **WHEN** a record has the subject `https://aims.fao.org/aos/agrovoc/c_158` with a prefLabel
- **THEN** the Investigation has the comment `subject [https://aims.fao.org/aos/agrovoc/c_158]`
