# Spec Delta

## ADDED Requirements

### Requirement: Extract cartographic coordinates

The `mods_xml` parser SHALL extract every non-empty `mods:subject/mods:cartographics/mods:coordinates` of the record as
trimmed text, in document order, without parsing it. Empty `coordinates` elements MUST be skipped.

#### Scenario: Point coordinates

- **WHEN** MODS contains
  `<mods:cartographics><mods:coordinates> 10.6445614102995 54.29067207419652 </mods:coordinates></mods:cartographics>`
- **THEN** the record MUST carry the coordinates "10.6445614102995 54.29067207419652"

#### Scenario: Empty coordinates

- **WHEN** MODS contains an empty `<mods:coordinates/>`
- **THEN** the record MUST NOT carry a coordinates value for it
