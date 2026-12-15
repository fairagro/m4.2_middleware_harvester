# Tasks

## 1. Tests and implementation

- [x] 1.1 T1: minimal ISO XML without `gmd:extent`, real OWSLib parse → `IsoParser` returns a record, no
      `spatial_extent` (fails on `main`)
- [x] 1.2 T2: same XML with a bounding box → four values, west/south/east/north
- [x] 1.3 T3 (covered by the existing no-spatial-info mapper test): mapping the T1 record → no `Bounding Box` parameter
- [ ] 1.4 T4 (manual, in the PR): source harvest of the ZALF test CSW before/after — `bbox` failures 12 → 0; count
      affected records on the prod ZALF, GDI-DE (DWD) and Thünen CSWs

## 2. Close

- [ ] 2.1 Archive after merge
