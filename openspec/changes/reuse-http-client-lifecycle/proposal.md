# Proposal

## Why

`GenericPlugin.get_expected_datasets()` and `run()` each open a `NiceHttpClient` and a new Protocol. The orchestrator
asks for the count before it iterates `run()`, so the count Protocol is closed first. MyCoRe Solr and REST cache the
first page on that instance, then the harvest downloads the same page again and fetches `robots.txt` a second time.

## What Changes

- Use one `NiceHttpClient` and one Protocol instance for `get_expected_datasets()` and the following `run()` on that
  plugin.
- Keep `expected_datasets` semantics: a Protocol count is still passed to `harvest_arcs`, and a count failure still
  becomes `None` so the harvest can run.
- Leave the orchestrator call order as it is. The plugin holds the open client across that gap and closes it when the
  harvest generator finishes or is closed without iteration.
- Update the PubPlant expected-count requirement so it no longer says the two calls use separate Protocol instances. It
  still returns `None` without downloading the array.

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `generic-harvesting`: one client and one Protocol cover the expected-count call and the following harvest run. Count
  failure still returns `None`.
- `pubplant-json-array-protocol`: expected count stays unknown and still does not fetch the array. The rationale no
  longer depends on a discarded Protocol instance.

## Impact

- `middleware/generic` `GenericPlugin` lifecycle, plus tests that assume a fresh Protocol per call.
- Specs: `openspec/specs/generic-harvesting/`, `openspec/specs/pubplant-json-array-protocol/`.
- Non-goals: changing `expected_datasets` meaning for `harvest_arcs`; changing the orchestrator to call count inside
  `run()`; sharing a client across repositories; INSPIRE `CSWClient` or OAI-PMH (OAI already returns `None`); adding a
  first-page cache to DCAT-AP; holding the full discovery stream just to skip one count request.
