# Spec Delta

## ADDED Requirements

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

The RDF/XML parser MUST run the RDF/XML parse in a worker thread (`asyncio.to_thread`), so a slow or large parse does not
block the event loop or the liveness heartbeat.

#### Scenario: Parse runs in a worker thread

- **WHEN** the parser parses inline RDF/XML
- **THEN** the rdflib parse is executed through `asyncio.to_thread`, not on the event loop
