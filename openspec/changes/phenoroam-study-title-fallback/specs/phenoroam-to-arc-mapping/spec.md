# Spec Delta

## ADDED Requirements

### Requirement: The Study title MUST NOT be invented

`PhenoroamMapper` MUST title the Study from the record: the study title (`study.study_title`), else the dataset
`title`, else the investigation title (`study.investigation_title`). Whitespace-only values MUST count as missing. The
mapper MUST NOT use an invented literal such as `"PhenoRoam Study"` as the Study title (#749).

#### Scenario: Investigation title is the last fallback

- **GIVEN** a PhenoRoam record with an investigation title but no study title and no dataset title
- **WHEN** it is mapped
- **THEN** `Study.Title` MUST equal the investigation title
- **AND** `Study.Title` MUST NOT be `"PhenoRoam Study"`

#### Scenario: Dataset title comes before the investigation title

- **GIVEN** a PhenoRoam record with a dataset title and an investigation title but no study title
- **WHEN** it is mapped
- **THEN** `Study.Title` MUST equal the dataset title

#### Scenario: Whitespace-only study title counts as missing

- **GIVEN** a PhenoRoam record whose study title is only whitespace
- **WHEN** it is mapped
- **THEN** `Study.Title` MUST be taken from the fallback cascade

#### Scenario: Mapping doc and principles agree

- **WHEN** `docs/mappers/phenoroam.md` describes the Study title
- **THEN** it MUST give the cascade study title → `title` → investigation title, with no literal default
- **AND** `openspec/principles.md` MUST NOT list the PhenoRoam Study title as known debt
