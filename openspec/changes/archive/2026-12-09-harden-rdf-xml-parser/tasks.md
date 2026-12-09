# Tasks

## 1. Harden the RDF/XML parser (US story T1–T4)

- [x] 1.1 T1: billion-laughs RDF/XML fails with `ParserError` within a time bound.
- [x] 1.2 T2: RDF/XML with a DTD but no entities fails with `ParserError`.
- [x] 1.3 T3: existing happy-path fixture still parses to a non-empty `rdf_graph`.
- [x] 1.4 T4: the rdflib parse runs via `asyncio.to_thread`.

## 2. Close

- [x] 2.1 Archive this change after merge.
