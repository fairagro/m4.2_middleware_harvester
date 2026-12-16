# Proposal

## Why

`CkanextDcatMapper._release_date` passes the raw text of `dcterms:issued` (else `dcterms:modified`) to
`PublicReleaseDate`. It does not normalise with `iso_date`, as the schema.org mapper does, so a non-date string would
reach the RO-Crate `datePublished` (#749).

## What Changes

- `PublicReleaseDate` is the first of `dcterms:issued`, `dcterms:modified` that is an ISO 8601 date or date-time (via
  `iso_date`, value unchanged).
- A value that is not a date is skipped silently; when none is a date, `PublicReleaseDate` is unset.

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `ckanext-dcat-to-arc-mapping`: the release date is a valid ISO 8601 date or absent.

## Impact

- `middleware/payload` ckanext-dcat mapper (Investigation and Study release date), SRADI arc-export fixtures if they
  differ. `docs/mappers/ckanext-dcat.md` already describes "issued, else modified".
