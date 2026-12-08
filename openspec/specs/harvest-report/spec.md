# Harvest Report

## Purpose

At the end of each harvester run, the orchestrator emits an operator-facing harvest summary to **stdout**. The report
**domain model, counting API, JSON-LD shape, and vocabulary** are defined and owned by
[`fairagro/m4.2_advanced_middleware_api`](https://github.com/fairagro/m4.2_advanced_middleware_api)
(`middleware.shared.report` in `fairagro-middleware-shared`).

This domain only specifies how the harvester **drives and emits** that shared report. Do not restate the shared contract
here — read the API repository’s OpenSpec `harvest-report` capability and `ns/harvest-report/v2/`.

## Requirements

### Requirement: Use the shared report counting API

The harvester MUST create a mutable `HarvestReport` at the start of the run, open one `RepositoryScope` per configured
repository, invoke the shared counting methods on that scope for harvest events, call `finish()` when the run ends, and
render with `JsonLdReportSerializer`. It MUST NOT maintain parallel counters for harvested, failed, skipped, expected,
study, or assay statistics, and MUST NOT duplicate the report domain model or JSON-LD serializer.

#### Scenario: Event updates go through the scope

- **GIVEN** an open `RepositoryScope` for a repository
- **WHEN** a dataset is harvested, fails, or is skipped
- **THEN** the orchestrator calls `record_harvested`, `record_failed`, or `record_skipped` on that scope (and does not
  later copy a separate counter into the report)

### Requirement: One repository scope per configured repository

After all repository tasks finish (whether they succeed or fail), the finished `HarvestReport` MUST contain exactly one
repository scope snapshot per configured repository.

#### Scenario: Successful and failed repositories both produce entries

- **WHEN** the harvest run finishes with a mix of successful and failed repository tasks
- **THEN** `HarvestReport.repository_reports` has exactly one entry per configured repository

#### Scenario: Gather escape does not duplicate a scope

- **GIVEN** `run_repository` already opened a scope for an RDI
- **WHEN** the task still surfaces a `BaseException` to `asyncio.gather`
- **THEN** the orchestrator MUST NOT call `open_repository` again for that RDI (one report entry; failure already
  recorded on the original scope when the exception escaped after the scope was opened)

### Requirement: Drive shared fields from the live harvest

For each repository the orchestrator MUST:

- open the scope with the repository RDI
- call `set_expected_datasets` when `Plugin.get_expected_datasets()` returns a value
- call `set_harvest_id` when a harvest id is known (including recovery from a post-create API failure)
- call `record_failed` for each per-item API error, then `record_harvested` once per remaining submitted ARC
  (`submitted - len(errors)`) after `harvest_arcs` returns. On catastrophic upload abort: call `record_failed` once per
  submitted ARC; if none were submitted, call `record_repository_issue` once instead
- call `record_failed` for each plugin `RecordProcessingError` (with optional record id / URL)
- call `record_repository_issue` for other plugin `HarvesterError` values that are not tied to a single dataset (e.g.
  sitemap/discovery failures)
- call `record_skipped` for each yielded `SkippedRecord` (see also [`skipped-datasets`](../skipped-datasets/))
- call `record_warning` for each dataset warning carried on a yielded `HarvestedArc` (see "Drive record_warning from
  HarvestedArc warnings")
- call `add_studies` / `add_assays` with the composition counts carried on each yielded `HarvestedArc` (plugins set
  these from the arctrl ARC object before serialization; no JSON re-parse in the orchestrator)

#### Scenario: Sum studies and assays from harvested ARCs

- **GIVEN** two successfully uploaded ARCs containing one Study and one Assay each
- **WHEN** the repository scope is snapshotted after the run
- **THEN** `total_studies` is 2 and `total_assays` is 2

#### Scenario: API duplicate does not count as harvested

- **GIVEN** two ARCs submitted and one per-item API duplicate error
- **WHEN** upload outcomes are recorded
- **THEN** `record_harvested` is called once and `record_failed` once

#### Scenario: Plugin yields a RecordProcessingError

- **WHEN** the plugin stream yields a `RecordProcessingError`
- **THEN** the orchestrator calls `record_failed` on the repository scope

#### Scenario: Plugin yields a non-record HarvesterError

- **WHEN** the plugin stream yields a `HarvesterError` that is not a `RecordProcessingError` (e.g. sitemap discovery
  failure)
- **THEN** the orchestrator calls `record_repository_issue` and `failed_datasets` is unchanged

#### Scenario: Plugin yields HarvestedArc with warnings

- **WHEN** the plugin stream yields a `HarvestedArc` that carries dataset warnings
- **THEN** the orchestrator calls `record_warning` for each warning before or while submitting the ARC for upload
- **AND** those calls do not substitute for `record_harvested` / `record_failed` / `record_skipped`

### Requirement: Drive record_warning from HarvestedArc warnings

When the plugin stream yields a `HarvestedArc` that carries one or more dataset warnings, the orchestrator MUST call
`RepositoryScope.record_warning` once per warning message, passing the ARC's identifier as `record_id` when present and
its `source_url` as `url` when present. Those calls MUST NOT change harvested, failed, or skipped counts. Empty warning
lists MUST result in zero `record_warning` calls for that ARC.

#### Scenario: Yielded ARC with one warning

- **GIVEN** a plugin yields a `HarvestedArc` with one warning message and a non-empty identifier and source URL
- **WHEN** `arc_stream` consumes that item
- **THEN** `record_warning` is called once with that message, `record_id`, and `url`
- **AND** harvested / failed / skipped counts are unchanged by that call

#### Scenario: Yielded ARC with no warnings

- **GIVEN** a plugin yields a `HarvestedArc` with an empty warning list
- **WHEN** `arc_stream` consumes that item
- **THEN** `record_warning` is not called for that ARC

#### Scenario: Multiple warnings on one ARC

- **GIVEN** a plugin yields a `HarvestedArc` with two distinct warning messages
- **WHEN** `arc_stream` consumes that item
- **THEN** `record_warning` is called twice (one call per message), still without changing harvest/fail/skip counts

### Requirement: Print after tracing shutdown via JsonLdReportSerializer

The orchestrator MUST serialize the finished report with `JsonLdReportSerializer().render(report)` and print the
resulting string to stdout **after** tracing shutdown has been initiated. Serialization or print failures MUST be logged
and MUST NOT change the process exit code.

#### Scenario: Ordering relative to OTLP shutdown

- **WHEN** the harvester process is shutting down after a completed run
- **THEN** tracing shutdown is initiated before the JSON-LD report is printed

### Requirement: Edge case — unhandled repository exception

When a repository task raises an unhandled exception, `harvest_id` MUST be the created harvest id when recoverable,
otherwise unset; the scope MUST record at least one repository-level issue describing the error via
`record_repository_issue` (not `record_failed`).

#### Scenario: Unhandled exception after harvest creation

- **WHEN** a repository task fails after a harvest id is known
- **THEN** the repository scope retains that `harvest_id` and records the failure via `record_repository_issue`

### Requirement: Edge case — unknown plugin type

When `PLUGIN_FACTORIES` has no entry for `repo.plugin_type`, the repository scope MUST record one repository-level issue
describing the unknown type (so the report does not look like an empty success) and MUST NOT call the API client.

#### Scenario: Unknown plugin type

- **WHEN** `run_repository` is called with an unrecognised `plugin_type`
- **THEN** the scope records one `record_repository_issue` and `harvest_arcs` is not invoked

### Requirement: Stamp installed harvester version on the shared report

When the harvester creates the run `HarvestReport`, it MUST set `software_version` to the installed `harvester`
distribution’s PEP 440 version (same value logged at job start / printed by `--version`). The shared JSON-LD serializer
owns emission of `schema:instrument` / `schema:softwareVersion`; the harvester MUST NOT re-implement that shape.

#### Scenario: Report carries the package version

- **WHEN** the orchestrator creates a `HarvestReport` for a run
- **THEN** `HarvestReport.software_version` equals `importlib.metadata.version("harvester")`

#### Scenario: Serializer still owns the JSON-LD instrument node

- **WHEN** `JsonLdReportSerializer` renders a report with `software_version` set
- **THEN** the harvester does not add a parallel instrument field outside the shared serializer

### Requirement: Repository-level errors fail the API harvest

When a plugin yields a `HarvesterError` that is not a `RecordProcessingError` for a repository, the system MUST end that
repository's API harvest as FAILED, not COMPLETED, whether or not ARCs were submitted before the error. ARCs the API
accepted before the error MUST still be recorded as harvested, and the repository scope MUST hold exactly one repository
issue for the plugin's error (no additional upload-aborted issue). The system MUST log the failure once at ERROR with
the RDI and the reason, and SHALL add the harvest id when the API client exposes it on the raised error; other
repositories MUST continue. Record-level errors alone MUST NOT fail the harvest when at least one ARC was submitted.

When a plugin submits no ARC and yields at least one `RecordProcessingError` and no repository-level error, the system
MUST end that repository's API harvest as FAILED. The repository scope MUST keep one dataset issue per record failure
and MUST hold exactly one repository issue stating that all records failed. The system MUST log the failure once at
ERROR with the RDI and the reason; other repositories MUST continue. A run with no submitted ARC and no error MUST still
complete.

#### Scenario: Repository error with no ARCs submitted

- **GIVEN** a plugin yields a repository-level `HarvesterError` and no ARCs
- **WHEN** the plugin stream ends
- **THEN** the API harvest is FAILED and not completed, so the RDI catalog is not finalized

#### Scenario: Repository error after ARCs were submitted

- **GIVEN** a plugin yields two ARCs and then a repository-level `HarvesterError`
- **WHEN** the plugin stream ends
- **THEN** the API harvest is FAILED, `harvested_datasets` is 2 and the scope holds one repository issue

#### Scenario: Record-level errors only

- **GIVEN** a plugin yields one ARC and one `RecordProcessingError`
- **WHEN** the plugin stream ends
- **THEN** the API harvest is COMPLETED and `failed_datasets` is 1

#### Scenario: Failure is logged and other repositories continue

- **GIVEN** two repositories where the first yields a repository-level `HarvesterError`
- **WHEN** the harvester runs
- **THEN** exactly one harvester ERROR log names the first RDI and the reason, and the second repository's harvest is
  COMPLETED

#### Scenario: Every record failed and no ARC was submitted

- **GIVEN** a plugin yields two `RecordProcessingError`s and no ARCs
- **WHEN** the plugin stream ends
- **THEN** the API harvest is FAILED and not completed, so the RDI catalog is not finalized

#### Scenario: Report for an all-records-failed run

- **GIVEN** a plugin yields two `RecordProcessingError`s and no ARCs
- **WHEN** the report is built
- **THEN** `failed_datasets` is 2, `harvested_datasets` is 0, and the scope holds the two dataset issues plus exactly
  one repository issue stating that all records failed

#### Scenario: All-records-failed run is logged and other repositories continue

- **GIVEN** two repositories where the first yields only `RecordProcessingError`s and no ARCs
- **WHEN** the harvester runs
- **THEN** exactly one harvester ERROR log names the first RDI and the reason, and the second repository's harvest is
  COMPLETED

#### Scenario: No ARCs and no errors

- **GIVEN** a plugin yields no ARCs and no errors, or only skipped records
- **WHEN** the plugin stream ends
- **THEN** the API harvest is COMPLETED
