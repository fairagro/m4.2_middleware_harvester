# Design

## Context

See proposal.md for why the count and the harvest each open a client. The orchestrator calls `run()` (creating the
generator only), then `get_expected_datasets()`, then iterates. An unstarted async generator does not run its body on
`aclose()`, so a client opened in `get_expected_datasets()` is not closed by code inside `run()`.

MyCoRe Solr and REST already cache the first page on the Protocol instance. DCAT-AP does not. PubPlant returns `None`
without a request because a full download must not happen twice.

## Goals / Non-Goals

**Goals:**

- One `NiceHttpClient` and one Protocol for the count and the harvest that follows on that plugin.
- Keep the orchestrator call order and `expected_datasets` semantics.
- Close the client if the count raises, and if the generator is closed before it yields.

**Non-Goals:**

- A first-page cache for DCAT-AP. That catalog page can still be fetched twice.
- INSPIRE `CSWClient` and OAI-PMH.
- Holding the discovery stream on the plugin.

## Decisions

1. **Keep the session on the plugin, not in the orchestrator.** `get_expected_datasets()` opens the client and Protocol
   only when `run()` has already created a pending harvest. `run()` returns a small async iterator whose `aclose()`
   closes that session even when the body never started. Alternative rejected: open the client inside `run()` before the
   first yield. The count is requested before iteration, so that client would not exist yet. Alternative rejected: teach
   the orchestrator a new `close()` method. The generator it already closes can own that cleanup.

2. **A failed count drops the session.** On exception, close the client, clear the Protocol, return `None`. The same
   pending harvest then opens a new client when iterated. Alternative rejected: keep the failed client for `run()`. The
   caller must not harvest on a client whose setup failed midway.

3. **A count with no pending harvest stays self-contained.** Unit calls to `get_expected_datasets()` without `run()`
   open and close a client as they do today. Reuse applies only to the orchestrator order (generator created, then
   count, then iteration).

4. **Do not add caches.** Solr and REST keep their existing first-page fields; sharing the Protocol instance makes those
   fields survive. DCAT-AP is unchanged.

## Risks / Trade-offs

- **[Client left open if `run()` is never called after a successful count]** → Reuse only when a pending harvest exists.
  Direct count calls close before return.
- **[DCAT-AP still fetches the first catalog page twice]** → Accepted. A new cache is a separate change.
- **[Custom iterator instead of a bare async generator]** → `aclose()` must match what the orchestrator already calls.
  Tests cover close-without-iteration, count failure, and a single Solr or REST first-page fetch.

## Migration Plan

Runtime only. No config or data migration. Rollback is returning to one client per call.
