# Spec Delta

## MODIFIED Requirements

### Requirement: The ARC licence MUST come from pr:itemLicense

`PhenoroamMapper` MUST set `ARC.License` from `license_text` (`pr:itemLicense`) via
`middleware.payload.arc_license.license_from_value`. Empty or whitespace-only values MUST leave ARCtrl's default "ALL
RIGHTS RESERVED BY THE AUTHORS". Values that match the repository's `mapper.placeholders` MUST be treated as absent and
also leave that default; without configured placeholders no value counts as a placeholder. The mapper MUST NOT
dual-write that licence as Investigation `Comment("License")`, Assay `Comment [License]`, a Study/Assay Parameter
`License`, or any other annotation-table licence field (#559, parent #672, #749).

#### Scenario: itemLicense becomes ARC.License

- **WHEN** a record has `license_text` `Creative Commons Attribution-ShareAlike 4.0 International`
- **THEN** the RO-Crate licence node text MUST be `Creative Commons Attribution-ShareAlike 4.0 International`
- **AND** the ARC MUST NOT include Investigation `Comment("License")` or Assay `Comment [License]` for that value

#### Scenario: Missing itemLicense keeps the ARCtrl default

- **WHEN** a record has no `license_text`
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"

#### Scenario: Configured placeholder licence keeps the ARCtrl default

- **GIVEN** a PhenoRoam repository whose `mapper.placeholders.values` contains `No information provided`
- **WHEN** a record has `license_text` `No information provided`
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"

#### Scenario: Real licence is kept when placeholders are configured

- **GIVEN** a PhenoRoam repository whose `mapper.placeholders.values` contains `No information provided`
- **WHEN** a record has `license_text` `Creative Commons Attribution-ShareAlike 4.0 International`
- **THEN** the RO-Crate licence node text MUST be `Creative Commons Attribution-ShareAlike 4.0 International`

#### Scenario: Without configured placeholders the value is kept

- **GIVEN** a PhenoRoam repository without `mapper.placeholders`
- **WHEN** a record has `license_text` `None`
- **THEN** the RO-Crate licence node text MUST be `None`

#### Scenario: Unrendered template licence keeps the ARCtrl default when enabled

- **GIVEN** a PhenoRoam repository with `mapper.placeholders.unrendered_templates: true`
- **WHEN** a record has `license_text` `$licenseURL`
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"
