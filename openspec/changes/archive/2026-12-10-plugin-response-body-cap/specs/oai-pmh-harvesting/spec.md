# Spec Delta

## ADDED Requirements

### Requirement: Bound the OAI-PMH response body size

The `oai_pmh` plugin `Config` MUST provide `max_response_body_bytes` with an explicit default of `33554432` (32 MiB) and
`ge=1`; there MUST NOT be a hidden fallback outside the field. The system MUST fail an OAI HTTP request with the shared
body-too-large error when its `Content-Length` is greater than the limit, or when the decoded body streamed so far
exceeds the limit, and MUST NOT retry the request because of that. The error MUST end the repository run with a failure
that names the endpoint.

#### Scenario: Default is 32 MiB

- **WHEN** `oai_pmh` omits `max_response_body_bytes`
- **THEN** the effective limit is `33554432` bytes

#### Scenario: Body grows past the limit without Content-Length

- **WHEN** an OAI response has no `Content-Length` and streams more than `max_response_body_bytes` bytes
- **THEN** the request fails with a body-too-large error

#### Scenario: Body within the limit

- **WHEN** an OAI response body is not larger than `max_response_body_bytes`
- **THEN** the response is parsed as before
