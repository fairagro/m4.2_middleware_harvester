# Spec Delta

## MODIFIED Requirements

### Requirement: Person affiliation MUST fall back to a flat address

`GeneralSchemaOrgMapper` MUST set `Person.Affiliation` from `schema:affiliation` (Organization `name` or string). When
there is no affiliation and `schema:address` is a plain string, the affiliation MUST be its first non-empty
comma-separated segment, and `Person.Address` MUST keep the full string. A plain-string address made only of commas and
whitespace MUST be absent. A `PostalAddress` MUST be flattened as
`streetAddress, postalCode, addressLocality, addressRegion, addressCountry` (missing parts skipped). A `PostalAddress`
MUST NOT give an affiliation unless the repository's `schema_org_general` mapper setting
`affiliation_from_street_address` is `true` (default `false`); then, when there is no affiliation, the affiliation MUST
be the first non-empty comma-separated segment of `streetAddress`, and `Person.Address` MUST be unchanged.

#### Scenario: e!DAL flat address

- **WHEN** a Person has no affiliation and the address "Leibniz Institute of Plant Genetics and Crop Plant Research
  (IPK), Seeland OT Gatersleben, Corrensstraße 3, D-06466, Germany"
- **THEN** the affiliation MUST be "Leibniz Institute of Plant Genetics and Crop Plant Research (IPK)" and the address
  MUST be the full string

#### Scenario: Explicit affiliation

- **WHEN** a Person has an affiliation Organization named "Thünen Institute" and a flat address
- **THEN** the affiliation MUST be "Thünen Institute"

#### Scenario: Empty flat address

- **WHEN** a Person's address is `" ,  , "`
- **THEN** the Person MUST have neither an address nor an affiliation

#### Scenario: e!DAL structured street address with the setting on

- **WHEN** `affiliation_from_street_address` is `true` and a Person has no affiliation and a `PostalAddress` with
  `streetAddress` "Leibniz Institute of Plant Genetics and Crop Plant Research (IPK), Seeland OT Gatersleben,
  Corrensstraße 3", `postalCode` "06466" and `addressCountry` "Germany"
- **THEN** the affiliation MUST be "Leibniz Institute of Plant Genetics and Crop Plant Research (IPK)" and the address
  MUST be "Leibniz Institute of Plant Genetics and Crop Plant Research (IPK), Seeland OT Gatersleben, Corrensstraße 3,
  06466, Germany"

#### Scenario: Structured address with the setting off

- **WHEN** `affiliation_from_street_address` is not set and a Person has no affiliation and a `PostalAddress` with
  `streetAddress` "Corrensstraße 3"
- **THEN** the Person MUST have no affiliation

#### Scenario: Explicit affiliation wins over the street address

- **WHEN** `affiliation_from_street_address` is `true` and a Person has an affiliation Organization named "Thünen
  Institute" and a `PostalAddress` with a `streetAddress`
- **THEN** the affiliation MUST be "Thünen Institute"

#### Scenario: Empty street address with the setting on

- **WHEN** `affiliation_from_street_address` is `true` and a Person has no affiliation and a `PostalAddress` whose
  `streetAddress` is missing or `" ,  , "`
- **THEN** the Person MUST have no affiliation
