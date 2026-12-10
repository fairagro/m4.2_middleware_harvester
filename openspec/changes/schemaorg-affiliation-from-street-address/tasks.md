# Tasks

## 1. Tests and fix

- [x] 1.1 T1: with `affiliation_from_street_address` on, a Person with no affiliation and a `PostalAddress` whose
      `streetAddress` starts with the institute gets that first segment as affiliation; address unchanged (repro #570;
      fails on `main`)
- [x] 1.2 T2: with the setting off (default), the same Person has no affiliation
- [x] 1.3 T3: with the setting on, an explicit `schema:affiliation` wins
- [ ] 1.4 T4: with the setting on, a missing `streetAddress` or one of only commas/whitespace gives no affiliation
- [ ] 1.5 T5: the e!DAL entry in `dev_environment/config.all-rdis.yaml` loads with the setting on
- [ ] 1.6 Update `docs/mappers/schemaorg.md` (affiliation row, setting)

## 2. Close

- [ ] 2.1 Archive after merge
