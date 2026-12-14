# Proposal

## Why

An ISO 19139 record whose identification has no `gmd:extent` fails in `IsoParser`: OWSLib 0.36.0 only sets
`MD_DataIdentification.bbox` when an extent element exists, so reading `identification.bbox` raises `AttributeError`.
The record is yielded as a `RecordProcessingError` and counted as failed instead of being harvested without a bounding
box. On the ZALF BonaRes test CSW (`repository.test.dataservice.zalf.de`, 2026-12-14) this hits 12 of 92 records. The
unit tests use a mock that always sets `bbox = None`, so they do not see it.

## What Changes

- `IsoParser` treats a missing `bbox` attribute like an empty one: the record parses with no `spatial_extent`.
- Mapping is unchanged: a record without `spatial_extent` already gets no `Bounding Box` parameter
  (`inspire-to-arc-mapping`).
- Records with a bounding box are parsed as today.
- **Non-goals:** records without an abstract or identifier (they keep failing, cf. #431); auditing other optional
  OWSLib attributes (they are read with `getattr`/`hasattr`); mapping keyword thesaurus names.

## Capabilities

### New Capabilities

- (none)

### Modified Capabilities

- `csw-harvesting`: new requirement for ISO records without a geographic extent.

## Impact

- `middleware/inspire` (`IsoParser`), its unit tests (real OWSLib parse of a minimal ISO document).
