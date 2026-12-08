# Design

## Context

`CkanextDcatMapper._license` collects `dcterms:license` via `ResourceView.texts`, which returns literals, IRIs and blank
nodes that carry one of the graph's label predicates. The ckanext-dcat graph is wrapped without label predicates, so
every blank-node licence yields nothing.

## Decision

Resolve blank-node licence objects inside the licence lookup only: `dct:title`, else `dct:identifier`. Do not add
`dct:title` as a graph-wide label predicate, because that would also change how publisher, contact point and other blank
nodes are labelled (non-goal).

## Risks

- Several distributions of one dataset usually share the same licence; unique-sorting already collapses duplicates.
- "License not specified" is now shown instead of the ARCtrl default. That is the provider's statement, so it is kept.
