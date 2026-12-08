# Proposal

## Why

SRADI's ckanext-dcat export now has `dcterms:license` on every dataset, but 31 of 34 datasets (live export, 2026-12-07)
give it as a blank `dct:LicenseDocument` with only `dct:title` and `dct:identifier`, e.g. `"Other (Not Open)"` /
`other-closed`. CKAN licences without a URL are exported this way. `CkanextDcatMapper` reads only literal and IRI
licence values, so these ARCs keep ARCtrl's default "ALL RIGHTS RESERVED BY THE AUTHORS", which is wrong for datasets
under e.g. "Other (Attribution)" (#530).

## What Changes

- When `dcterms:license` on a dataset or distribution is a blank node, use its `dct:title`; if it has no title, its
  `dct:identifier`. A blank node with neither still contributes nothing.
- Values from blank nodes join the existing unique-sort and `"; "` join with literal and IRI licence values.
- Values such as "License not specified" are mapped as given (not treated as missing).

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `ckanext-dcat-to-arc-mapping`: the licence requirement also covers blank `dct:LicenseDocument` values.

## Impact

- `middleware/payload` `CkanextDcatMapper` licence lookup and its unit tests; `docs/mappers/ckanext-dcat.md` licence
  row.
- Specs: `openspec/specs/ckanext-dcat-to-arc-mapping/`.
- Non-goals: building a licence URL from a CKAN licence id; reading other blank nodes (publisher, contact point) by
  title; mapping `dct:creator` (#528); fetching licences from CKAN `package_show`; deleting or re-uploading existing
  ARCs (the next harvest rewrites them).
