# Proposal

## Why

#547: some OpenAgrar research datasets carry a point in MODS (`mods:subject/mods:cartographics/mods:coordinates`, e.g.
`openagrar_mods_00091410`: `10.6445614102995 54.29067207419652`). The `mods_xml` parser does not read `cartographics`,
so the point never reaches the ARC. Geographic place names already map to `Spatial Sampling` / `Location`
(`mods-geographic-subjects`).

## What Changes

- `mods_xml` extracts each non-empty `mods:subject/mods:cartographics/mods:coordinates` as trimmed text, in document
  order.
- `mods_general` adds a `Coordinates` parameter to the `Spatial Sampling` study table, the column Regal already uses
  (`docs/mappers/regal.md`, Spatial coverage). The value is the source text verbatim; several values are de-duplicated
  and joined by "; " in MODS order. A record with coordinates and no places still gets the table, with only
  `Coordinates`. No input or output is invented (#353).
- A record without coordinates is mapped as today.
- `docs/mappers/mods.md` gets a row for `cartographics/coordinates`; the OpenAgrar fixture `openagrar_mods_00091410` is
  added with its arc-export crate.
- **Non-goals:** parsing, validating or reordering coordinates (MODS does not fix the axis order; OpenAgrar writes "lon
  lat"); bounding boxes, `hierarchicalGeographic`, projections; resolving GND places to coordinates.

## Capabilities

### New Capabilities

- (none)

### Modified Capabilities

- `mods-xml-parser`: extracts cartographic coordinates.
- `mods-to-arc-mapping`: maps coordinates to `Spatial Sampling` / `Coordinates`.

## Impact

- `middleware/parsing` `mods_xml` parser, `middleware/payload` MODS model and `mods_general` mapper, their tests;
  `docs/mappers/mods.md`; a new OpenAgrar dev fixture and arc-export crate.
- Generic MODS, no OpenAgrar-specific values. OpenAgrar ARCs with coordinates gain a `Coordinates` column; others are
  unchanged.
