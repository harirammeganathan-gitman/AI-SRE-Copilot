from contextlib import nullcontext
from typing import Any

import pytest

from frontend.pages import github_integrations


class _Rerun(Exception):
    pass


class _Column:
    def __init__(self, streamlit: "_FakeStreamlit") -> None:
        self.streamlit = streamlit

    def __enter__(self) -> "_Column":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def metric(self, label: str, value: str) -> None:
        self.streamlit.metrics.append((label, value))

    def text_input(self, label: str) -> str:
        return self.streamlit.values.get(label, "")

    @staticmethod
    def number_input(_: str, **__: Any) -> int:
        return 713


class _FakeStreamlit:
    def __init__(self) -> None:
        self.headings: list[str] = []
        self.metrics: list[tuple[str, str]] = []
        self.messages: list[str] = []
        self.values = {
            "Repository (owner/name)": "acme/payments",
            "Workflow": "CI",
            "Branch": "main",
            "Commit SHA": "abc123",
            "Job ID (optional)": "44",
            "Job name": "tests",
            "Failed step": "pytest",
            "Failure message": "Test failed",
        }

    def title(self, value: str) -> None:
        self.headings.append(value)

    @staticmethod
    def caption(_: str) -> None:
        return None

    def subheader(self, value: str) -> None:
        self.headings.append(value)

    def columns(self, count: int) -> list[_Column]:
        return [_Column(self) for _ in range(count)]

    @staticmethod
    def form(_: str) -> Any:
        return nullcontext()

    @staticmethod
    def text_area(_: str) -> str:
        return "AssertionError: expected 200, got 500"

    @staticmethod
    def form_submit_button(_: str, **__: Any) -> bool:
        return True

    def text_input(self, label: str) -> str:
        return self.values.get(label, "")

    @staticmethod
    def dataframe(*_: Any, **__: Any) -> None:
        return None

    def info(self, value: str) -> None:
        self.messages.append(value)

    @staticmethod
    def success(_: str) -> None:
        return None

    @staticmethod
    def rerun() -> None:
        raise _Rerun


class _FakeApi:
    def __init__(self) -> None:
        self.imported: dict[str, Any] | None = None

    @staticmethod
    def github_integration_metrics() -> dict[str, Any]:
        return {"imported_runs": 0, "linked_incidents": 0}

    @staticmethod
    def github_workflow_runs(*, limit: int) -> dict[str, Any]:
        assert limit == 100
        return {"items": []}

    @staticmethod
    def github_created_incidents(*, limit: int) -> dict[str, Any]:
        assert limit == 100
        return {"items": []}

    def import_github_workflow(self, item: dict[str, Any]) -> dict[str, Any]:
        self.imported = item
        return {"created": True, "incident_number": "INC-GHA-abc-1"}


def test_github_integrations_page_submits_manual_failure_import(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_streamlit = _FakeStreamlit()
    api = _FakeApi()
    monkeypatch.setattr(github_integrations, "st", fake_streamlit)
    monkeypatch.setattr(github_integrations, "get_api_client", lambda: api)

    with pytest.raises(_Rerun):
        github_integrations.render()

    assert api.imported is not None
    assert api.imported["repository"] == "acme/payments"
    assert api.imported["conclusion"] == "failure"
    assert api.imported["log_snippet"] == "AssertionError: expected 200, got 500"
    assert "GitHub Integrations" in fake_streamlit.headings


def test_demo_mode_keeps_manual_github_import_available(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_streamlit = _FakeStreamlit()
    api = _FakeApi()
    monkeypatch.setattr(github_integrations, "st", fake_streamlit)
    monkeypatch.setattr(github_integrations, "get_api_client", lambda: api)
    monkeypatch.setattr(github_integrations, "is_demo_mode", lambda: True)
    monkeypatch.setattr(github_integrations, "render_demo_mode_banner", lambda _: None)

    with pytest.raises(_Rerun):
        github_integrations.render()

    assert api.imported is not None
    assert api.imported["repository"] == "acme/payments"
    assert "Manual Investigation" not in fake_streamlit.headings
