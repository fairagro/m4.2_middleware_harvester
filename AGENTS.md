# AGENTS.md - Instructions for AI Assistants

This file contains critical context about the FAIRagro Middleware Harvester project for AI assistants (GitHub Copilot,
Google Antigravity, Claude, etc.).

## 📋 Tech Stack

| Component | Version | Details                                         |
| --------- | ------- | ----------------------------------------------- |
| Python    | 3.12+   | Primary language                                |
| CSW       | 2.0.2   | Source protocol (Catalogue Service for the Web) |
| Docker    | Latest  | Containerization                                |
| uv        | Latest  | Python package manager                          |
| arctrl    | Latest  | ARC manipulation library                        |
| owslib    | Latest  | CSW client library                              |

## 📁 Project Structure

```text
.agents/
└── skills/                # Agent Skills (agentskills.io standard)
    ├── arctrl/            # shared first-party arctrl reference (synced)
    ├── config-wrapper/    # ConfigWrapper / ConfigBase pattern (product-local)
    ├── {review,create,issue}-fixer/  # shared AI review / issue skills
    └── {gh,docker,hadolint,uv}/      # vendor skills (do not hand-edit)

openspec/                  # OpenSpec — spec-driven development
├── config.yaml            # Project context + artifact rules
├── principles.global.md   # Shared foundation (synced from Devinfra)
├── principles.md          # Product overlay (plugin contract, module graph)
├── specs/                 # Current behaviour (source of truth)
└── changes/               # In-flight change proposals

docs/
├── ai_workflow.md         # AI agent workflow documentation
├── ai_review_policy.md    # Shared AI review policy (synced)
├── surface-quality-bar.global.md  # Default path→surface map (synced)
├── surface-quality-bar.md # Product path→surface overlay
└── synced-paths.yaml      # Devinfra sync allowlist (synced; do not hand-edit listed paths)

middleware/
├── harvester/             # Central orchestrator and configuration
│   └── src/middleware/harvester/
│       ├── main.py            # CLI entrypoint
│       ├── orchestrator.py    # Multi-repository harvest loop
│       ├── upload.py          # Plugin stream → API upload
│       ├── reporting.py       # Shared HarvestReport wiring / emit
│       ├── config.py
│       ├── errors.py          # Report formatting helpers
│       └── healthcheck.py
├── contracts/             # Plugin-facing errors, NiceHttpClient, Plugin protocol
├── payload/               # Shared PayloadKind / DataMapper registry (RDF + inspire_general)
├── parsing/               # Shared DiscoveryResult / PayloadParser registry
├── inspire/               # INSPIRE to ARC harvester (Core logic)
│   ├── src/middleware/inspire/
│   │   ├── plugin.py      # Plugin generator (run_plugin AsyncGenerator)
│   │   ├── csw_client.py  # CSW client and ISO 19139 parser
│   │   ├── mapper.py      # INSPIRE to ARC mapping logic
│   │   ├── models.py      # Pydantic domain models (InspireRecord, Contact, etc.)
│   │   ├── config.py      # Configuration model
│   │   └── errors.py      # Custom exceptions
│   └── tests/
│       ├── unit/          # Unit tests for mapper and harvester
│       └── integration/   # Integration tests with real CSW endpoints
└── oai_pmh/               # OAI-PMH / Scythe harvester (shared parsers + mappers)
```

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

**Project-level** (cross-cutting):

- **[`openspec/principles.global.md`](openspec/principles.global.md)** — Shared engineering foundation (synced).
- **[`openspec/principles.md`](openspec/principles.md)** — Harvester product overlay (start here for plugins).
- **[`openspec/specs/error-handling/`](openspec/specs/error-handling/)** — Centralized exception hierarchy and generator
  yielding patterns.
- **[`openspec/specs/demo-environment/`](openspec/specs/demo-environment/)** — One-command local demo environment (mock
  API + harvester).
- **[`openspec/specs/async-concurrency/`](openspec/specs/async-concurrency/)** — `asyncio.to_thread()` for OWSLib,
  JSON-LD parsing, and arctrl mapping on in-process worker threads. Multiprocessing stays out (PyInstaller `--onedir`).
  Concurrent dataset fetching via Semaphore+TaskGroup, `asyncio.gather()` for repositories, `harvest_arcs` for pipelined
  batch uploads.
- **[`openspec/specs/nice-http-client/`](openspec/specs/nice-http-client/)** — `NiceHttpClient` and
  `NiceHttpClientConfig`: shared polite-HTTP wrapper (timeout, retry/backoff, rate limiting, user-agent, optional
  robots.txt) used by all plugins that make direct HTTP requests.
- **[`openspec/specs/skipped-datasets/`](openspec/specs/skipped-datasets/)** — `SkippedRecord` signal type,
  `skipped_datasets` counter in `RepositoryReport`, and `fairagro:skippedDatasets` in the JSON-LD harvest report.

**Harvester** (orchestrator internals):

- **[`openspec/specs/harvester-orchestration/`](openspec/specs/harvester-orchestration/)** — Orchestration loop and
  plugin `AsyncGenerator` contract.
- **[`openspec/specs/harvester-configuration/`](openspec/specs/harvester-configuration/)** — Configuration file
  structure, plugin field typing, and mutual-exclusion validation.
