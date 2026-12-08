# Tasks

## 1. Tests and fix

- [x] 1.1 T1: repro: a plugin yielding two `RecordProcessingError`s and no ARCs leads to a COMPLETED harvest (fails on
      `main` once asserting FAILED)
- [x] 1.2 T2: after the fix the fake ApiClient sees `fail`, not `complete`
- [ ] 1.3 T3: report: `failed_datasets` 2, `harvested_datasets` 0, two dataset issues plus one repository issue
- [ ] 1.4 T4: one ERROR log names RDI and reason; a second repository in the same run completes
- [ ] 1.5 T5: one ARC and one `RecordProcessingError` → COMPLETED (guard)
- [ ] 1.6 T6: no ARCs and only skipped records → COMPLETED

## 2. Verify and close

- [ ] 2.1 T7: dev stack: a fixture sitemap whose pages have no JSON-LD gives a FAILED harvest, from source and container
- [ ] 2.2 Archive after merge
