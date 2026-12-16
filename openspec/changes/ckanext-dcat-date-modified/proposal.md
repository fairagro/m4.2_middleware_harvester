# Proposal

## Why

`CkanextDcatMapper` writes `dcterms:modified` as `Investigation.Comment("Modified")`. ARCtrl only turns an Investigation
Comment named `dateModified` into the RO-Crate root `dateModified`, so CKAN (SRADI) ARCs never carry a root
`dateModified`, unlike the schema.org, Regal and INSPIRE ARCs (#749).

## What Changes

- Write `dcterms:modified` through the shared `dateModified` Comment (ISO 8601 via `iso_date`, value unchanged), so it
  reaches the RO-Crate root `dateModified`.
- Drop the `Modified` Comment.
- A `dcterms:modified` that is not an ISO 8601 date gives no `dateModified`, as in Regal and INSPIRE.
- `PublicReleaseDate` handling is unchanged (separate fix).

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `ckanext-dcat-to-arc-mapping`: `dcterms:modified` becomes the RO-Crate root `dateModified`.

## Impact

- `middleware/payload` ckanext-dcat mapper, SRADI arc-export fixtures, `docs/mappers/ckanext-dcat.md`.
