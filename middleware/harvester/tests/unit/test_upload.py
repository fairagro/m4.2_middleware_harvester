"""Tests for the harvest upload path: API harvest status after plugin-yielded errors."""

import logging
from collections.abc import AsyncGenerator, AsyncIterable
from types import TracebackType
from unittest.mock import MagicMock, patch

import pytest

from middleware.contracts.errors import HarvesterError, RecordProcessingError, SkippedRecord
from middleware.contracts.plugin_base import HarvestedArc
from middleware.harvester.orchestrator import run_orchestrator
from middleware.shared.report import IssueKind


class FakeApiClient:
    """Mirror ``ApiClient.harvest_arcs``: fail the harvest if the stream raises, else complete it."""

    def __init__(self) -> None:
        """Start with no recorded harvest outcomes."""
        self.outcomes: list[tuple[str, str]] = []
        self.submitted: list[str] = []

    async def __aenter__(self) -> "FakeApiClient":
        """Return the client itself."""
        return self

    async def __aexit__(
        self,
        _exc_type: type[BaseException] | None,
        _exc: BaseException | None,
        _tb: TracebackType | None,
    ) -> None:
        """Nothing to close."""

    async def harvest_arcs(self, *, rdi: str, arcs: AsyncIterable[str], **_kwargs: object) -> MagicMock:
        """Drain ``arcs``; record ``fail`` and re-raise on error, otherwise record ``complete``."""
        try:
            async for arc in arcs:
                self.submitted.append(arc)
        except Exception:
            self.outcomes.append((rdi, "fail"))
            raise
        self.outcomes.append((rdi, "complete"))
        result = MagicMock()
        result.harvest_id = f"harvest-{rdi}"
        result.errors = []
        return result


def _make_repo(rdi: str, plugin_type: str = "inspire") -> MagicMock:
    repo = MagicMock()
    repo.plugin_type = plugin_type
    repo.rdi = rdi
    repo.source_url = f"https://example.test/{rdi}"
    return repo


def _plugin_yielding(*items: HarvestedArc | HarvesterError | SkippedRecord) -> type:
    class _Plugin:
        def __init__(self, config: object, *_args: object) -> None:
            self._config = config

        async def run(self) -> AsyncGenerator[HarvestedArc | HarvesterError | SkippedRecord, None]:  # noqa: PLR6301
            for item in items:
                yield item

        async def get_expected_datasets(self) -> int | None:  # noqa: PLR6301
            return None

    return _Plugin


@pytest.mark.asyncio
async def test_repository_error_without_arcs_fails_harvest() -> None:
    """A plugin that yields only a repository-level error ends with a FAILED API harvest."""
    config = MagicMock()
    config.repositories = [_make_repo("rdi-a")]
    client = FakeApiClient()

    with (
        patch(
            "middleware.harvester.orchestrator.PLUGIN_FACTORIES",
            {"inspire": _plugin_yielding(HarvesterError("CSW endpoint unreachable"))},
        ),
        patch("middleware.harvester.orchestrator.ApiClient", return_value=client),
    ):
        await run_orchestrator(config)

    assert client.outcomes == [("rdi-a", "fail")]


@pytest.mark.asyncio
async def test_repository_error_after_arcs_fails_harvest_and_keeps_harvested_count() -> None:
    """Two ARCs then a repository-level error: FAILED harvest, both ARCs harvested, one repository issue."""
    config = MagicMock()
    config.repositories = [_make_repo("rdi-a")]
    client = FakeApiClient()
    plugin = _plugin_yielding(
        HarvestedArc(arc_json="arc-1"),
        HarvestedArc(arc_json="arc-2"),
        HarvesterError("sitemap page 3 unreachable"),
    )

    with (
        patch("middleware.harvester.orchestrator.PLUGIN_FACTORIES", {"inspire": plugin}),
        patch("middleware.harvester.orchestrator.ApiClient", return_value=client),
    ):
        report = await run_orchestrator(config)

    repo_report = report.repository_reports[0]
    assert client.outcomes == [("rdi-a", "fail")]
    assert client.submitted == ["arc-1", "arc-2"]
    assert repo_report.harvested_datasets == 2
    assert repo_report.failed_datasets == 0
    assert [(f.kind, f.message) for f in repo_report.failures] == [
        (IssueKind.REPOSITORY, "sitemap page 3 unreachable"),
    ]


