import logging
import re
from io import BytesIO
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZipFile

import httpx

from backend.app.application.exceptions import ServiceUnavailableError
from backend.app.domain.entities.github_workflow import (
    GITHUB_FAILURE_CONCLUSIONS,
    GitHubFailureInput,
)

_MAX_ARCHIVE_BYTES = 2 * 1024 * 1024
_MAX_JOB_LOG_BYTES = 512 * 1024
_MAX_SNIPPET_CHARS = 20_000
_RELEVANT_LINE = re.compile(
    r"(?i)(error|failed|failure|exception|fatal|denied|timed out|##\[error\])"
)
_SIGNED_URL_QUERY = re.compile(
    r"(https://[^\s?]*(?:blob\.core\.windows\.net|githubusercontent\.com)"
    r"[^\s?]*)\?[^\s\"]+"
)


class _SignedLogUrlFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        redacted = _SIGNED_URL_QUERY.sub(r"\1?[REDACTED]", message)
        if redacted != message:
            record.msg = redacted
            record.args = ()
        return True


_SIGNED_LOG_URL_FILTER = _SignedLogUrlFilter()


class GitHubActionsLogClient:
    def __init__(self, token: str) -> None:
        if not token.strip():
            raise ValueError("GitHub token must not be empty")
        self._token = token
        httpx_logger = logging.getLogger("httpx")
        if not any(
            item is _SIGNED_LOG_URL_FILTER for item in httpx_logger.filters
        ):
            httpx_logger.addFilter(_SIGNED_LOG_URL_FILTER)

    async def fetch_failure_logs(
        self,
        repository: str,
        run_id: int,
    ) -> tuple[GitHubFailureInput, ...]:
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self._token}",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        try:
            async with httpx.AsyncClient(
                base_url="https://api.github.com",
                headers=headers,
                timeout=httpx.Timeout(20, connect=5),
            ) as client:
                response = await client.get(
                    f"/repos/{repository}/actions/runs/{run_id}/jobs",
                    params={"per_page": 100},
                )
                response.raise_for_status()
                payload = response.json()
                jobs = payload.get("jobs") if isinstance(payload, dict) else None
                if not isinstance(jobs, list):
                    raise ServiceUnavailableError(
                        "GitHub Actions API returned an invalid jobs response"
                    )

                failures: list[GitHubFailureInput] = []
                for job in jobs:
                    if (
                        not isinstance(job, dict)
                        or job.get("conclusion") not in GITHUB_FAILURE_CONCLUSIONS
                    ):
                        continue
                    job_id = job.get("id")
                    if not isinstance(job_id, int):
                        continue
                    steps = job.get("steps")
                    failed_steps = [
                        step.get("name")
                        for step in steps
                        if isinstance(step, dict) and step.get("conclusion") == "failure"
                    ] if isinstance(steps, list) else []
                    log_snippet, log_warning = await self._fetch_job_log(
                        client,
                        repository,
                        job_id,
                    )
                    conclusion = str(job.get("conclusion") or "failure")
                    failures.append(
                        GitHubFailureInput(
                            job_id=job_id,
                            job_name=str(job.get("name") or f"job-{job_id}"),
                            failed_step=(
                                str(failed_steps[-1])
                                if failed_steps
                                else "Workflow job"
                            ),
                            failure_message=(
                                f"Job concluded with {conclusion}."
                                + (f" {log_warning}" if log_warning else "")
                            ),
                            log_snippet=log_snippet,
                        )
                    )
                return tuple(failures)
        except httpx.HTTPError as exc:
            raise ServiceUnavailableError(
                "Unable to retrieve GitHub Actions job details"
            ) from exc

    async def _fetch_job_log(
        self,
        client: httpx.AsyncClient,
        repository: str,
        job_id: int,
    ) -> tuple[str, str | None]:
        location: str | None = None
        try:
            async with client.stream(
                "GET",
                f"/repos/{repository}/actions/jobs/{job_id}/logs",
                follow_redirects=False,
            ) as response:
                if response.status_code in {301, 302, 303, 307, 308}:
                    location = response.headers.get("location")
                elif response.status_code == 200:
                    log_data = await _read_bounded(response, _MAX_JOB_LOG_BYTES)
                else:
                    return (
                        "",
                        f"GitHub returned HTTP {response.status_code} for the job log.",
                    )
        except httpx.HTTPError as exc:
            raise ServiceUnavailableError(
                "Unable to retrieve a GitHub Actions job log"
            ) from exc
        if location is not None or (
            response.status_code in {301, 302, 303, 307, 308}
        ):
            if location is None or not _is_github_log_download_url(location):
                raise ServiceUnavailableError(
                    "GitHub returned an unsafe job-log download URL"
                )
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(20, connect=5),
                    follow_redirects=False,
                ) as download_client:
                    async with download_client.stream("GET", location) as download:
                        download.raise_for_status()
                        archive_data = await _read_bounded(download, _MAX_ARCHIVE_BYTES)
            except httpx.HTTPError:
                raise ServiceUnavailableError(
                    "Unable to download GitHub Actions job logs"
                ) from None
            return _extract_log_snippet(archive_data), None
        return _select_relevant_lines(log_data.decode("utf-8", errors="replace")), None


async def _read_bounded(response: httpx.Response, max_bytes: int) -> bytes:
    content = bytearray()
    async for chunk in response.aiter_bytes():
        content.extend(chunk)
        if len(content) > max_bytes:
            raise ServiceUnavailableError("GitHub Actions log archive exceeds the size limit")
    return bytes(content)


def _extract_log_snippet(archive_data: bytes) -> str:
    try:
        with ZipFile(BytesIO(archive_data)) as archive:
            log_contents: list[str] = []
            for entry in archive.infolist():
                if entry.is_dir():
                    continue
                if entry.file_size > _MAX_JOB_LOG_BYTES:
                    continue
                with archive.open(entry) as stream:
                    text = stream.read(_MAX_JOB_LOG_BYTES + 1).decode(
                        "utf-8",
                        errors="replace",
                    )
                log_contents.append(text)
                if sum(len(item) for item in log_contents) >= _MAX_SNIPPET_CHARS:
                    break
    except (BadZipFile, OSError) as exc:
        raise ServiceUnavailableError(
            "GitHub returned an invalid job-log archive"
        ) from exc
    return _select_relevant_lines("\n".join(log_contents))


def _select_relevant_lines(log_text: str) -> str:
    lines = log_text.splitlines()
    relevant_indices = {
        index
        for index, line in enumerate(lines)
        if _RELEVANT_LINE.search(line)
    }
    if relevant_indices:
        selected = {
            adjacent
            for index in relevant_indices
            for adjacent in range(max(0, index - 1), min(len(lines), index + 2))
        }
        lines = [line for index, line in enumerate(lines) if index in selected]
    else:
        lines = lines[-80:]
    return "\n".join(lines)[-_MAX_SNIPPET_CHARS:]


def _is_github_log_download_url(value: str) -> bool:
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError:
        return False
    hostname = (parsed.hostname or "").lower()
    allowed_host = (
        hostname.endswith(".blob.core.windows.net")
        or hostname == "githubusercontent.com"
        or hostname.endswith(".githubusercontent.com")
    )
    return (
        parsed.scheme == "https"
        and allowed_host
        and port in {None, 443}
        and parsed.username is None
        and parsed.password is None
        and not parsed.fragment
    )
