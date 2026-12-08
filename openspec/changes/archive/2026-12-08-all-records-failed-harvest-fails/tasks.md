# Tasks

## 1. Tests and fix

- [x] 1.1 T1: repro: a plugin yielding two `RecordProcessingError`s and no ARCs leads to a COMPLETED harvest (fails on
      `main` once asserting FAILED)
- [x] 1.2 T2: after the fix the fake ApiClient sees `fail`, not `complete`
- [x] 1.3 T3: report: `failed_datasets` 2, `harvested_datasets` 0, two dataset issues plus one repository issue
- [x] 1.4 T4: one ERROR log names RDI and reason; a second repository in the same run completes
- [x] 1.5 T5: one ARC and one `RecordProcessingError` → COMPLETED (guard)
- [x] 1.6 T6: no ARCs and only skipped records → COMPLETED

## 2. Verify and close

- [x] 2.1 T7: a fixture sitemap whose pages have no JSON-LD gives a FAILED harvest: run from source (338 maintenance
      pages, real plugin + fake API client); container run skipped
- [x] 2.2 Archive after merge
