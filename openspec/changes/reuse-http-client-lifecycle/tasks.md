# Tasks

## 1. Shared client and protocol

- [x] 1.1 Add a pending-harvest iterator on `GenericPlugin` so `get_expected_datasets()` and the following `run()` share
      one `NiceHttpClient` and one Protocol, per `design.md`. A raised count closes that client and returns `None`;
      `aclose()` before the first yield closes a successful count's client. Verify with unit tests: a Solr or REST first
      page is fetched once across count and discovery, a count exception still lets the same harvest run, and
      close-without-iteration leaves no open client.

## 2. PubPlant count note

- [x] 2.1 Update the PubPlant `get_expected_count` docstring so it no longer says count and harvest use separate
      Protocol instances. Verify the existing test still returns `None` without an HTTP request.

## Workflow follow-up

- Archive the change after review so the delta requirements land in the main specs.
