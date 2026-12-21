# Proposal

Issue: #784

## Why

When `allowed_context_url` is unset on a `jsonld` or `html_jsonld` parser, the harvester fetches any absolute http(s)
`@context` / `@import` IRI the source names (redirects followed). A malicious or broken source can then make the
harvester request cluster-internal or cloud-metadata addresses. Config load has warned about this since the allowlist
was introduced; every deployed configuration already pins the field, so the warning period can end.

## What Changes

- **BREAKING (config):** `allowed_context_url` becomes required on `parser.jsonld` and `parser.html_jsonld`. A missing
  value fails config validation with an error that names the field and shows an example value. The unpinned warning is
  removed.
- Non-JSON-LD parser types are unchanged.
- In-repo configs are pinned (`dev_environment/config.all-rdis.yaml` sradi entry: `https://www.w3.org/ns/dcat#`).

Non-goals: denying private/link-local IPs or cross-host redirects in the context loader; changing the matching rules
(trailing slash, `http` → `https`); changes to deployment values (all environments already pin the field).

## Capabilities

### New Capabilities

_(none)_

### Modified Capabilities

- `payload-parser`: `allowed_context_url` is required (not optional) on JSON-LD parser type children; unset fails
  validation instead of warning.

## Impact

- `middleware/parsing` (`ParserConfig` validation) and its tests; tests that build unpinned JSON-LD parser configs.
- `dev_environment/config.all-rdis.yaml`.
- Operators with an unpinned JSON-LD parser must add `allowed_context_url` before upgrading (release note).
