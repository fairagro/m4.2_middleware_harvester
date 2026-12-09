# Tasks

## 1. Tests and fix

- [ ] 1.1 T1: a minimal geographic INSPIRE record with a bounding box maps with no `Output [Sample Name]` in Spatial
      Sampling, no Input column in Data Acquisition and no `#Sample_Selected_Location`; parameters kept (repro; fails
      on `main`)
- [ ] 1.2 T2: the same for a minimal Regal record with recording location and coordinates
- [ ] 1.3 T3: the same for a minimal PhenoROAM record with a complete bbox
- [ ] 1.4 T4: a record without spatial information has no Spatial Sampling table and no Data Acquisition Input
- [ ] 1.5 Update `docs/mappers/inspire.md` and `docs/mappers/regal.md`; edit the 5 arc-export fixtures that contain
      `#Sample_Selected_Location` (arctrl round trip, CI `ARC export fixtures`)

## 2. Close

- [ ] 2.1 Archive after merge
