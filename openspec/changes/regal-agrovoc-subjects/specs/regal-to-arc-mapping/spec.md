## ADDED Requirements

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
