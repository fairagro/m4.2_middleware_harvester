# Spec Delta

## ADDED Requirements

### Requirement: Concurrent map_graph may call arctrl on worker threads

Concurrent `map_graph` on one shared mapper MUST be allowed to construct and serialise ARC objects on the worker threads
that run those calls. That path MUST NOT be treated as a violation of an event-loop-only arctrl rule.

#### Scenario: Shared mapper maps two graphs on worker threads

- **WHEN** one mapper instance maps two graphs concurrently on worker threads
- **THEN** each call constructs and serialises its own ARC on its worker thread, and each result MUST reflect only its
  own graph
