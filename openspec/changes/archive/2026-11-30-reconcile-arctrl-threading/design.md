# Design

## Context

See proposal.md for why the documents disagree. Production linked-data mapping already calls `asyncio.to_thread` on one
shared mapper. arctrl 3.2.1 is Fable-transpiled Python (`fable_library`); the lockfile has no pythonnet. PyInstaller
`--onedir` still rules out `multiprocessing`.

## Goals / Non-Goals

**Goals:**

- Make `async-concurrency` and `linked-data-mapper` state the same threading rule.
- Retire the pythonnet rationale in design decisions 8 and 9 without changing the no-multiprocessing conclusion.

**Non-Goals:**

- Moving INSPIRE mapping onto worker threads.
- Adding a thread-safety proof beyond the existing concurrent `map_graph` tests.

## Decisions

1. **Allow arctrl on in-process worker threads.** Rewrite `openspec/specs/async-concurrency/design.md` decision 9 so ARC
   construction and `ToROCrateJsonString()` may run on `asyncio` worker threads. Alternative rejected: serialize all
   mapping on the event loop and pull linked-data mapping back off `to_thread`. That would contradict production and the
   linked-data spec.

2. **Keep multiprocessing forbidden for the onedir reason only.** Rewrite decision 8 so it no longer cites a pythonnet /
   .NET bridge. The remaining reasons are IPC cost, the PyInstaller `--onedir` constraint, and sharing one asyncio loop
   across repositories.

3. **Call-scoped mapper state stays the guard.** Do not change the StableGraph rule.
   `test_concurrent_map_graph_on_shared_mapper_does_not_cross_talk` remains the regression check. No new test is
   required for this documentation change.

4. **Point AGENTS.md at the reconciled rule.** Extend the `async-concurrency` bullet so it no longer reads as
   “`to_thread` is only for OWSLib”. State that arctrl may run on those worker threads and that multiprocessing stays
   out.

## Risks / Trade-offs

- **[No formal arctrl thread-safety guarantee]** → Keep mutable mapper state call-scoped. The concurrent map tests catch
  cross-talk for Schema.org and Regal. A future INSPIRE `to_thread` change must follow the same rule.

## Migration Plan

Docs and specs only. No runtime rollback. Archive folds the delta requirements into the main specs and the design edits
land in the same change’s apply step.
