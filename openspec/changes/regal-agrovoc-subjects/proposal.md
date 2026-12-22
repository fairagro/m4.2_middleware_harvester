## Why

The API adds a per-RDI default AGROVOC subject (api#769) unless the ARC already has an Investigation comment
`subject [<URI>]` for that URI. Publisso research data carries real AGROVOC subjects (64 of 92 records), but the Regal
mapper writes them only as `keyword [<URI>]`, which the API and the catalog do not read as subjects (#772).

## What Changes

- For each `dcterms:subject` whose URI is an AGROVOC concept (`http://` or `https://aims.fao.org/aos/agrovoc/`) and that
  has a prefLabel, the Investigation gets a comment `subject [<URI>]` with the prefLabel as text.
- The URI is kept exactly as the source has it; each URI appears once per ARC.
- The existing `Keywords` and `keyword [...]` comments do not change.
- `docs/mappers/regal.md` subject row states the new comment.

## Capabilities

### Modified Capabilities

- `regal-to-arc-mapping`: AGROVOC subjects become Investigation `subject [<URI>]` comments.

## Non-goals

- No label → URI lookup (INSPIRE/BonaRes is a separate change).
- No change to other mappers.
- No AGROVOC OntologySourceReference from the mapper; the API adds it with its default.
- No removal of `keyword [<URI>]` (#604).

## Impact

- `middleware/payload` Regal mapper and its tests; `docs/mappers/regal.md`.
- Publisso ARCs with AGROVOC subjects gain `subject [...]` comments; all other output is unchanged.