@pytest.mark.asyncio
async def test_record_error_only_fails_harvest() -> None:
    """A plugin that yields only a record-level error and no ARC ends with a FAILED harvest and one failed dataset."""
    config = MagicMock()
    config.repositories = [_make_repo("rdi-a")]
    client = FakeApiClient()
    plugin = _plugin_yielding(RecordProcessingError("bad ISO 19139 record", record_id="rec-1"))

    with (
        patch("middleware.harvester.orchestrator.PLUGIN_FACTORIES", {"inspire": plugin}),
        patch("middleware.harvester.orchestrator.ApiClient", return_value=client),
    ):
        report = await run_orchestrator(config)

    assert client.outcomes == [("rdi-a", "fail")]
    assert report.repository_reports[0].failed_datasets == 1


@pytest.mark.asyncio
async def test_all_records_failed_and_no_arcs_fails_the_harvest() -> None:
    """Several record errors and no submitted ARC (e.g. a source serving a maintenance page) fail the harvest."""
    config = MagicMock()
    config.repositories = [_make_repo("rdi-a")]
    client = FakeApiClient()
    plugin = _plugin_yielding(
        RecordProcessingError("page 1 has no JSON-LD", record_id="1", url="https://example.test/1"),
        RecordProcessingError("page 2 has no JSON-LD", record_id="2", url="https://example.test/2"),
    )

    with (
        patch("middleware.harvester.orchestrator.PLUGIN_FACTORIES", {"inspire": plugin}),
        patch("middleware.harvester.orchestrator.ApiClient", return_value=client),
    ):
        await run_orchestrator(config)

    assert client.outcomes == [("rdi-a", "fail")]
    assert client.submitted == []


@pytest.mark.asyncio
async def test_record_error_alongside_an_arc_completes_harvest() -> None:
    """One ARC and one failed record: the harvest stays COMPLETED, with the failed record counted."""
    config = MagicMock()
    config.repositories = [_make_repo("rdi-a")]
    client = FakeApiClient()
    plugin = _plugin_yielding(
        RecordProcessingError("bad ISO 19139 record", record_id="rec-1"),
        HarvestedArc(arc_json="arc-1"),
    )

    with (
        patch("middleware.harvester.orchestrator.PLUGIN_FACTORIES", {"inspire": plugin}),
        patch("middleware.harvester.orchestrator.ApiClient", return_value=client),
    ):
        report = await run_orchestrator(config)

    repo_report = report.repository_reports[0]
    assert client.outcomes == [("rdi-a", "complete")]
    assert client.submitted == ["arc-1"]
    assert repo_report.harvested_datasets == 1
    assert repo_report.failed_datasets == 1
    assert [f.kind for f in repo_report.failures] == [IssueKind.DATASET]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "items",
    [
        pytest.param((), id="empty-source"),
        pytest.param((SkippedRecord("Duplicate entry skipped", "https://example.test/dup"),), id="skipped-only"),
    ],
)
async def test_no_arcs_and_no_record_errors_completes_harvest(items: tuple[SkippedRecord, ...]) -> None:
    """An empty source, or one with skipped records only, still ends COMPLETED."""
    config = MagicMock()
    config.repositories = [_make_repo("rdi-a")]
    client = FakeApiClient()

    with (
        patch("middleware.harvester.orchestrator.PLUGIN_FACTORIES", {"inspire": _plugin_yielding(*items)}),
        patch("middleware.harvester.orchestrator.ApiClient", return_value=client),
    ):
        report = await run_orchestrator(config)

    assert client.outcomes == [("rdi-a", "complete")]
    assert report.repository_reports[0].failed_datasets == 0
    assert report.repository_reports[0].failures == ()


