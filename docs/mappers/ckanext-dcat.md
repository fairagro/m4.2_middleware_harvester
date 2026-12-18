---
payload_kind: rdf_graph
mapper_id: ckanext_dcat
---

# CKAN ckanext-dcat (DCAT-AP) to ARC Mapping Documentation

This document describes how DCAT-AP RDF graphs in the CKAN `ckanext-dcat` flavour (one `dcat:Dataset` per mapped graph)
are mapped to the ISA (Investigation, Study, Assay) model used by ARC.

**Related specs:**

- Implementation contract:
  [`openspec/specs/ckanext-dcat-to-arc-mapping/`](../../openspec/specs/ckanext-dcat-to-arc-mapping/)
- Protocol: [`openspec/specs/dcat-ap-protocol/`](../../openspec/specs/dcat-ap-protocol/)

> [!NOTE] Nothing RDI-specific is hardcoded. Catalog / RDI provenance is added by the middleware API from its
> `known_rdis` registry (`RDI` / `RDI Description` / `RDI URL` comments). Field access uses StableGraph / ResourceView;
> this document speaks DCAT-AP / DCTERMS / FOAF / vCard predicates, not StableGraph APIs.

## Concept

One `dcat:Dataset` subject → one Investigation with Study `{id}_study` and Assay `{id}_assay`. Graphs without a
`dcat:Dataset` are rejected.

Namespaces: `dcat:` (`http://www.w3.org/ns/dcat#`), `dcterms:`, `foaf:`, `vcard:`.

## Identity

| Source field / config   | Description         | ARC Mapping                                                                                   |
| ----------------------- | ------------------- | --------------------------------------------------------------------------------------------- |
| **Dataset subject IRI** | `dcat:Dataset` node | `Investigation.Identifier` (sanitized IRI); fallback slug of title; fail closed if both empty |
| **`dcterms:title`**     | Dataset title       | `Investigation.Title` / Study / Assay title; required — fail closed if missing                |

## Investigation

