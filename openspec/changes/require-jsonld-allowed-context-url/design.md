# Design

## Context

`ParserConfig.exactly_one_parser_type` already detects an unpinned JSON-LD parser and logs a warning. The context
loader enforces the allowlist when it is set.

## Goals / Non-Goals

**Goals:** fail fast at config load when a JSON-LD parser has no allowlist.

**Non-Goals:** network-level SSRF defences in the loader (private IPs, cross-host redirects); see proposal.

## Decisions

1. **Fail in config validation, not at fetch time.** Because an unpinned parser is a configuration mistake that is
   known before any request, the harvester refuses to start instead of failing every record later.
2. **Replace the warning in the existing validator.** Because the check already lives in `ParserConfig`, turning the
   warning into a `ValueError` keeps one place for the rule and no default outside the pydantic model.
3. **No further deprecation step.** Because the warning has shipped since the allowlist was introduced and no deployed
   configuration is unpinned, a second warning release adds nothing.

## Risks / Trade-offs

- An operator with an unpinned config outside our deployments fails at startup after upgrading → release note with the
  exact field and an example value; the error message repeats it.
