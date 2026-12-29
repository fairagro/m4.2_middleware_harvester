# AGENTS.md - Instructions for AI Assistants

This file contains critical context about the FAIRagro Middleware Harvester project for AI assistants (GitHub Copilot,
Google Antigravity, Claude, etc.).

Do not hand-edit the vendor skills in `.agents/skills/{gh,docker,hadolint,uv}/`.

## 🔧 Important Commands

### Always use `uv` for Python

```bash
# Run tests
uv run pytest middleware/ -v

# Quality checks (synced: ruff.toml, mypy.ini, .pylintrc — see docs/quality.md).
# Path overlays: `.devcontainer/product.env` (`MYPYPATH`, `PYLINT_SOURCE_ROOTS`);
# `scripts/run-quality-cli.sh` / `./scripts/quality-*.sh` load them when unset.
# After editing `product.env`, recreate the Dev Container (compose `env_file` is snapshotted
# at create). A stale `MYPYPATH` (missing a new `middleware/*/src`) makes mypy fail with
# "Source file found twice under different module names". Soft-load will not override a
# set-but-stale value — `unset MYPYPATH PYLINT_SOURCE_ROOTS` then re-run the hook, or
# rebuild the container so `product.env` is re-injected.
uv run ruff format --check --config ruff.toml middleware/
uv run ruff check --config ruff.toml middleware/
bash scripts/run-quality-cli.sh mypy --config-file mypy.ini middleware/
bash scripts/run-quality-cli.sh pylint \
  --rcfile .pylintrc \
  --extension-pkg-allow-list=lxml \
  middleware/inspire middleware/harvester middleware/payload middleware/contracts middleware/generic middleware/parsing middleware/oai_pmh
uv run bandit -r middleware/ -c .bandit -ll

# Or wrap commit-stage pre-commit hooks:
./scripts/quality-fix.sh
./scripts/quality-check.sh

# Install/Update all dependencies
uv sync --dev --all-packages

# Agent GitHub CLI — not part of the root uv workspace
uv run --project scripts/ai m42-ai --help
```

Note: Cursor Source Control may skip git hooks (≥3.15.6: forces `core.hooksPath=/dev/null`). Dev Container `remoteEnv`
prepends `scripts/bin` so SCM uses `scripts/bin/git`, which strips that pin. Terminal `git` is unaffected. Remove once
Cursor fixes [forum #167719](https://forum.cursor.com/t/167719).

### Execution

```bash
uv run python -m middleware.harvester.main -c config.yaml
```

### Registry retry (existing release)

Re-push Docker/Helm for an **existing** git tag (no new semver): Actions → **Registry Retry**
(`.github/workflows/registry-retry.yml`). Tag picker: `gh release list`. Contract: [`docs/ci.md`](docs/ci.md)
(`reusable-registry-retry.yml`).

### OpenSpec

```bash
# List current specs / active changes
openspec list --specs
openspec list

# Validate
openspec validate --specs
```

In Cursor chat: `/opsx-propose`, `/opsx-apply`, `/opsx-archive`, `/opsx-explore`, `/review-fixer`, `/create-issue`,
`/issue-fixer`. In GitHub Copilot: the same via `.github/prompts/` (`opsx-*.prompt.md`,
`{review,create,issue}-fixer.prompt.md`).

## Architecture & Design

**Read [`openspec/principles.global.md`](openspec/principles.global.md) then
[`openspec/principles.md`](openspec/principles.md) first.** Shared foundation plus harvester plugin contract, module
dependency rules, values, and constraints. Do not restate what is there. For AI review triage path maps, see
[`docs/surface-quality-bar.global.md`](docs/surface-quality-bar.global.md) and the product overlay
[`docs/surface-quality-bar.md`](docs/surface-quality-bar.md). Synced Devinfra allowlist:
[`docs/synced-paths.yaml`](docs/synced-paths.yaml) (do not hand-edit those paths — fix upstream).

Before generating or modifying code, read the relevant OpenSpec domains under `openspec/specs/`. For new work, prefer
`/opsx-propose` so changes land as deltas in `openspec/changes/` and are archived into main specs.

List the specs with `openspec list --specs`. Regal mapping field rules are authoritative in
[`docs/mappers/regal.md`](docs/mappers/regal.md).

---

**Last Updated**: 2026-09-08 **Maintainer Notes**: This repository is the standalone Middleware Harvester. It is
decoupled from the main Middleware API. Spec-driven development uses [OpenSpec](https://github.com/Fission-AI/OpenSpec).
Shared AI review / agent stack is synced from Devinfra Wave A (see issue #167).
