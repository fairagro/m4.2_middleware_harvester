## 1. Tests and implementation

- [x] 1.1 T1 — reproduces the bug: a non-date `dcterms:issued` is passed raw into `PublicReleaseDate` (fails today)
- [x] 1.2 T2 — a valid `issued` (date-time, bare year) passes through unchanged
- [x] 1.3 T3 — a non-date `issued` falls back to a valid `modified`
- [x] 1.4 T4 — no `issued` and a valid `modified` gives `modified` (covered by the existing
      `test_ckanext_dcat_mapper_release_date_falls_back_to_modified`)
- [x] 1.5 T5 — neither a valid date leaves `PublicReleaseDate` unset
- [x] 1.6 T6 — SRADI arc-export golden files checked, regenerated if they differ

## 2. Close

- [ ] 2.1 Archive this change after merge
