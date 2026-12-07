from contextlib import nullcontext
from typing import Any

import pytest

from frontend.pages import uploads


class _Column:
    @staticmethod
    def text_input(_: str) -> str:
        return ""

    @staticmethod
    def selectbox(_: str, options: list[str], **__: Any) -> str:
        return options[0]


class _SessionState(dict[str, Any]):
    def __getattr__(self, name: str) -> Any:
        return self[name]


class _FakeStreamlit:
    def __init__(self) -> None:
        self.session_state: _SessionState = _SessionState()
        self.forms: list[str] = []
        self.headings: list[str] = []

    @staticmethod
    def title(_: str) -> None:
        return None

    @staticmethod
    def caption(_: str) -> None:
        return None

    @staticmethod
    def info(_: str) -> None:
        return None

    @staticmethod
    def expander(_: str, **__: Any) -> Any:
        return nullcontext()

    def form(self, name: str, **__: Any) -> Any:
        self.forms.append(name)
        return nullcontext()

    @staticmethod
    def text_input(_: str, **__: Any) -> str:
        return ""

    @staticmethod
    def columns(count: int) -> list[_Column]:
        return [_Column() for _ in range(count)]

    @staticmethod
    def form_submit_button(_: str, **__: Any) -> bool:
        return False

    @staticmethod
    def selectbox(_: str, options: list[str], **__: Any) -> str:
        return options[0]

    @staticmethod
    def divider() -> None:
        return None

    def subheader(self, value: str) -> None:
        self.headings.append(value)

    @staticmethod
    def file_uploader(*_: Any, **__: Any) -> None:
        pytest.fail("Log upload controls must be hidden in demo mode")


class _FakeApi:
    @staticmethod
    def list_incidents(*, limit: int) -> dict[str, Any]:
        assert limit == 200
        return {
            "items": [
                {
                    "incident_id": "incident-1",
                    "incident_number": "INC-TEST-1",
                    "title": "Database issue",
                }
            ]
        }


def test_demo_mode_retains_incident_creation_and_hides_log_ingestion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_streamlit = _FakeStreamlit()
    monkeypatch.setattr(uploads, "st", fake_streamlit)
    monkeypatch.setattr(uploads, "is_demo_mode", lambda: True)
    monkeypatch.setattr(uploads, "render_demo_mode_banner", lambda _: None)
    monkeypatch.setattr(uploads, "get_api_client", lambda: _FakeApi())
    monkeypatch.setattr(
        uploads,
        "get_settings",
        lambda: type("SettingsStub", (), {"max_upload_size_bytes": 1_000_000})(),
    )

    uploads.render()

    assert fake_streamlit.forms == ["create-incident-form"]
    assert "Upload history" in fake_streamlit.headings
