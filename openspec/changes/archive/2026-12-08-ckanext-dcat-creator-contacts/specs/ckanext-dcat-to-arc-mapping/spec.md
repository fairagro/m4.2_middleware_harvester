# Spec Delta

## ADDED Requirements

### Requirement: ARC contacts MUST come from dcterms:creator

`CkanextDcatMapper` MUST add one ARC contact with role `author` for each `dcterms:creator` of the `dcat:Dataset`. The
given and family name MUST be split from `foaf:name` with the shared display-name splitter, and the e-mail MUST be the
`foaf:mbox` value without its `mailto:` prefix; a creator without `foaf:mbox` MUST have no e-mail. A creator whose name
yields no given name MUST NOT become a contact; it MUST be recorded as Investigation `Comment("Creator Organization")`
and the record MUST still map. A dataset without `dcterms:creator` MUST have no contacts (#528).

#### Scenario: Creator with name and e-mail becomes an author contact

- **WHEN** a dataset has a `dcterms:creator` `foaf:Person` with `foaf:name` "Sebastian Burkhart" and `foaf:mbox`
  `mailto:sebastian.burkhart@hswt.de`
- **THEN** the Investigation MUST have a contact with first name "Sebastian", last name "Burkhart", e-mail
  "sebastian.burkhart@hswt.de" and role `author`

#### Scenario: Creator without e-mail

- **WHEN** a dataset has a `dcterms:creator` `foaf:Person` with `foaf:name` "Marija Knezevic" and no `foaf:mbox`
- **THEN** the contact MUST have no e-mail

#### Scenario: Creator without a given name becomes a Creator Organization comment

- **WHEN** a dataset has a `dcterms:creator` with `foaf:name` "FAO"
- **THEN** the Investigation MUST have no contact for it, MUST carry `Comment("Creator Organization")` "FAO", and the
  record MUST map

#### Scenario: Dataset without creator

- **WHEN** a dataset has no `dcterms:creator`
- **THEN** the Investigation MUST have no contacts
