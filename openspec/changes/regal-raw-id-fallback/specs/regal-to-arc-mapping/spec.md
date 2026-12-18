## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Reject (mapping error) graphs that are not Regal ResearchData or…

The system SHALL reject (mapping error) graphs that are not Regal ResearchData or that have neither a usable `@id` nor a
`doi`. An IRI `@id` outside the known Regal forms counts as a usable `@id` (see "A Regal `@id` outside the known Regal
forms MUST be used raw"); a blank-node subject, or a subject equal to `resource_base_url`, does not.

#### Scenario: Satisfies — Reject (mapping error) graphs that are not Regal ResearchData or…

- **WHEN** the conditions described by this requirement apply
- **THEN** Reject (mapping error) graphs that are not Regal ResearchData or that have neither a usable `@id` nor a `doi`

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
