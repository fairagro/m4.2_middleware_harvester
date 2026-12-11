# Proposal

## Why

#547: OpenAgrar publishes geographic subjects for many research datasets (34 of 74 sampled, 2026-10-28), mostly GND
place names such as Deutschland, Nordsee or Ostsee, but only in MODS (`mods:subject/mods:geographic`). The `mods_xml`
parser reads only `subject/topic`, so these places never reach the ARC. The shipped fixture `openagrar_mods_00108436`
has Deutschland and Braunschweig (GND) and its ARC has neither.

## What Changes

- `mods_xml` extracts each `mods:subject/mods:geographic` as a place: its label and, when present, its `valueURI`.
- `mods_general` maps the places to a study table `Spatial Sampling` with a `Location` parameter, the target Regal
  already uses (`docs/mappers/regal.md`, Spatial coverage). One place keeps its GND URI as the term accession; several
  places become their de-duplicated labels joined by ", " in MODS order, with no URI. No input or output is invented
  (#353).
- A record without `geographic` has no `Spatial Sampling` table, as today.
- `docs/mappers/mods.md` gets a row for `geographic`; the OpenAgrar arc-export fixture is regenerated.
- **Non-goals:** `cartographics/coordinates` (separate story under #547); `hierarchicalGeographic`, bounding boxes,
  projections; resolving GND places to coordinates; splitting free text such as "Germany; Deutschland".

## Capabilities

### New Capabilities

- (none)

### Modified Capabilities

- `mods-xml-parser`: extracts geographic subjects.
- `mods-to-arc-mapping`: maps geographic subjects to `Spatial Sampling` / `Location`.

## Impact

- `middleware/parsing` `mods_xml` parser, `middleware/payload` MODS model and `mods_general` mapper, their tests;
  `docs/mappers/mods.md`; OpenAgrar arc-export fixture.
- Generic MODS, no OpenAgrar-specific values. OpenAgrar ARCs with places gain a `Spatial Sampling` table; others are
  unchanged.
