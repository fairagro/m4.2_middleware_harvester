# Tasks

## 1. Tests and implementation (one test, then the minimal code)

- [x] 1.1 T1: e!DAL page with a landing-URL `source_url` and `dataset_url` → `doi_org_10_5447_ipk_2011_0` (fails on
      main)
- [x] 1.2 T2: same graph, two different `source_url` values → same identifier
- [x] 1.3 T3: without `schema:url` → `sameAs` → `@id` → DOI, in order
- [x] 1.4 T4: no URL and no DOI → "no stable identifier" error
- [x] 1.5 T5: default / `source_url` → identifier unchanged (regression)
- [x] 1.6 T6: config validation rejects an unknown `identifier_source` value
- [x] 1.7 T7: graph with several Datasets unaffected by the setting
- [x] 1.8 T8: golden file — e!DAL arc-export crate regenerated from a landing URL with `dataset_url` is byte-identical
      to `edal/10_5447_ipk_2011_0`

## 2. Close

- [x] 2.1 Document `identifier_source` in the mapper/config docs; quality checks green
- [ ] 2.2 Archive this change after merge
