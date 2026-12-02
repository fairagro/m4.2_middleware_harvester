# Spec Delta

## MODIFIED Requirements

### Requirement: Expected count is unknown

The Protocol SHALL report no expected count and SHALL NOT fetch the array to compute one. Counting would download the
whole array.

#### Scenario: No extra fetch for the count

- **WHEN** `get_expected_count()` is called
- **THEN** it returns `None` without issuing an HTTP request
