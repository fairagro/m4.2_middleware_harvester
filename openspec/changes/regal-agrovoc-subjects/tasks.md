## 1. Tests and implementation

- [x] 1.1 T1 — one AGROVOC subject → `subject [http://aims.fao.org/aos/agrovoc/c_158]` with its prefLabel as text
- [x] 1.2 T2 — same input → `Keywords` and `keyword [...]` comments unchanged
- [x] 1.3 T3 — ad-hoc, GND and DDC subjects → no `subject [` comment
- [x] 1.4 T4 — AGROVOC URI repeated → exactly one subject comment
- [x] 1.5 T5 — AGROVOC subject without a label → no subject comment, keyword comment unchanged
- [x] 1.6 T6 — `https://` AGROVOC URI → subject comment with the URI as the source has it
- [x] 1.7 T7 — `docs/mappers/regal.md` subject row updated

## 2. Close

- [ ] 2.1 Archive this change after merge
