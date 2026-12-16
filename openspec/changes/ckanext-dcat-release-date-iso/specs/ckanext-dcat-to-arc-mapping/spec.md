## ADDED Requirements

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
