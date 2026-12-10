# Proposal

## Why

#570: e!DAL creators reach the Search Hub dump with `"affiliation": ""`. e!DAL publishes no `schema:affiliation`; the
institute is only the first part of the address. Since ~2026-10-19 e!DAL writes that address as a structured
`PostalAddress` ("Leibniz Institute of Plant Genetics and Crop Plant Research (IPK), Seeland OT Gatersleben,
Corrensstraße 3" in `streetAddress`), so the flat-address fallback added in 4.0.0 no longer applies. A proper
`affiliation` needs an e!DAL schema change that is planned but not scheduled.

## What Changes

- New `schema_org_general` mapper setting `affiliation_from_street_address` (boolean, default `false`). When it is on
  and a Person has no `schema:affiliation`, the affiliation is the first non-empty comma-separated segment of the
  `PostalAddress` `streetAddress`. `Person.Address` is unchanged.
- With the setting off (default) a `PostalAddress` still gives no affiliation, so other `schema_org_general` RDIs are
  unchanged: for them `streetAddress` is a street ("Corrensstraße 3"), not an organisation.
- The e!DAL entry in `dev_environment/config.all-rdis.yaml` turns the setting on; `docs/mappers/schemaorg.md` documents
  it.
- **Non-goals:** a generic street-address rule; structuring the address further; setting the flag for fizz/draven
  (m4.2_infrastructure, with the release).

## Capabilities

### New Capabilities

- (none)

### Modified Capabilities

- `schemaorg-to-arc-mapping`: Person affiliation may come from a structured street address when the repository opts in.

## Impact

- `middleware/payload` `schema_org_general` mapper, its config model and tests; `docs/mappers/schemaorg.md`;
  `dev_environment/config.all-rdis.yaml`.
- Deployed configs without the setting behave as today; e!DAL ARCs gain the affiliation once fizz/draven set it.
