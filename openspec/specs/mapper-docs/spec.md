# mapper-docs Specification

## Purpose

Defines where mapper documentation lives, how base vs RDI-override documents are structured, and that those Markdown
files are the authoritative source→ARC contract and the intended (not yet automated) input for future code generation.

## Requirements

### Requirement: Central mapper documentation layout

The system SHALL keep authoritative source→ARC mapping documents under `docs/mappers/`, with one base document per
productive format/vocabulary mapper and optional RDI override documents under `docs/mappers/rdi/`. Base documents MUST
describe the full mapping for that mapper. RDI override documents MUST describe only deltas relative to a named base
(`builds_on`) and MUST NOT restate the entire base mapping. Productive base mappers documented this way include at least
Schema.org, Regal, INSPIRE, PhenoRoam, CKAN `ckanext-dcat`, and MODS (`mods.md` / `mods_general`).

#### Scenario: Base mapper document location

- **WHEN** a productive base mapper (Schema.org, Regal, INSPIRE, PhenoRoam, CKAN `ckanext-dcat`, or MODS) is documented
- **THEN** its authoritative field tables and mapping rules live under `docs/mappers/` (not under a legacy flat
  `docs/*_mapping.md` path)

#### Scenario: RDI overlay is delta-only

- **WHEN** an RDI-specific mapping document is published under `docs/mappers/rdi/`
- **THEN** it declares which base mapper it builds on and lists only overrides, additional source conventions, disabled
  base rules, and additional refusal/skip rules

#### Scenario: MODS base document

- **WHEN** `mods_general` is a productive mapper
- **THEN** `docs/mappers/mods.md` exists as its authoritative base mapping document

### Requirement: Mapping documents speak payload semantics, not StableGraph

Mapping documents under `docs/mappers/` MUST describe source semantics in the mapper's payload language (RDF vocabulary
terms, `InspireRecord` fields, or `phenoroam_record` fields) and ARC targets. They MUST NOT prescribe StableGraph /
`ResourceView` implementation details. Feature specs MAY assume stable RDF access (for example a canonical literal)
without documenting the access layer.

#### Scenario: StableGraph stays out of mapping docs

- **WHEN** a contributor documents a Schema.org or Regal field mapping
- **THEN** the mapping document names RDF predicates and ARC targets, not StableGraph APIs

### Requirement: Mapping Markdown is authoritative and generation input

Every productive DataMapper MUST reference exactly one authoritative mapping document under `docs/mappers/` (a base
document, or a base plus an RDI override pair). Feature specs MUST link to those documents and MUST NOT duplicate field
tables. The Markdown documents SHALL be treated as the intended input for a future code generator; this repository MUST
NOT require an implemented generator for the documentation layout to be valid.

#### Scenario: Spec links instead of restating tables

- **WHEN** a mapping-domain feature spec cites field placement rules
- **THEN** it references the corresponding `docs/mappers/` document rather than copying the field table

#### Scenario: Code generation remains future work

- **WHEN** the mapper-docs layout is adopted
- **THEN** no automated Markdown→mapper code generator is required to exist; the generation-input role is documented
  only

### Requirement: Mapping docs MUST state the source placeholder contract

Each mapping document under `docs/mappers/` whose DataMapper or parser drops source-supplied placeholders MUST have a
`Source placeholders` section naming the config field (`inspire.placeholders` or `mapper.placeholders`), the fields the
check applies to, and what happens to a matching value (absent, default kept). The section MUST NOT list per-RDI
placeholder strings; those belong to the deployment config.

#### Scenario: Generator input covers placeholders

- **WHEN** a contributor reads `docs/mappers/schemaorg.md` as generator input
- **THEN** its `Source placeholders` section states that values matching `mapper.placeholders` are treated as absent,
  including the licence

#### Scenario: Per-RDI strings stay in config

- **WHEN** a new RDI needs another placeholder string
- **THEN** only its repository config changes, not the mapping document

### Requirement: Mapping docs MUST NOT prescribe invented placeholder field values

For **required title and investigation identifier** cascades, mapping documents MUST NOT instruct mappers to invent
display strings such as `Untitled` / `untitled` / `unknown` when the documented source cascade is empty. Refusal/skip
sections MUST require fail-closed mapping (no `HarvestedArc`) for those required fields. Optional fields MUST be
omitted. Docs MAY still record pre-existing structural defaults outside that rule (e.g. PhenoRoam Study/Assay identifier
slugs) as known debt. Mapper-invented fallbacks are distinct from **source-supplied** placeholders the RDI emitted; the
latter are handled by placeholder-stripping config (#437), not this rule. Mapping docs describe `middleware.payload`
DataMappers; they MUST NOT treat the `linked_data:` plugin key as a documentation target.

#### Scenario: Missing required title is refuse, not Untitled

- **WHEN** a base mapping document describes a required title cascade that yields nothing
- **THEN** it specifies fail-closed mapping rather than a placeholder title

#### Scenario: Docs target payload mappers, not the linked_data plugin

- **WHEN** a contributor adds mapper documentation
- **THEN** the document is named and scoped by payload mapper (`schemaorg`, `regal`, …), not by the `linked_data`
  protocol plugin
