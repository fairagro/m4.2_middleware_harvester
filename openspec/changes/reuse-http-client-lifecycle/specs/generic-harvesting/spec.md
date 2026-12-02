# Spec Delta

## ADDED Requirements

### Requirement: Count and harvest share one client and protocol

When a harvest requests an expected dataset count and then runs that same plugin, both calls MUST share one HTTP client
and one Protocol instance. Data the Protocol cached while computing the count MUST remain available to discovery.
Closing the harvest generator without iterating it MUST close that client.

#### Scenario: Cached first page is not fetched again

- **WHEN** the Protocol caches its first result page while computing the expected count, and the harvest then discovers
  records
- **THEN** discovery MUST use that cached page and MUST NOT request it a second time

#### Scenario: Count failure does not leak the client

- **WHEN** computing the expected count raises
- **THEN** `get_expected_datasets()` returns `None`, the client opened for that attempt is closed, and a following run
  MUST still be able to harvest

#### Scenario: Unused count client is closed

- **WHEN** the expected count succeeds and the harvest generator is closed before it yields
- **THEN** the shared client is closed
