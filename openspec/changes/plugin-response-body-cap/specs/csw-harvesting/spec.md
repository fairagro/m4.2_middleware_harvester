# Spec Delta

## ADDED Requirements

### Requirement: Bound the CSW response body size

The `inspire` plugin `Config` MUST provide `max_response_body_bytes` with an explicit default of `33554432` (32 MiB) and
`ge=1`; there MUST NOT be a hidden fallback outside the field. The system MUST fail a CSW HTTP call (GetCapabilities or
GetRecords) with the shared body-too-large error when its `Content-Length` is greater than the limit, or when the
decoded body streamed so far exceeds the limit, and MUST NOT retry the call because of that. The limit MUST apply only
to the calls made by that CSW client.

#### Scenario: Default is 32 MiB

- **WHEN** `inspire` omits `max_response_body_bytes`
- **THEN** the effective limit is `33554432` bytes

#### Scenario: Oversized GetRecords response

- **WHEN** a GetRecords response streams more than `max_response_body_bytes` bytes
- **THEN** the call fails with a body-too-large error and no record of that page is parsed

#### Scenario: Compressed body that expands past the limit

- **WHEN** a gzip response is smaller than the limit on the wire but larger decoded
- **THEN** the call fails with a body-too-large error

#### Scenario: Body within the limit

- **WHEN** a CSW response body is not larger than `max_response_body_bytes`
- **THEN** the response is parsed as before
