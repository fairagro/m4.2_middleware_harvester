# Spec Delta

## MODIFIED Requirements

### Requirement: The ARC licence MUST come from dcterms:license

`CkanextDcatMapper` MUST set `ARC.License` from `dcterms:license` on the `dcat:Dataset` and/or its `dcat:Distribution`
resources via `LinkedDataMapper.license` (`middleware.payload.arc_license.license_from_value`). A literal or IRI value
MUST be used as given. A blank-node value (e.g. a `dct:LicenseDocument` without a URL) MUST contribute its `dct:title`,
or its `dct:identifier` when it has no title; a blank node with neither MUST contribute nothing. When several distinct
values are present they MUST be unique-sorted and joined with `"; "`. Empty values and placeholders MUST leave ARCtrl's
default "ALL RIGHTS RESERVED BY THE AUTHORS". The mapper MUST NOT dual-write that licence as Investigation
`Comment("License")`, Assay `Comment [License]`, a Study/Assay Parameter `License`, or any other annotation-table
licence field (#530, parent #672). When the source DCAT graph has no licence (e.g. some SRADI exports), the ARCtrl
default remains — the harvester MUST NOT invent a licence from CKAN `package_show`.

#### Scenario: Distribution licence becomes ARC.License

- **WHEN** a dataset has a distribution with `dcterms:license` `https://opendefinition.org/od/2.1/en/`
- **THEN** the RO-Crate licence node text MUST be `https://opendefinition.org/od/2.1/en/`
- **AND** the ARC MUST NOT include Investigation `Comment("License")` or Assay `Comment [License]` for that value

#### Scenario: Missing dcterms:license keeps the ARCtrl default

- **WHEN** a dataset and its distributions have no `dcterms:license`
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"

#### Scenario: Blank LicenseDocument title becomes ARC.License

- **WHEN** a distribution (or the dataset) has `dcterms:license` pointing to a blank `dct:LicenseDocument` with
  `dct:title` "Other (Not Open)" and `dct:identifier` "other-closed"
- **THEN** the RO-Crate licence node text MUST be "Other (Not Open)"
- **AND** the ARC MUST NOT include Investigation `Comment("License")` or Assay `Comment [License]` for that value

#### Scenario: Blank LicenseDocument without title uses its identifier

- **WHEN** the blank `dct:LicenseDocument` has `dct:identifier` "other-closed" and no `dct:title`
- **THEN** the RO-Crate licence node text MUST be "other-closed"

#### Scenario: Blank LicenseDocument without title or identifier keeps the default

- **WHEN** `dcterms:license` points to a blank node with neither `dct:title` nor `dct:identifier`, and there is no
  other licence value
- **THEN** the RO-Crate licence node text MUST be "ALL RIGHTS RESERVED BY THE AUTHORS"

#### Scenario: IRI and blank-node licences are joined

- **WHEN** one distribution has `dcterms:license` `https://www.apache.org/licenses/LICENSE-2.0` and another a blank
  `dct:LicenseDocument` with `dct:title` "Other (Not Open)"
- **THEN** the RO-Crate licence node text MUST be both values unique-sorted and joined with `"; "`
