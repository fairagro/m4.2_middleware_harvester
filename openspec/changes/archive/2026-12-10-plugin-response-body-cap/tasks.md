# Tasks

## 1. Implementation

- [x] 1.1 OAI-PMH: `max_response_body_bytes` on the config; streamed, capped `Scythe._request`; tests (default,
      oversized streamed body fails, body within the cap unchanged)
- [x] 1.2 CSW: `max_response_body_bytes` on the config; capped OWSLib calls; tests (default, within cap, oversized,
      oversized after decompression)
- [x] 1.3 Oversized capabilities and GetRecords responses fail `InspirePlugin.run()` with the body-too-large error
      (checked by hand against a local stub server)

## 2. Close

- [x] 2.1 Archive after merge
