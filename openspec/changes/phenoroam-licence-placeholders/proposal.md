# Proposal

## Why

A PhenoRoam repository can set `mapper.placeholders` (the config accepts it), but the PhenoRoam mapper ignores it when
mapping the licence, so a configured placeholder still becomes the ARC licence. The MODS mapper already honours the same
setting. Found in the doc↔code audit (#749).

## What Changes

- The PhenoRoam mapper applies the repository's `mapper.placeholders` to `pr:itemLicense`: a matching value is treated
  as absent, so the ARC keeps ARCtrl's default licence.
- Without configured placeholders nothing changes (nothing counts as a placeholder by default).
- `docs/mappers/phenoroam.md` licence row names `mapper.placeholders`.

Non-goals: placeholders on other PhenoRoam fields; adding placeholders to deployed PhenoRoam configs; the other #749
items.

## Capabilities

### New Capabilities

### Modified Capabilities

- `phenoroam-to-arc-mapping`: the ARC licence requirement also honours the repository's `mapper.placeholders`.

## Impact

- `middleware/payload` PhenoRoam mapper and its unit tests; `docs/mappers/phenoroam.md`.
- No config schema change; no arc-export fixture change (output differs only when placeholders are configured).
