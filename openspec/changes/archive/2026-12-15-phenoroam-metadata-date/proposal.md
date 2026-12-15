# Proposal

## Why

The PhenoRoam mapper writes `pr:itemMDChangeDate`, the date the metadata record last changed, as
`Investigation.SubmissionDate`, so it reaches the RO-Crate root as the dataset's `dateCreated`. A metadata timestamp is
not a dataset date; the INSPIRE mapper already keeps `gmd:dateStamp` only as a `Metadata Date` Comment. PhenoRoam
records carry no other dataset date. Found in the doc↔code audit (#749).

## What Changes

- `pr:itemMDChangeDate` no longer sets `Investigation.SubmissionDate`; PhenoRoam ARCs have no `dateCreated`.
- The value is kept as Investigation `Comment("Metadata Date")` (parity with INSPIRE).
- PhenoRoam arc-export fixtures and `docs/mappers/phenoroam.md` are updated.

Non-goals: inventing a creation or release date (no harvest-date fallback); the other #749 items.

## Capabilities

### New Capabilities

### Modified Capabilities

- `phenoroam-to-arc-mapping`: adds a requirement that the metadata change date is never a dataset date.

## Impact

- `middleware/payload` PhenoRoam mapper and its unit tests; PhenoRoam arc-export fixtures; `docs/mappers/phenoroam.md`.
- Downstream: PhenoRoam ARCs lose `dateCreated` (a wrong date is worse than none). No API or config change.
