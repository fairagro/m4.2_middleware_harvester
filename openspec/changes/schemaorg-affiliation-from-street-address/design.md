# Design

## Decision: opt-in per repository

The rule "the first segment of the street address is the institute" holds for e!DAL only. Mapper selection and its
settings are repository-level (see `openspec/principles.md`), so the rule is a `schema_org_general` setting in the
pydantic mapper config with an explicit default `false`, not a hidden fallback and not an RDI subclass.

## Segment rule

Same as the existing flat-address fallback: split `streetAddress` on commas, take the first non-empty trimmed segment.
An explicit `schema:affiliation` always wins. A missing `streetAddress`, or one made only of commas and whitespace,
gives no affiliation.

## Rollout

The setting defaults to off, so deployed configs keep working unchanged. fizz/draven set it for e!DAL in the infra PRs
that roll out the next release.
