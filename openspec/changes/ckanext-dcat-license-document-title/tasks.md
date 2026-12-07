# Tasks

## 1. Blank LicenseDocument licences

- [x] 1.1 T1 (reproduces the bug): a distribution with a blank `dct:LicenseDocument` (`dct:title` "Other (Not Open)",
      `dct:identifier` "other-closed") gives licence text "Other (Not Open)" and no licence Comment.
- [x] 1.2 T2: the same licence on the dataset itself.
- [x] 1.3 T3: identifier only gives "other-closed".
- [x] 1.4 T4: a blank node with neither title nor identifier keeps the ARCtrl default.
- [x] 1.5 T5: an IRI licence plus a blank-node licence are unique-sorted and joined with `"; "`.
- [x] 1.6 Update the licence row in `docs/mappers/ckanext-dcat.md`.
- [ ] 1.7 T6 (manual): dev harvest of the live SRADI export; no ARC whose source has a titled licence keeps the ARCtrl
      default.

## Workflow follow-up

- Archive the change after merge so the delta lands in the main spec.
