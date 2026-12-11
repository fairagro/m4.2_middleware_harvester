# Spec Delta

## ADDED Requirements

### Requirement: Extract geographic subjects

The `mods_xml` parser SHALL extract every non-empty `mods:subject/mods:geographic` of the record as a place with its
trimmed label and, when present, its `valueURI`, in document order. Empty `geographic` elements MUST be skipped.

#### Scenario: GND place with URI

- **WHEN** MODS contains
  `<mods:geographic authority="gnd" valueURI="http://d-nb.info/gnd/4042579-4">Nordsee</mods:geographic>`
- **THEN** the record MUST carry the place "Nordsee" with URI `http://d-nb.info/gnd/4042579-4`

#### Scenario: Place without authority

- **WHEN** MODS contains `<mods:geographic>Karlsruhe, Germany</mods:geographic>` without `valueURI`
- **THEN** the record MUST carry the place "Karlsruhe, Germany" with no URI
