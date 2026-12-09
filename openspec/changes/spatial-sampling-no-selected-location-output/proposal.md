# Proposal

## Why

#353 removes invented entities from harvested ARCs. The INSPIRE, Regal and PhenoROAM mappers still end their Study
`Spatial Sampling` table with a hardcoded `Output [Sample Name] = "Selected Location"` (Regal: `"Selected Location(s)"`).
No source record contains that value. arctrl serialises it as a `#Sample_Selected_Location` entity, so every BonaRes,
DWD, Thünen, Publisso and PhenoROAM ARC with spatial information carries the same made-up sample, and the INSPIRE
`Data Acquisition` table takes it as input.

## What Changes

- The INSPIRE, Regal and PhenoROAM `Spatial Sampling` tables no longer have an `Output [Sample Name]` column. Their
  parameter columns are unchanged, and the table is still omitted when the record has no spatial information.
- The INSPIRE `Data Acquisition` table never has an `Input [Sample Name]` column; its parameters are unchanged.
- `docs/mappers/inspire.md` and `docs/mappers/regal.md` no longer list `Selected Location(s)` as protocol output/input.
- **Non-goals:** ISA chaining between Study protocols (no source data supports it); the Assay `<id>_dataset` fallback.

## Capabilities

### New Capabilities

- (none)

### Modified Capabilities

- `inspire-to-arc-mapping`: Spatial Sampling has no invented output; Data Acquisition has no sample input.
- `regal-to-arc-mapping`: Spatial Sampling has no invented output.
- `phenoroam-to-arc-mapping`: the same.

## Impact

- `middleware/payload` INSPIRE, Regal and PhenoROAM mappers and their tests; `docs/mappers/inspire.md`, `regal.md`.
- Every ARC from those mappers with spatial information loses the `#Sample_Selected_Location` entity; the arc-export
  fixtures that contain it (3 BonaRes, 1 Publisso, 1 PhenoROAM) are edited in the same PR.
