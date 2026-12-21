# Tasks

## 1. Require the allowlist

- [x] 1.1 Test: `jsonld` parser config without `allowed_context_url` fails validation naming the field
- [x] 1.2 Test: same for `html_jsonld`
- [x] 1.3 Test: pinned `jsonld` / `html_jsonld` config loads and logs no warning
- [x] 1.4 Test: non-JSON-LD parser without the field still loads
- [x] 1.5 Test: every YAML config shipped in the repo validates (pin sradi in `config.all-rdis.yaml`)

## 2. Validation and follow-up

- [x] 2.1 `uv run ruff format middleware/` and
      `uv run pytest middleware/parsing middleware/harvester middleware/generic`
- [ ] 2.2 Archive the change after merge
