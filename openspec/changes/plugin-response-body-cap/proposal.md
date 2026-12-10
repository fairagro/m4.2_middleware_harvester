# Proposal

## Why

Every HTTP response through `NiceHttpClient` is capped at 32 MiB (also after decompression). The OAI-PMH (Scythe) and
CSW (OWSLib) plugins make their own HTTP calls and have no body cap, only a per-request timeout. A broken or malicious
source could answer with a body of any size and exhaust memory. Found in the untrusted-input audit of the harvester's
parsers.

## What Changes

- New `max_response_body_bytes` field (default 33554432, `ge=1`) on the `oai_pmh` and `inspire` plugin configs, with the
  same meaning as on `NiceHttpClientConfig`: it applies to the decoded body, and an oversized `Content-Length` is
  rejected early.
- An oversized response fails with the shared `ResponseBodyTooLargeError` and is not retried.
- OAI-PMH: a Scythe subclass streams the response. CSW: a small shim around OWSLib's `requests` calls, active only for
  the calls a CSW client makes, streams the response.
- **Non-goals:** a total response deadline, page limits, and the other audit findings (separate cards).

## Capabilities

### New Capabilities

- (none)

### Modified Capabilities

- `oai-pmh-harvesting`: bounded response body.
- `csw-harvesting`: bounded response body.

## Impact

- `middleware/oai_pmh` (`config.py`, `client.py`), `middleware/inspire` (`config.py`, new `csw_http.py`,
  `csw_client.py`) and their tests.
- Deployed configs without the field get the 32 MiB cap. A source that returns a larger single response (OAI page or CSW
  GetRecords page) now fails that repository run; lower `chunk_size` (CSW) or the OAI page size on the source side if
  that happens.
