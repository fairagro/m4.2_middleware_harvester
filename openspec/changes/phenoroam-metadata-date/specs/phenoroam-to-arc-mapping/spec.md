# Spec Delta

## ADDED Requirements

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
