## Why

`RegalMapper._regal_id()` treats an `@id` outside `resource_base_url`, `frl:` and `edoweb:` as missing, so a record
with such an `@id` and no DOI is refused as "missing both @id and doi". `docs/mappers/regal.md` describes a raw-`@id`
fallback for the Assay `Output [URI]`. Found in the doc↔code audit (#749).

## What Changes

- An `@id` IRI outside the known Regal forms is used raw instead of being treated as missing.
- Investigation identifier cascade: Regal id → DOI → sanitised raw `@id` → title slug, so records that map today keep
  their identifier.
- Assay `Output [URI]`: DOI URL → landing page → raw `@id` unchanged. `Landing Page` comment = raw `@id` only when it is
  `http(s)`; `resource_base_url` is never prefixed onto a raw `@id`.
- The `HarvestedArc` carries a warning naming the raw `@id` and `resource_base_url`.
- `docs/mappers/regal.md` Investigation identifier rule gets the raw-`@id` step.

## Capabilities

### Modified Capabilities

- `regal-to-arc-mapping`: raw-`@id` fallback for records whose `@id` is not a known Regal id.

## Impact

- `middleware/payload` Regal mapper and its tests; `docs/mappers/regal.md`.
- Only records refused today get a new identifier; existing identifiers do not change.
