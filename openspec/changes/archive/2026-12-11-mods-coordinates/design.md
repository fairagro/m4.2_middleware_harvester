# Design

## Decision: verbatim text in Regal's Coordinates column

Regal maps `recordingCoordinates` to a `Coordinates` parameter of the `Spatial Sampling` study table, verbatim and
joined by "; ". MODS coordinates use the same column so a consumer finds points in one place across RDIs.

MODS `coordinates` is free text and does not define the axis order. The text is copied verbatim rather than parsed into
the lat-first form of the shared `bounding_box` helper, so the mapper never guesses the order (#547). The source
convention of an RDI (OpenAgrar: "lon lat") is documented in `docs/mappers/mods.md`, not encoded in code.

## Table shape

`Location` (from `mods-geographic-subjects`) and `Coordinates` share one `Spatial Sampling` table; the table exists when
either is present. Exact duplicate values are dropped; empty elements are skipped during parsing.
