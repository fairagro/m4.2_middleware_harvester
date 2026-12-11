# Design

## Decision: reuse Regal's Spatial Sampling / Location

Regal maps `recordingLocation` to a `Spatial Sampling` study table with a `Location` parameter (labels joined by ", ",
no input/output, #353). MODS places use the same target so a Search Hub consumer finds places in one spot across RDIs.
They are not added to keywords: the keyword-comments contract stays for `subject/topic` only.

## Several places

An ARC parameter cell holds one term. With one place the cell is the label plus the GND URI as term accession (term
source `GND` when the authority says so). With several places the cell is the joined labels and carries no accession:
a joined list of URIs would not be a valid term. Exact duplicate labels are dropped; order follows MODS.

## Parsing

Only `mods:subject/mods:geographic` direct children are read; text is trimmed and empty elements are skipped.
`hierarchicalGeographic` and `cartographics` are left for later changes.
