# Tasks

## 1. Tests and implementation

- [x] 1.1 T1: map the sample record (`itemMDChangeDate` 2024-08-13) → `Investigation.SubmissionDate` empty (fails on
      `main`)
- [x] 1.2 T2: same record → Investigation `Comment("Metadata Date")` = `2024-08-13`
- [x] 1.3 T3: no change date → no `Metadata Date` Comment, no SubmissionDate
- [x] 1.4 T4: regenerate PhenoRoam arc-export fixtures (`test_arc_export_fixtures.py` green); update the
      `md_change_date` row in `docs/mappers/phenoroam.md`

## 2. Close

- [x] 2.1 Archive after merge
