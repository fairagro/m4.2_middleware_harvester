# Proposal

## Why

Since the 2026-12-03 harvest, the e!DAL sitemap lists landing URLs (`https://doi.ipk-gatersleben.de:443/DOI/<uuid>/<uuid>/2`)
instead of doi.org URLs. The schema.org general mapper takes the discovered page URL before the Dataset's own URL, so all
337 e!DAL datasets got new `Investigation.identifier` values next to the old ones. This breaks the existing rule that the
identifier is stable across harvests of the same logical dataset (#753).

## What Changes

- New per-repository `schema_org_general` mapper setting `identifier_source: source_url | dataset_url`, default
  `source_url` (today's cascade, so no other RDI is re-keyed).
- `dataset_url` skips the discovered page URL and catalog id: the identifier comes from the Dataset's `schema:url` →
  `schema:sameAs` → subject `@id` → DOI. For e!DAL this yields exactly the old identifiers (`doi_org_10_5447_ipk_…`).
- Unknown values are rejected at config load.

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `schemaorg-to-arc-mapping`: the `Investigation.identifier` cascade gains the configurable `identifier_source`.

## Non-goals

- Removing the duplicate ARCs already published (Middleware API).
- Setting e!DAL to `dataset_url` in the deployment values (infra repository, after the release).
- Changing the identifier of any other RDI, or making the raw DOI the first choice.

## Impact

- `middleware/payload` (schema.org general mapper and its config model); `docs/` mapper/config reference.
- Affected domains: `openspec/specs/schemaorg-to-arc-mapping/`.
