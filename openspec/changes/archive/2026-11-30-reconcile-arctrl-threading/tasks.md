# Tasks

## 1. Specs and design notes

- [x] 1.1 Rewrite `openspec/specs/async-concurrency/design.md` decisions 8 and 9 so multiprocessing stays forbidden for
      the PyInstaller `--onedir` reason only, and arctrl may run on in-process worker threads. Verify neither decision
      mentions pythonnet or an event-loop-only arctrl rule.
- [x] 1.2 Apply the delta requirements into `openspec/specs/async-concurrency/spec.md` and
      `openspec/specs/linked-data-mapper/spec.md` only at archive time. Until then, verify
      `openspec validate reconcile-arctrl-threading --strict` passes.

## 2. Generated Compose env

- [x] 2.1 Remove the tracked `.devcontainer/.env` symlink from the index and verify
      `git check-ignore -v .devcontainer/.env` matches `.gitignore`. The generated worktree file stays; do not commit
      its contents.

## 3. AGENTS note

- [x] 3.1 Update the `async-concurrency` bullet in `AGENTS.md` so it states arctrl may run on those worker threads and
      multiprocessing stays out. Verify the bullet no longer reads as `to_thread` being limited to OWSLib and JSON-LD
      parsing.

## Workflow follow-up

- Archive the change after review, so the delta requirements land in the main specs.
