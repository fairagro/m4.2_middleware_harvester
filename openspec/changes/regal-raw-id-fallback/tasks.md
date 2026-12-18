## 1. Tests and implementation

- [x] 1.1 T1 — http raw `@id`, no DOI: mapped, not refused (reproduces the bug)
- [x] 1.2 T2 — identifier, `Output [URI]` and `Landing Page` from the raw `@id`
- [x] 1.3 T3 — `urn:` raw `@id`: no `Landing Page`
- [x] 1.4 T4 — raw `@id` + DOI: DOI identifier and DOI `Output [URI]` unchanged
- [x] 1.5 T5 — warning emitted for a raw `@id`
- [ ] 1.6 T6 — `frl:` / base-URL records unchanged; no `@id` and no DOI still refused
- [ ] 1.7 `docs/mappers/regal.md` Investigation identifier rule gets the raw-`@id` step

## 2. Close

- [ ] 2.1 Archive this change after merge
