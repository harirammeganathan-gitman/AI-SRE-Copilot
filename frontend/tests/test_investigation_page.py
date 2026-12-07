from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest

from frontend import ui
from frontend.pages import investigation


class _Column:
    def __enter__(self) -> "_Column":
        return self

    def __exit__(self, *_: object) -> None:
        return None


class _FakeStreamlit:
    def __init__(self, mode: str, clicked_button: str) -> None:
        self.mode = mode
        self.clicked_button = clicked_button
        self.session_state: dict[str, Any] = {}
        self.headings: list[str] = []
        self.markdown_values: list[str] = []
        self.metrics: list[tuple[str, Any]] = []
        self.code_blocks: list[str] = []

    @staticmethod
    def title(_: str) -> None:
        return None

    @staticmethod
    def caption(_: str) -> None:
        return None

    @staticmethod
    def info(_: str) -> None:
        return None

    def selectbox(self, _: str, options: list[str], **__: Any) -> str:
        return options[0]

    def radio(self, *_: Any, **__: Any) -> str:
        return self.mode

    @staticmethod
    def text_area(_: str, **__: Any) -> str:
        return "Why did DNS resolution fail?"

    @staticmethod
    def columns(count: int | list[int]) -> list[_Column]:
        return [_Column() for _ in range(count if isinstance(count, int) else len(count))]

    def button(self, label: str, **__: Any) -> bool:
        return label == self.clicked_button

    @contextmanager
    def spinner(self, _: str) -> Iterator[None]:
        yield

    @staticmethod
    def success(_: str) -> None:
        return None

    @staticmethod
    def divider() -> None:
        return None

    def subheader(self, value: str) -> None:
        self.headings.append(value)

    def markdown(self, value: str) -> None:
        self.markdown_values.append(value)

    def metric(self, label: str, value: Any) -> None:
        self.metrics.append((label, value))

    def code(self, value: str, **__: Any) -> None:
        self.code_blocks.append(value)


class _FakeApi:
    def __init__(self) -> None:
        self.agentic_calls: list[tuple[str, str]] = []
        self.standard_calls: list[tuple[str, str]] = []

    @staticmethod
    def list_incidents(*, limit: int) -> dict[str, Any]:
        assert limit == 200
        return {
            "items": [
                {
                    "incident_id": "incident-1",
                    "incident_number": "INC-TEST-1",
                    "title": "DNS failure",
                }
            ]
        }

    def investigate_agentic(self, *, incident_id: str, question: str) -> dict[str, Any]:
        self.agentic_calls.append((incident_id, question))
        return {
            "rca": _report(),
            "agent_trace": [
                "Supervisor started",
                "Retriever found 1 chunk",
                "Supervisor selected: DNS Agent",
                "DNS Agent completed: Matched retrieved evidence: DNS lookup failed [chunk-1]",
                "RCA Agent generated a draft",
                "Validator passed",
                "Supervisor finalized the investigation",
            ],
            "participating_agents": [
                "Supervisor Agent",
                "Retriever Agent",
                "DNS Agent",
                "RCA Agent",
                "Validator Agent",
            ],
            "agent_findings": [
                {
                    "agent": "DNS Agent",
                    "finding": "Matched retrieved evidence: DNS lookup failed",
                    "source_id": "chunk-1",
                }
            ],
            "detected_patterns": ["DNS Resolution Failure"],
            "routing_decision": "Selected specialists: DNS Agent.",
            "investigation_summary": (
                "Investigation finalized with root cause: DNS Resolution Failure."
            ),
            "validation_result": {
                "passed": True,
                "degraded": False,
                "consistency_score": 90,
                "attempts": 1,
                "failed_rules": [],
            },
        }

    def generate_rca(self, *, incident_id: str, question: str) -> dict[str, Any]:
        self.standard_calls.append((incident_id, question))
        return _report()


def _report() -> dict[str, Any]:
    return {
        "root_cause": "DNS Resolution Failure",
        "impact": "Service unavailable",
        "severity": "P2",
        "confidence_score": 0.82,
        "consistency_score": 90,
        "degraded": False,
        "evidence": [
            {
                "category": "root_cause",
                "claim": "DNS Resolution Failure",
                "source_ids": ["chunk-1"],
            },
            {
                "category": "impact",
                "claim": "Service unavailable",
                "source_ids": ["chunk-1"],
            },
        ],
        "sources": [],
        "recommendations": ["Check DNS configuration."],
        "preventive_actions": ["Monitor DNS resolution failures."],
        "limitations": [],
    }


@pytest.mark.parametrize(
    ("mode", "clicked_button"),
    [
        ("Standard RCA", "Generate RCA"),
        ("Agentic Investigation", "Run Agentic Investigation"),
    ],
)
def test_investigation_mode_dispatches_to_the_matching_api(
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
    clicked_button: str,
) -> None:
    fake_streamlit = _FakeStreamlit(mode, clicked_button)
    api = _FakeApi()
    monkeypatch.setattr(investigation, "st", fake_streamlit)
    monkeypatch.setattr(ui, "st", fake_streamlit)
    monkeypatch.setattr(investigation, "get_api_client", lambda: api)

    investigation.render()

    if mode == "Agentic Investigation":
        assert api.agentic_calls == [
            ("incident-1", "Why did DNS resolution fail?")
        ]
        assert api.standard_calls == []
        assert "Agent Trace" in fake_streamlit.headings
        assert "Investigation Details" in fake_streamlit.headings
        assert "Agent Workflow Visualization" in fake_streamlit.headings
        assert "Participating Agents" in fake_streamlit.headings
        assert "Agent Findings" in fake_streamlit.headings
        assert any("**DNS**" in item for item in fake_streamlit.markdown_values)
        assert "- DNS Resolution Failure" in fake_streamlit.markdown_values
        assert ("Retrieved chunk count", 1) in fake_streamlit.metrics
        assert "Supervisor\n    ↓\nRetriever\n    ↓\nDNS" in fake_streamlit.code_blocks[0]
    else:
        assert api.standard_calls == [
            ("incident-1", "Why did DNS resolution fail?")
        ]
        assert api.agentic_calls == []
        assert "Agent Trace" not in fake_streamlit.headings


def test_demo_mode_hides_investigation_controls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_streamlit = _FakeStreamlit("Standard RCA", "")
    banners: list[str] = []
    monkeypatch.setattr(investigation, "st", fake_streamlit)
    monkeypatch.setattr(investigation, "is_demo_mode", lambda: True)
    monkeypatch.setattr(
        investigation,
        "render_demo_mode_banner",
        lambda message: banners.append(message),
    )
    monkeypatch.setattr(
        investigation,
        "get_api_client",
        lambda: pytest.fail("Demo investigation page must not call the API"),
    )

    investigation.render()

    assert fake_streamlit.headings == []
    assert len(banners) == 1
