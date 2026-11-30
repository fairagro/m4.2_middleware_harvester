# Proposal

## Why

`async-concurrency` design decision 9 still says arctrl construction and `ToROCrateJsonString()` must stay on the
event-loop thread because of a pythonnet / .NET bridge. That bridge is gone: arctrl 3.2.1 is Fable-transpiled Python.
`linked-data-mapper` already requires concurrent `map_graph` on worker threads via `asyncio.to_thread`, and that path
builds and serializes ARC objects. The two documents disagree, so later INSPIRE offload work has no authoritative rule.

## What Changes

- Allow arctrl calls (object construction and `ToROCrateJsonString()`) on asyncio worker threads inside the same OS
  process.
- Keep multiprocessing forbidden. Replace the pythonnet rationale with the existing PyInstaller `--onedir` constraint.
- State that mapper state which would cross-talk across concurrent calls stays call-scoped. The existing concurrent
  `map_graph` tests remain the regression guard.
- Note the retired event-loop-only constraint in `AGENTS.md`.

No runtime behaviour change. Production linked-data mapping already runs on `asyncio.to_thread`.

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `async-concurrency`: add the requirement that in-process worker threads may run arctrl, and that multiprocessing stays
  forbidden without a pythonnet rationale.
- `linked-data-mapper`: state that concurrent `map_graph` on worker threads includes arctrl construction and
  serialisation, and that this is the threading contract (not an exception to an event-loop-only rule).

## Impact

- Specs and design notes: `openspec/specs/async-concurrency/`, `openspec/specs/linked-data-mapper/`.
- `AGENTS.md` async-concurrency bullet.
- Stop tracking `.devcontainer/.env`. It is a generated copy of `versions.env` and already covered by `.gitignore`; the
  tracked symlink is leftover. Same PR, no separate change.
- Non-goals: reverting linked-data `to_thread`, introducing multiprocessing, proving a broader thread-safety theorem, or
  changing INSPIRE mapping to `to_thread` in this change.