| Source field                                       | Description                     | ARC Mapping                                                                                                                                                                                                                                                                                          |
| -------------------------------------------------- | ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`dcterms:title`**                                | Title                           | `Investigation.Title`                                                                                                                                                                                                                                                                                |
| **`dcterms:description`**                          | Description                     | `Investigation.Description` (empty string when absent)                                                                                                                                                                                                                                               |
| **`dcterms:issued`**                               | Issue date                      | `Investigation.PublicReleaseDate` (else `dcterms:modified`)                                                                                                                                                                                                                                          |
| **`dcterms:identifier`**                           | Source identifier               | `Investigation.Comment("Source Identifier")`                                                                                                                                                                                                                                                         |
| **`dcat:landingPage`**                             | Landing page                    | `Investigation.Comment("Landing Page")`: first http(s) value, else the http(s) dataset IRI; none otherwise                                                                                                                                                                                           |
| **`dcterms:modified`**                             | Modified date                   | `Investigation.Comment("dateModified")` (RO-Crate root `dateModified`, value unchanged; a non-date value is dropped)                                                                                                                                                                                 |
| **`dcat:keyword`**                                 | Keywords                        | Shared Investigation keyword Comments (#603): aggregate `Keywords` (`", "`-joined) + per-term `keyword [<label>]`                                                                                                                                                                                    |
| **`dcterms:language`**                             | Languages                       | `Investigation.Comment("Language")` (semicolon-joined)                                                                                                                                                                                                                                               |
| **`dcterms:publisher`**                            | Publisher org                   | `Investigation.Comment("Publisher")` via `foaf:name` (see Org labels)                                                                                                                                                                                                                                |
| **`dcterms:creator`**                              | Creator                         | `Investigation.Contacts`: `foaf:name` split into given/family name, `foaf:mbox` as e-mail, role `author`; a name without given name becomes `Comment("Creator Organization")` (see Contacts)                                                                                                         |
| **`dcat:contactPoint`**                            | Contact                         | `Investigation.Comment("Contact Point")` via `vcard:fn` (see Org labels)                                                                                                                                                                                                                             |
| **`dcterms:spatial`**                              | Spatial extent                  | `Investigation.Comment("Spatial Extent")`: WKT of the location (see Spatial Extent), else fixed text pointing at the RDI                                                                                                                                                                             |
| **`dcterms:spatial`** (WKT)                        | Bounding box                    | `Study` table `Spatial Sampling`, parameter `Bounding Box` = `south west north east` over all WKT coordinates (see Bounding Box)                                                                                                                                                                     |
| **`dcterms:license`** (dataset or distribution)    | Licence                         | `ARC.License` via `LinkedDataMapper.license` (unique values sorted, `"; "`-joined); a blank `dct:LicenseDocument` contributes its `dct:title`, else its `dct:identifier`; ARCtrl default when absent or when the blank node has neither; no Investigation / Assay `Comment("License")` (#530 / #672) |
| **`mapper.ckanext_dcat.spatial_extent_max_chars`** | WKT length cap (default 15,000) | A longer WKT keeps the fixed text and logs a WARNING (see Spatial Extent)                                                                                                                                                                                                                            |
| **(fixed)**                                        | Ontology source                 | `OntologySourceReferences` entry for DCAT                                                                                                                                                                                                                                                            |

**Spatial Extent.** The text is the `locn:geometry` literals typed `gsp:wktLiteral` of the `dcterms:spatial` location,
copied verbatim. Several distinct literals are sorted and joined with `"; "`. GeoJSON literals are ignored. When the
location has no WKT literal, or the (joined) WKT is longer than `mapper.ckanext_dcat.spatial_extent_max_chars` (default
15,000 characters), the comment keeps the fixed text "Geographic extent provided by the source RDI (see the RDI
record)." and, for the over-cap case, a WARNING names the dataset and the length. A dataset without `dcterms:spatial`
has no comment.

**Bounding Box.** The same `locn:geometry` WKT literals give a Study `Spatial Sampling` table with a `Bounding Box`
parameter (`south west north east`, the minimum and maximum over every `lon lat` pair, any `MULTI*` part included; Z/M
values are ignored; #756). A `POINT` gives a degenerate box. The box is computed from the full geometry, so it is kept
when the `Spatial Extent` comment falls back to the fixed text over the cap. No WKT literal or an `EMPTY` geometry gives
no table and no warning. An optional leading CRS IRI is accepted only for CRS84 (lon lat); any other CRS (for example
EPSG:4326, which GeoSPARQL reads as lat lon), unparsable WKT, or a coordinate outside |lat| 90 / |lon| 180 gives no box
and a dataset warning (`HarvestedArc.warnings`); the dataset is still harvested. One broken literal means no box for the
dataset, since a partial box would mislead.

**Contacts.** Each `dcterms:creator` with a `foaf:name` becomes an `Investigation.Contacts` entry with role `author`
(#528). The name is split with the shared display-name splitter; `foaf:mbox` gives the e-mail without `mailto:`. A name
that yields no given name (`FAO`) is an organisation: it becomes `Comment("Creator Organization")` and no contact, so
the record still maps. Organisations typed as `foaf:Person` with several words, and reversed name order, are not
detected; they go to the provider as feedback. A dataset without `dcterms:creator` has no contacts.

## Study

| Source field         | Description  | ARC Mapping                                                                                                                                                                                                                                              |
| -------------------- | ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Title / description  | From dataset | `Study.Title` / `Study.Description`; `Study.Identifier` = `{investigation_id}_study`                                                                                                                                                                     |
| **`dcterms:issued`** | Issue date   | `Study.PublicReleaseDate` (else `dcterms:modified`)                                                                                                                                                                                                      |
| (fixed + lang)       | Processing   | Table `Dataset Processing`: Parameter `Processing Description` = “Published dataset metadata harvested via DCAT-AP.” (no Input / Output: no data file is invented); optional `Language` (`"; "`-joined); keywords are Investigation Comments only (#603) |

## Assay

| Source field                      | Description      | ARC Mapping                                                                                                |
| --------------------------------- | ---------------- | ---------------------------------------------------------------------------------------------------------- |
| Title                             | From dataset     | `Assay.Title`; identifier `{investigation_id}_assay`                                                       |
| (fixed)                           | Types / platform | measurement Data Collection; technology Data Repository; platform `DCAT-AP Catalog`                        |
| **`dcat:distribution`**           | Distributions    | Table `Measurement`: `Output [URI]` = first `dcat:accessURL` or `dcat:downloadURL`; column omitted if none |
| Distribution **`dcterms:title`**  | Titles           | `Comment("Distribution Title")` (semicolon-joined)                                                         |
| Distribution **`dcterms:format`** | Formats          | `Comment("Format")` (unique, sorted, semicolon-joined)                                                     |
| Distribution access/download URLs | URLs             | `Comment("Access URL")`: per distribution `dcat:accessURL`, else `dcat:downloadURL`; semicolon-joined      |

## Org labels (publisher / contact)

Literals on `foaf:name` / `vcard:fn` may be plain text or raw CKAN JSON strings (bare object or single-element array)
with keys `maintainer_name` / `author_name` / `name` and `maintainer_email` / `author_email` / `email`.

| Input shape                                        | Mapped label     |
| -------------------------------------------------- | ---------------- |
| Plain string                                       | verbatim         |
| `{"maintainer_name":"A","maintainer_email":"a@x"}` | `A <a@x>`        |
| `[{"author_name":"A","author_email":"a@x"}]`       | `A <a@x>`        |
| JSON without recognized name keys / invalid JSON   | original literal |

## Fallbacks

1. **Title:** `dcterms:title` only — mapping fails closed if missing (never `"Untitled"`).
2. **Identifier:** sanitized dataset IRI → title slug; fail closed if both empty (never `untitled`).
3. **Assay Output URI:** first distribution access/download URL; no URL → no `Output [URI]` column (the dataset IRI is
   never used).
4. **Assay table:** no `Input [Source Name]` column (the dataset is not a sample); a dataset whose distributions give no
   URL, title or format gets no `Measurement` table at all (licence alone is not an Assay comment).

## Refusal / skip rules

| Condition                       | Behaviour                                  |
| ------------------------------- | ------------------------------------------ |
| No `dcat:Dataset` in the graph  | `ValueError`                               |
| Missing `dcterms:title`         | `ValueError` (no `"Untitled"`)             |
| Missing optional DCAT fields    | Omitted comments / columns                 |
| `mapper.ckanext_dcat.catalog_*` | Config validation fails (`extra="forbid"`) |
