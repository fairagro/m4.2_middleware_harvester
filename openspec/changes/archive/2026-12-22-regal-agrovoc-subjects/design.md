## Context

The API (api#769) recognises harvested subjects only by the Investigation comment name `subject [<URI>]`; it ignores
`keyword [...]`. The Regal mapper already reads `dcterms:subject` URI and prefLabel pairs for the keyword comments.

## Decisions

- Reuse the subject pairs the mapper already reads; add the subject comments next to the keyword comments.
- AGROVOC = URI prefix `http(s)://aims.fao.org/aos/agrovoc/`; no lookup, no network.
- URI copied unchanged; the API compares scheme and host case-insensitively.
- `subject [...]` and `keyword [...]` names never collide, so ARCtrl's unique-comment-name rule holds.

## Risks

- None beyond the added comments: the same URIs are already in the ARC as `keyword [<URI>]`.
