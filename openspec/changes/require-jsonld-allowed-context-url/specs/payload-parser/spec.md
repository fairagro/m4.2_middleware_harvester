# Spec Delta

## RENAMED Requirements

- FROM: `### Requirement: ParserConfig exposes optional allowed_context_url on type children`
- TO: `### Requirement: ParserConfig requires allowed_context_url on JSON-LD parser types`

## MODIFIED Requirements

### Requirement: ParserConfig requires allowed_context_url on JSON-LD parser types

The system SHALL require `allowed_context_url` on JSON-LD parser type children under the repository sibling `parser:`
block (`parser.jsonld` / `parser.html_jsonld`). Both a single http(s) IRI and a list of IRIs MUST be accepted. Matching
MUST ignore trailing slashes; an `http` pin MUST also accept the same IRI under `https` (the reverse MUST NOT hold).
When the field is unset on a JSON-LD parser type, configuration validation MUST fail with an error that names
`allowed_context_url` and shows an example value. Non-JSON-LD parser types MUST NOT require the field and MUST ignore it
when present.

#### Scenario: Field accepted on parser block

- **WHEN** a repository sets nested `parser.html_jsonld.allowed_context_url` to `"https://schema.org/"`
- **THEN** configuration validation succeeds without a warning and the Html JSON-LD parser uses that allowlisted URL

#### Scenario: List accepted on parser block

- **WHEN** a repository sets `allowed_context_url` under the active JSON-LD parser type child to a YAML list of http(s)
  IRIs
- **THEN** configuration validation succeeds and every payload remote must match one list entry

#### Scenario: Unset on a JSON-LD parser fails validation

- **WHEN** a repository sets `parser.jsonld` or `parser.html_jsonld` without `allowed_context_url`
- **THEN** configuration validation fails with an error naming `allowed_context_url` and an example value

#### Scenario: Not required by non-JSON-LD parsers

- **WHEN** a repository sets a non-JSON-LD parser type (for example `parser.mods_xml`) without `allowed_context_url`
- **THEN** configuration validation succeeds

#### Scenario: Ignored by non-JSON-LD parsers

- **WHEN** a repository sets a non-JSON-LD parser type with `allowed_context_url` present on that child
- **THEN** configuration validation still succeeds and that parser ignores the field

#### Scenario: Shipped configs validate

- **WHEN** any configuration shipped in the repository (`dev_environment/*.yaml`, `charts/harvester/values.yaml`) is
  loaded
- **THEN** configuration validation succeeds