- **[`openspec/specs/otlp-observability/`](openspec/specs/otlp-observability/)** — OTLP tracing via
  `middleware.shared.tracing`; span structure, attribute names, and shutdown contract.
- **[`openspec/specs/harvest-report/`](openspec/specs/harvest-report/)** — How the orchestrator drives `HarvestReport` /
  `RepositoryScope` counting methods (`record_failed` vs `record_repository_issue`) and emits via
  `JsonLdReportSerializer` (vocab `ns/harvest-report/v2/`); contract owned by
  [`m4.2_advanced_middleware_api`](https://github.com/fairagro/m4.2_advanced_middleware_api).
- **[`openspec/specs/liveness-probe/`](openspec/specs/liveness-probe/)** — Kubernetes liveness probe: asyncio heartbeat
  loop (file mtime) + PyInstaller `healthcheck` binary; `heartbeat_path` and `heartbeat_interval` config fields.

**INSPIRE plugin**:

- **[`openspec/specs/csw-harvesting/`](openspec/specs/csw-harvesting/)** — Polling standard CSW endpoints and ISO 19139
  batch fetching logic; lazy Dublin Core fallback for identifier recovery on broken records.
- **[`openspec/specs/csw-retry/`](openspec/specs/csw-retry/)** — Retry with exponential backoff for transient CSW
  failures; `user_agent` forwarding via OWSLib headers.
- **[`openspec/specs/csw-threadpool/`](openspec/specs/csw-threadpool/)** — Per-client bounded `ThreadPoolExecutor` for
  OWSLib calls; `csw_thread_pool_size` config field.
- **[`openspec/specs/csw-xml-hardening/`](openspec/specs/csw-xml-hardening/)** — Explicit hardened lxml parser installed
  as the process default (no entity expansion, DTD loading or network retrieval).
- **[`openspec/specs/inspire-value-bounds/`](openspec/specs/inspire-value-bounds/)** — Configurable validation of
  harvested CSW values on `InspireRecord` (length/list caps, URL schemes, codelists); violating records fail.
- **[`openspec/specs/inspire-to-arc-mapping/`](openspec/specs/inspire-to-arc-mapping/)** — Rules transforming
  InspireRecord to ArcInvestigation/Study/Assay/Protocols.
- **[`openspec/specs/inspire-workflow-execution/`](openspec/specs/inspire-workflow-execution/)** — The INSPIRE plugin
  processing loop.

**Generic / linked-data sources** (sitemap, Solr, Regal, HTML JSON-LD — via `generic:` + shared parsers/mappers):

- **[`openspec/specs/linked-data-harvesting/`](openspec/specs/linked-data-harvesting/)** — Former `linked_data:` plugin
  key removed; migrate to `generic` (`docs/linked_data_to_generic.md`).
- **[`openspec/specs/xml-sitemap-parser/`](openspec/specs/xml-sitemap-parser/)** — XML sitemap protocol; `urlset` /
  `sitemapindex` traversal and deduplication.
- **[`openspec/specs/sitemap-mycore-solr/`](openspec/specs/sitemap-mycore-solr/)** — MyCoRe Solr JSON discovery source;
  Solr pagination, `id`→`/receive/{id}` URL construction.
- **[`openspec/specs/html-jsonld-dataset/`](openspec/specs/html-jsonld-dataset/)** — HTML page scraping and embedded
  JSON-LD extraction.
- **[`openspec/specs/linked-data-dataset-abstraction/`](openspec/specs/linked-data-dataset-abstraction/)** —
  `DiscoveryResult` abstraction (shared parsing).
- **[`openspec/specs/linked-data-mapper/`](openspec/specs/linked-data-mapper/)** — Mapping rdflib `Graph` to ARC
  RO-Crate JSON-LD (`middleware.payload.linked_data_mapper`).
- **[`openspec/specs/regal-jsonld/`](openspec/specs/regal-jsonld/)** — Regal `/find` discovery, inline Regal JSON-LD
  datasets, and Regal→ARC mapping (e.g. PUBLISSO FRL).
- **[`openspec/specs/regal-to-arc-mapping/`](openspec/specs/regal-to-arc-mapping/)** — Regal ResearchData → ARC
  implementation contract; authoritative field rules in [`docs/mappers/regal.md`](docs/mappers/regal.md).

---

## 📝 Key Implementation Details

### External Dependencies

This project depends on `shared` and `api_client` libraries, which are hosted in a separate repository
(`m4.2_advanced_middleware_api`). They are included via `uv` workspace sources pointing to Git.

## 📚 File Modifications Pattern

When editing files:

1. **Always check current state** - Use file viewing tools to see current content.
2. **Review for quality** - Check the VS Code **Problems** tab.
3. **Format and test after changes** - Run `uv run ruff format middleware/` to auto-format, then `uv run pytest` to
   verify.

---

**Last Updated**: 2026-09-08 **Maintainer Notes**: This repository is the standalone Middleware Harvester. It is
decoupled from the main Middleware API. Spec-driven development uses [OpenSpec](https://github.com/Fission-AI/OpenSpec).
Shared AI review / agent stack is synced from Devinfra Wave A (see issue #167).
