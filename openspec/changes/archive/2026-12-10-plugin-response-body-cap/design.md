# Design

## Same rule as the shared client

The cap follows `nice-http-client`: default 32 MiB, applies to the decoded body, early `Content-Length` rejection, no
retry on oversize, same `ResponseBodyTooLargeError`. The value is a field of each plugin config (explicit default in the
pydantic model, no hidden fallback); the plugins do not use `NiceHttpClientConfig` (see `oai-pmh-harvesting`).

## OAI-PMH

`BodyLimitedScythe` overrides `Scythe._request` to stream via the Scythe HTTP client and return a buffered response, so
Scythe's retry, error and parsing code is unchanged.

## CSW

OWSLib reads whole responses through `requests` and offers no hook. `csw_http.BodyLimitedCatalogueServiceWeb` sets a
per-thread limit around the constructor (capabilities) and `getrecords2`; a shim installed on `owslib.util.requests`
streams only while a limit is set and passes everything else to `requests`. `_invoke` is not overridden: OWSLib chooses
the endpoint from its caller's function name.
