# Proposal

## Why

The shared `rdf_xml` parser hands inline RDF/XML straight to rdflib, which uses expat without the hardening that the
other XML paths apply. A document with an entity-expansion DTD (billion laughs) costs about 30 s and 400 MB before
expat stops it, and the parse runs on the event loop, so the whole harvest and its liveness heartbeat stall meanwhile.
Today the only producer (OAI-PMH) already strips DTDs (Scythe `resolve_entities=False`, record serialized without its
DOCTYPE, defusedxml in `_metadata_xml`), so this is defence in depth for a shared parser that any future producer can
select.

## What Changes

- Reject any DTD (`<!DOCTYPE>`) in inline RDF/XML before rdflib parses it; the record fails with `ParserError`.
- Run the rdflib parse in a worker thread instead of on the event loop.

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `rdf-xml-parser`: inline RDF/XML with a DTD fails the record; parsing does not block the event loop.
