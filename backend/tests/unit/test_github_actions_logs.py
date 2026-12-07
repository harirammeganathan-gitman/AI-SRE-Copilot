import asyncio
import logging
from io import BytesIO
from zipfile import ZipFile

import httpx
import pytest

from backend.app.application.exceptions import ServiceUnavailableError
from backend.app.infrastructure.clients.github_actions_logs import (
    _extract_log_snippet,
    _is_github_log_download_url,
    _read_bounded,
    _SignedLogUrlFilter,
)


class _ByteChunks(httpx.AsyncByteStream):
    def __init__(self, chunks: tuple[bytes, ...]) -> None:
        self._chunks = chunks

    async def __aiter__(self):
        for chunk in self._chunks:
            yield chunk

    async def aclose(self) -> None:
        return None


def test_read_bounded_rejects_job_logs_over_limit() -> None:
    async def run() -> None:
        response = httpx.Response(200, stream=_ByteChunks((b"123", b"456")))

        with pytest.raises(ServiceUnavailableError, match="size limit"):
            await _read_bounded(response, 5)

    asyncio.run(run())


def test_log_archive_extracts_relevant_failure_lines() -> None:
    archive_buffer = BytesIO()
    with ZipFile(archive_buffer, mode="w") as archive:
        archive.writestr(
            "job/step.txt",
            "Preparing environment\nRunning pytest\n"
            "##[error] AssertionError: expected 200, got 500\n"
            "Step failed with exit code 1\nCleaning up\n",
        )

    snippet = _extract_log_snippet(archive_buffer.getvalue())

    assert "AssertionError: expected 200" in snippet
    assert "Step failed with exit code 1" in snippet
    assert "Preparing environment" not in snippet


def test_log_archive_download_urls_are_restricted_to_expected_hosts() -> None:
    assert _is_github_log_download_url(
        "https://actions-results.blob.core.windows.net/archive?sig=temporary"
    )
    assert _is_github_log_download_url(
        "https://pipelines.actions.githubusercontent.com/archive"
    )
    assert not _is_github_log_download_url("http://actions-results.blob.core.windows.net/x")
    assert not _is_github_log_download_url("https://example.test/archive")
    assert not _is_github_log_download_url(
        "https://user@actions-results.blob.core.windows.net/archive"
    )
    assert not _is_github_log_download_url(
        "https://:password@actions-results.blob.core.windows.net/archive"
    )


def test_httpx_log_filter_redacts_signed_archive_query() -> None:
    record = logging.LogRecord(
        "httpx",
        logging.INFO,
        __file__,
        1,
        "HTTP Request: GET %s",
        ("https://actions-results.blob.core.windows.net/log.zip?sig=secret",),
        None,
    )

    assert _SignedLogUrlFilter().filter(record)
    assert "sig=secret" not in record.getMessage()
    assert "[REDACTED]" in record.getMessage()
