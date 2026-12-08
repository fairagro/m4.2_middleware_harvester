# Proposal

## Why

When a source breaks at record level for every record, the harvest still ends COMPLETED. Seen on 2026-12-08: e!DAL
served its maintenance page (HTTP 200, no JSON-LD) to all 338 sitemap pages; every page became a record failure, no
ARC was submitted, and the API harvest completed, so the broken run looks like a normal one and the RDI catalog is
finalized. The repository-level rule from #546 does not catch it, because only record-level errors were yielded.

## What Changes

- A repository whose plugin submitted no ARC and yielded at least one record-level error ends its API harvest as FAILED,
  not COMPLETED.
- The report keeps the N record failures and adds exactly one repository issue saying that all records failed; the
  failure is logged once at ERROR with the RDI and the reason; other repositories continue.
- Unchanged: a run with at least one submitted ARC and record errors completes; a run with no ARC and no error (empty
  source or skipped records only) completes.
- **Non-goals:** a failure-ratio threshold ("almost every record failed"); runs in which the API rejects every
  submitted ARC; detecting maintenance pages by content; retries.

## Capabilities

### New Capabilities

- (none)

### Modified Capabilities

- `harvest-report`: record-level errors alone fail the API harvest when no ARC was submitted.

## Impact

- `middleware/harvester` upload / reporting path and its tests. No config, API or plugin contract changes. Affects every
  plugin, not only HTML JSON-LD sources.