@pytest.mark.asyncio
async def test_all_records_failed_report_has_record_issues_and_one_repository_issue() -> None:
    """The report counts the failed records and adds exactly one repository issue saying all records failed."""
    config = MagicMock()
    config.repositories = [_make_repo("rdi-a")]
    plugin = _plugin_yielding(
        RecordProcessingError("page 1 has no JSON-LD", record_id="1", url="https://example.test/1"),
        RecordProcessingError("page 2 has no JSON-LD", record_id="2", url="https://example.test/2"),
    )

    with (
        patch("middleware.harvester.orchestrator.PLUGIN_FACTORIES", {"inspire": plugin}),
        patch("middleware.harvester.orchestrator.ApiClient", return_value=FakeApiClient()),
    ):
        report = await run_orchestrator(config)

    repo_report = report.repository_reports[0]
    assert repo_report.failed_datasets == 2
    assert repo_report.harvested_datasets == 0
    assert [(f.kind, f.message) for f in repo_report.failures] == [
        (IssueKind.DATASET, "page 1 has no JSON-LD (record_id=1)"),
        (IssueKind.DATASET, "page 2 has no JSON-LD (record_id=2)"),
        (IssueKind.REPOSITORY, "All 2 records failed and no ARC was submitted"),
    ]


@pytest.mark.asyncio
async def test_all_records_failed_logged_once_and_other_repositories_complete(caplog: pytest.LogCaptureFixture) -> None:
    """The all-records-failed repository gets one upload ERROR log with RDI and reason; the next one completes."""
    config = MagicMock()
    config.repositories = [_make_repo("rdi-a", "inspire"), _make_repo("rdi-b", "generic")]
    client = FakeApiClient()
    factories = {
        "inspire": _plugin_yielding(
            RecordProcessingError("page 1 has no JSON-LD", record_id="1"),
            RecordProcessingError("page 2 has no JSON-LD", record_id="2"),
        ),
        "generic": _plugin_yielding(HarvestedArc(arc_json="arc-b")),
    }

    with (
        caplog.at_level(logging.ERROR, logger="middleware.harvester.upload"),
        patch("middleware.harvester.orchestrator.PLUGIN_FACTORIES", factories),
        patch("middleware.harvester.orchestrator.ApiClient", return_value=client),
    ):
        await run_orchestrator(config)

    upload_errors = [
        r.getMessage() for r in caplog.records if r.name == "middleware.harvester.upload" and r.levelno == logging.ERROR
    ]
    assert len(upload_errors) == 1
    assert "rdi-a" in upload_errors[0]
    assert "All 2 records failed" in upload_errors[0]
    assert sorted(client.outcomes) == [("rdi-a", "fail"), ("rdi-b", "complete")]


@pytest.mark.asyncio
async def test_repository_error_logged_once_and_other_repositories_complete(caplog: pytest.LogCaptureFixture) -> None:
    """The failed repository gets one upload ERROR log with RDI and reason; the next repository still completes."""
    config = MagicMock()
    config.repositories = [_make_repo("rdi-a", "inspire"), _make_repo("rdi-b", "generic")]
    client = FakeApiClient()
    factories = {
        "inspire": _plugin_yielding(HarvesterError("CSW endpoint unreachable")),
        "generic": _plugin_yielding(HarvestedArc(arc_json="arc-b")),
    }

    with (
        caplog.at_level(logging.ERROR, logger="middleware.harvester.upload"),
        patch("middleware.harvester.orchestrator.PLUGIN_FACTORIES", factories),
        patch("middleware.harvester.orchestrator.ApiClient", return_value=client),
    ):
        await run_orchestrator(config)

    upload_errors = [
        r.getMessage() for r in caplog.records if r.name == "middleware.harvester.upload" and r.levelno == logging.ERROR
    ]
    assert len(upload_errors) == 1
    assert "rdi-a" in upload_errors[0]
    assert "CSW endpoint unreachable" in upload_errors[0]
    assert sorted(client.outcomes) == [("rdi-a", "fail"), ("rdi-b", "complete")]
