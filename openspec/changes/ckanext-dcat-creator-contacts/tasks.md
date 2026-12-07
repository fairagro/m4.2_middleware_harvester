# Tasks

## 1. dcterms:creator → ARC contacts

- [ ] 1.1 T1 (reproduces #528): a `foaf:Person` creator with name and mbox becomes an `author` contact with given name,
      family name and e-mail (no `mailto:`).
- [ ] 1.2 T2: a creator without `foaf:mbox` has no e-mail.
- [ ] 1.3 T3: a one-word creator name gives `Comment("Creator Organization")`, no contact, and the record maps.
- [ ] 1.4 T4: a dataset without `dcterms:creator` has no contacts.
- [ ] 1.5 Update the Contacts row in `docs/mappers/ckanext-dcat.md`.
- [ ] 1.6 T5 (manual): map the live SRADI export on main and on the branch; all datasets map, creators show as contacts
      or `Creator Organization` comments.

## Workflow follow-up

- Archive the change after merge so the delta lands in the main spec.
