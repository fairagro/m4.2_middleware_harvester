# Spec Delta

## MODIFIED Requirements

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
skipped for every graph, so the identifier does not depend on the discovered URL; when steps 3–4 yield nothing the record
MUST fail with the existing "no stable identifier" error. Any other value MUST be rejected when the configuration is
loaded, naming the allowed values.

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
