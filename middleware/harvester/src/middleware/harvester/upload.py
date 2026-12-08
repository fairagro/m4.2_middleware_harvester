"""Upload ARCs from a plugin stream to the Middleware API."""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

from middleware.api_client import ApiClient
from middleware.contracts.errors import HarvesterError, SkippedRecord
from middleware.contracts.plugin_base import HarvestedArc
from middleware.harvester.config import RepositoryConfig
from middleware.harvester.errors import (
    ReportedRepositoryError,
    failure_url_for_exception,
    format_exception_for_report,
    harvest_id_from_exception,
)
from middleware.harvester.reporting import (
    ArcStreamState,
    handle_skipped_record,
    is_record_error,
    record_plugin_error,
    record_upload_aborted,
    record_upload_outcomes,
)
from middleware.shared.report import RepositoryScope

logger = logging.getLogger(__name__)


async def arc_stream(
    gen: AsyncGenerator[HarvestedArc | HarvesterError | SkippedRecord, None],
    rdi: str,
    scope: RepositoryScope,
    state: ArcStreamState,
) -> AsyncGenerator[str, None]:
    """Filter the plugin stream and track submitted ARC composition for reporting.

    Raises the first repository-level plugin error (any ``HarvesterError`` except
    ``RecordProcessingError``) once the plugin stream ends, so ``harvest_arcs`` fails the harvest.
    The harvest also fails when at least one record failed and no ARC was submitted; that case is
    recorded as a repository issue.
    """
    plugin_error: HarvesterError | None = None
    record_failures = 0
    async for item in gen:
        if isinstance(item, SkippedRecord):
            scope.record_skipped()
            handle_skipped_record(item, rdi)
            continue
        if isinstance(item, HarvesterError):
            record_plugin_error(item, rdi, scope)
            if is_record_error(item):
                record_failures += 1
            else:
                plugin_error = plugin_error or item
            continue
        for message in item.warnings:
            scope.record_warning(message, record_id=item.identifier, url=item.source_url)
        if item.source_url is not None and item.identifier:
            counts = state.arc_id_to_url_counts.setdefault(item.identifier, {})
            counts[item.source_url] = counts.get(item.source_url, 0) + 1
        state.submitted += 1
        state.studies += item.studies
        state.assays += item.assays
        yield item.arc_json
    if plugin_error is None and record_failures and not state.submitted:
        plugin_error = HarvesterError(f"All {record_failures} records failed and no ARC was submitted")
        scope.record_repository_issue(str(plugin_error))
    if plugin_error is not None:
        raise ReportedRepositoryError(plugin_error)


async def execute_harvest_upload(
    repo: RepositoryConfig,
    client: ApiClient,
    tracer: trace.Tracer,
    plugin_gen: AsyncGenerator[HarvestedArc | HarvesterError | SkippedRecord, None],
    scope: RepositoryScope,
) -> None:
    """Upload ARCs from ``plugin_gen`` and record outcomes on ``scope``."""
    state = ArcStreamState()
    harvest_id: str | None = None
    expected_datasets = scope.snapshot().expected_datasets

    with tracer.start_as_current_span(
        "plugin_run",
        attributes={
            "harvester.plugin_type": repo.plugin_type,
            "harvester.repository_rdi": repo.rdi,
        },
    ) as plugin_span:
        try:
            with tracer.start_as_current_span("harvest_upload") as upload_span:
                try:
                    logger.debug(
                        "Begin upload for repository %s (%s) with expected_datasets=%s",
                        repo.rdi,
                        repo.plugin_type,
                        expected_datasets,
                    )
                    result = await client.harvest_arcs(
                        rdi=repo.rdi,
                        arcs=arc_stream(plugin_gen, repo.rdi, scope, state),
                        expected_datasets=expected_datasets,
                    )
                    harvest_id = result.harvest_id
                    scope.set_harvest_id(harvest_id)
                    record_upload_outcomes(result.errors, state, scope)
                    upload_span.set_attribute("harvester.harvest_id", harvest_id)
                    upload_span.set_attribute(
                        "harvester.arcs_uploaded",
                        scope.snapshot().harvested_datasets,
                    )
                    logger.info(
                        "Finished processing repository %s (%s). Harvest: %s",
                        repo.rdi,
                        repo.plugin_type,
                        harvest_id,
                    )
                except Exception as e:
                    upload_span.set_status(Status(StatusCode.ERROR))
                    upload_span.record_exception(e)
                    # harvest_arcs creates the harvest before uploading; recover the
                    # id from the error when the call raises instead of returning.
                    if harvest_id is None:
                        harvest_id = harvest_id_from_exception(e)
                    if harvest_id is not None:
                        scope.set_harvest_id(harvest_id)
                        upload_span.set_attribute("harvester.harvest_id", harvest_id)
                    # A reported plugin error is logged once, as the repository failure below.
                    if not isinstance(e, ReportedRepositoryError):
                        logger.error(
                            "Error uploading arcs for repository %s (%s): %s",
                            repo.rdi,
                            repo.plugin_type,
                            format_exception_for_report(e),
                        )
                    logger.debug(
                        "Exception during harvest upload for repository %s (%s).",
                        repo.rdi,
                        repo.plugin_type,
                        exc_info=e,
                    )
                    raise

            if harvest_id is not None:
                plugin_span.set_attribute("harvester.harvest_id", harvest_id)
            plugin_span.set_attribute(
                "harvester.arcs_uploaded",
                scope.snapshot().harvested_datasets,
            )
        except Exception as e:  # noqa: BLE001
            plugin_span.set_status(Status(StatusCode.ERROR))
            plugin_span.record_exception(e)
            if harvest_id is None:
                harvest_id = harvest_id_from_exception(e)
            if harvest_id is not None:
                scope.set_harvest_id(harvest_id)
                plugin_span.set_attribute("harvester.harvest_id", harvest_id)
            plugin_span.set_attribute(
                "harvester.arcs_uploaded",
                scope.snapshot().harvested_datasets,
            )
            detail = format_exception_for_report(e)
            logger.error("Repository '%s' (%s) failed and will be skipped: %s", repo.rdi, repo.plugin_type, detail)
            logger.debug(
                "Repository '%s' (%s) failed and will be skipped.",
                repo.rdi,
                repo.plugin_type,
                exc_info=e,
            )
            if isinstance(e, ReportedRepositoryError):
                record_upload_outcomes([], state, scope)
                return
            record_upload_aborted(
                state,
                scope,
                detail,
                url=failure_url_for_exception(e) or repo.source_url,
            )
