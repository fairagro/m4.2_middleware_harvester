# RDF/XML Parser

## Purpose

Shared PayloadParser in `middleware.parsing` that turns inline RDF/XML bytes or text into an `rdf_graph` ParsedPayload
for any plugin that discovers RDF/XML without a second HTTP fetch.

## Requirements

### Requirement: Provide an inline RDF/XML PayloadParser producing rdf_graph

The system SHALL provide a shared PayloadParser implementation in `middleware.parsing`, selectable by registry key
`rdf_xml` (`parser.type`), that accepts a discovery unit owned by `middleware.parsing` carrying inline RDF/XML and
returns `ParsedPayload` with `kind` `rdf_graph` and a graph value suitable for RDF `DataMapper`s. The parser MUST NOT
require an HTTP client when the RDF/XML is already present on the discovery unit.

#### Scenario: Inline RDF/XML parses to rdf_graph

- **WHEN** a discovery unit supplies well-formed RDF/XML and the RDF/XML parser is selected
- **THEN** parse succeeds with `ParsedPayload.kind == rdf_graph` and a non-empty stable identifier from the discovery
  unit

#### Scenario: HTTP client may be omitted

- **WHEN** the RDF/XML parser is invoked with inline metadata and `client` is null
- **THEN** parse does not fail solely because no HTTP client was provided

### Requirement: Fail closed on unusable RDF/XML

The system SHALL raise `ParserError` (or yield a record-level failure via the composing plugin) when the inline payload
is missing, empty, or not parseable as RDF/XML.

#### Scenario: Malformed RDF/XML fails the record

- **WHEN** the inline metadata cannot be parsed as RDF/XML
- **THEN** the parser fails with a descriptive error for that discovery unit

### Requirement: Reject DTDs in inline RDF/XML

The RDF/XML parser MUST reject inline RDF/XML that contains a document type declaration, with or without entity
declarations, before any entity is expanded, and MUST fail that record with `ParserError`. Well-formed RDF/XML without a
DTD MUST parse as before.

#### Scenario: Entity-expansion document fails fast

- **WHEN** the inline RDF/XML declares nested entities (billion laughs) in a DTD
- **THEN** the parser fails that record with `ParserError` without expanding the entities, in well under one second

#### Scenario: DTD without entities fails the record

- **WHEN** the inline RDF/XML contains a `<!DOCTYPE>` that declares no entities
- **THEN** the parser fails that record with `ParserError`

### Requirement: Parse RDF/XML off the event loop

The RDF/XML parser MUST run the RDF/XML parse in a worker thread (`asyncio.to_thread`), so a slow or large parse does
not block the event loop or the liveness heartbeat.

#### Scenario: Parse runs in a worker thread

- **WHEN** the parser parses inline RDF/XML
- **THEN** the rdflib parse is executed through `asyncio.to_thread`, not on the event loop
