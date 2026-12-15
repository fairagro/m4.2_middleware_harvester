# Spec Delta

## MODIFIED Requirements

### Requirement: Mapping docs MUST NOT prescribe invented placeholder field values

For **required title and investigation identifier** cascades, mapping documents MUST NOT instruct mappers to invent
display strings such as `Untitled` / `untitled` / `unknown` when the documented source cascade is empty. Refusal/skip
sections MUST require fail-closed mapping (no `HarvestedArc`) for those required fields. Optional fields MUST be
omitted. Docs MAY still record pre-existing structural defaults outside that rule (e.g. PhenoRoam Study/Assay identifier
slugs) as known debt. Mapper-invented fallbacks are distinct from **source-supplied** placeholders the RDI emitted; the
latter are handled by placeholder-stripping config (#437), not this rule. Mapping docs describe `middleware.payload`
DataMappers; they MUST NOT treat the `linked_data:` plugin key as a documentation target.

#### Scenario: Missing required title is refuse, not Untitled

- **WHEN** a base mapping document describes a required title cascade that yields nothing
- **THEN** it specifies fail-closed mapping rather than a placeholder title

#### Scenario: Docs target payload mappers, not the linked_data plugin

- **WHEN** a contributor adds mapper documentation
- **THEN** the document is named and scoped by payload mapper (`schemaorg`, `regal`, …), not by the `linked_data`
  protocol plugin
