## 1. Tests and implementation

- [x] 1.1 T1 — POLYGON gives a Study `Spatial Sampling` `Bounding Box` (golden)
- [x] 1.2 T2 — POINT gives a degenerate box
- [x] 1.3 T3 — MULTIPOLYGON and several literals give one box covering all
- [x] 1.4 T4 — WKT over the cap: placeholder comment and box
- [x] 1.5 T5 — no WKT or `EMPTY`: no table, no warning
- [x] 1.6 T6 — unparsable WKT: warning, no box, dataset harvested
- [x] 1.7 T7 — EPSG:4326 prefix: warning, no box; CRS84 prefix: box
- [x] 1.8 T8 — out-of-range coordinate: warning, no box
- [ ] 1.9 T9 — SRADI arc-export fixtures regenerated; source and container run, API dump has `spatialCoverage`

## 2. Close

- [x] 2.1 Archive this change after merge

Note: 1.9 (source vs container run and the API dump `spatialCoverage` check) was not done at archive time and is tracked as a follow-up. The regenerated SRADI fixtures passed the CI `arc-export` gate (#777).
