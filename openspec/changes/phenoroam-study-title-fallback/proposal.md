# Proposal

## Why

The PhenoRoam mapper titles the Study `study_title`, else `title`, else the literal `"PhenoRoam Study"`. A record with
only an investigation title (no study title, no dataset title) therefore gets a mapper-invented Study title, which the
mapper-docs rule forbids for titles. The investigation title is available in that case. Found in the doc↔code audit
(#749).

## What Changes

- `Study.Title` falls back to the dataset `title`, then to the investigation title; the literal `"PhenoRoam Study"` is
  gone. Whitespace-only titles count as missing.
- `docs/mappers/phenoroam.md`, `openspec/principles.md` and the mapper-docs requirement no longer list the PhenoRoam
  Study title as known debt.

Non-goals: the `phenoroam_study` / `phenoroam_assay` identifier slug fallbacks (identifiers, still known debt); the
other #749 items.

## Capabilities

### New Capabilities

### Modified Capabilities

- `phenoroam-to-arc-mapping`: adds a requirement that the Study title is never invented.
- `mapper-docs`: drops the PhenoRoam Study title from the known-debt example.

## Impact

- `middleware/payload` PhenoRoam mapper and its unit tests; `docs/mappers/phenoroam.md`; `openspec/principles.md`.
- No fixture reaches the literal today, so arc-export fixtures do not change. No API or config change.
