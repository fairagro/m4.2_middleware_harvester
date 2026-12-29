# jsonld-context-loader Specification

## Purpose

Shared remote JSON-LD context resolution for PayloadParsers: operator-pinned allowlist of context IRIs, polite HTTP
fetch on cache miss, bounded process-lifetime document cache including transitive `@import` targets, so `graph.parse`
never performs uncached network context loads.

## Requirements

### Requirement: Pinned context URL allowlist on parser config

JSON-LD parser types require `parser.allowed_context_url` (see `payload-parser`): either a single http(s) IRI string or
a list of http(s) IRI strings. Every remote `@context` / `@import` string on the payload (alone or as entries in a
`@context` list) MUST match one allowlisted IRI after trailing-slash normalisation; inline object contexts remain
allowed. When an allowlist entry uses the `http` scheme, the same IRI under `https` MUST also be accepted; an `https`
allowlist entry MUST NOT accept `http`. Relative or non-http(s) references MUST fail.

#### Scenario: Remote context without client fails

- **WHEN** an allowlisted remote `@context` must be resolved and `client` is null
- **THEN** parse fails indicating an HTTP client is required (without a silent network fetch)

#### Scenario: Configured URL accepted

- **WHEN** `allowed_context_url` is `https://example.org/context.json` and the payload `@context` is that same string
- **THEN** parse may proceed using the shared context loader

#### Scenario: Trailing-slash variant accepted

- **WHEN** `allowed_context_url` is `https://schema.org/` and the payload `@context` is `https://schema.org`
- **THEN** parse may proceed using the shared context loader

#### Scenario: http allowlist accepts https payload

- **WHEN** `allowed_context_url` is `http://schema.org` and the payload `@context` is `https://schema.org/`
- **THEN** parse may proceed using the shared context loader

#### Scenario: https allowlist rejects http payload

- **WHEN** `allowed_context_url` is `https://schema.org/` and the payload `@context` is `http://schema.org`
- **THEN** parse fails without fetching the payload URL

#### Scenario: Context list with allowlist accepted

- **WHEN** `allowed_context_url` is a list including `https://schema.org/` and `https://bioschemas.org/` and the payload
  `@context` is that same pair of remote strings
- **THEN** parse may proceed and both remotes are resolved through the shared loader

#### Scenario: Wrong URL rejected

- **WHEN** `allowed_context_url` is set and the payload `@context` is a different remote URL
- **THEN** parse fails without fetching the payload URL

### Requirement: Process-lifetime cache and polite fetch

The system SHALL fetch remote context documents via the polite HTTP client only on a process-lifetime cache miss for
that URL, and SHALL reuse the cached document for later parses in the same process. Transitive `@import` documents
discovered while resolving a root context SHALL also be fetched on miss and cached by URL. Cache hits MUST NOT perform
HTTP. The process-lifetime document cache MUST be bounded by the top-level harvester config field
`jsonld_context_cache_max_entries` (positive integer; default 64) so cached documents cannot grow memory without limit;
when full, the least-recently-used entries MUST be evicted.

#### Scenario: Second parse uses cache

- **WHEN** two records in one process both reference the same remote context URL
- **THEN** the root context document is fetched at most once

#### Scenario: Import documents cached

- **WHEN** the root context document contains `@import` of another http(s) document
- **THEN** that import is fetched on first miss and served from cache on later resolves without a second HTTP GET

#### Scenario: Cache evicts when over cap

- **WHEN** more distinct context URLs are resolved in one process than `jsonld_context_cache_max_entries`
- **THEN** older entries are evicted and a later resolve of an evicted URL may fetch again

#### Scenario: Cache size configured at harvest startup

- **WHEN** the harvester loads config with `jsonld_context_cache_max_entries: 8`
- **THEN** the shared context-document cache retains at most 8 entries for that process

### Requirement: No uncached rdflib context network during parse

After the shared loader has populated the cache for the needed URLs, JSON-LD `graph.parse` for `jsonld` and
`html_jsonld` MUST NOT trigger an additional uncached network retrieval of context documents.

#### Scenario: Parse does not bypass the cache

- **WHEN** a payload uses a remote `@context` and the cache already holds that document
- **THEN** completing parse does not issue a new HTTP GET for that context URL
