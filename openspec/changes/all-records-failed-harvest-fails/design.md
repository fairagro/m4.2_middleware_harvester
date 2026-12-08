# Design

## Context

See proposal.md - Why. The upload path already fails the API harvest when a repository-level error was recorded (#546):
the filtered ARC stream raises after the plugin stream ends, so the API client fails the harvest instead of completing
it.

## Decisions

- **Reuse the #546 mechanism**: at stream end, if no ARC was submitted and at least one record failure was recorded,
  raise a repository-level failure the same way, because it already gives FAILED status, one ERROR log and continuation
  of other repositories without a second code path. Alternative (fail the harvest by hand around the API client) was
  rejected for #546 already.
- **Fixed rule, no ratio**: "0 submitted ARCs and ≥ 1 record failure", because it needs no threshold or config; a ratio
  can be added later without changing this rule.

## Risks / Trade-offs

- [A source where most, not all, records fail still completes] → accepted; a ratio is a separate change.
- [Count is of ARCs submitted by the plugin, not accepted by the API] → a run where the API rejects every ARC still
  completes; out of scope.
