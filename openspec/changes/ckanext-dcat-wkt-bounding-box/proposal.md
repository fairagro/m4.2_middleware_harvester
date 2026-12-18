# Proposal

## Why

The catalog derives the root `spatialCoverage` from Study `Bounding Box` ParameterValues (api#553). INSPIRE, Regal, MODS
and PhenoRoam write one; the ckanext-dcat mapper (SRADI) only writes the WKT into the `Spatial Extent` comment, and
drops it over `spatial_extent_max_chars`. SRADI sends no `dcat:bbox`, so SRADI datasets have no spatial coverage in the
dump (#756; agreed on api#684).

## What Changes

- The ckanext-dcat mapper adds a Study `Spatial Sampling` table with a `Bounding Box` parameter
  (`south west north east`, via `middleware.payload.geo.bounding_box`) covering every WKT literal of the dataset's
  `dct:spatial`.
- The box is computed from the full geometry, also when the `Spatial Extent` comment gets the placeholder.
- A WKT that does not parse, has a CRS other than CRS84, or has out-of-range coordinates gives no box and a dataset
  warning; the dataset is still harvested.

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `ckanext-dcat-to-arc-mapping`: Study Bounding Box from the WKT geometry.

## Impact

- `middleware/payload` ckanext-dcat mapper, SRADI arc-export fixtures, `docs/mappers/ckanext-dcat.md`. No new
  dependency, no config change, no API change.
