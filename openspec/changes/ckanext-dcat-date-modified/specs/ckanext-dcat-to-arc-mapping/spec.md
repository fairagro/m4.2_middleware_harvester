## ADDED Requirements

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
