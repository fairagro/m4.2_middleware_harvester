# Proposal

## Why

SRADI's ckanext-dcat export now has a `dcterms:creator` on every dataset (34 of 34, live export 2026-12-07). Each is a
blank `foaf:Person` with `foaf:name` and, on 26 of them, `foaf:mbox`. `CkanextDcatMapper` does not read
`dcterms:creator`, so SRADI ARCs have no contacts and the Search Hub cannot show who made a dataset (#528). Some
creators are organisations with a one-word name (`FAO`, `faostat@fao.org`); as ARC Persons they would have no given name
and fail the record.

## What Changes

- Map each `dcterms:creator` of the `dcat:Dataset` to an ARC contact with role `author`: given and family name split
  from `foaf:name` with the shared display-name splitter, e-mail from `foaf:mbox` without the `mailto:` prefix.
- A creator whose name yields no given name becomes an Investigation `Comment("Creator Organization")` (shared
  `add_creator_organization`), not a contact; the record still maps.
- A dataset without `dcterms:creator` keeps empty contacts, as today.

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `ckanext-dcat-to-arc-mapping`: new requirement for `dcterms:creator` → ARC contacts.

## Impact

- `middleware/payload` `CkanextDcatMapper` and its unit tests; Contacts row in `docs/mappers/ckanext-dcat.md`.
- Specs: `openspec/specs/ckanext-dcat-to-arc-mapping/`.
- Non-goals: detecting organisations typed as `foaf:Person` with multi-word names (e.g. DWD) or reversed name order
  (provider feedback instead); turning the `dcat:contactPoint` comment into a Person; publication authors, ORCIDs,
  affiliations; fetching authors from CKAN `package_show`.
