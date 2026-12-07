from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest

from frontend import ui
from frontend.pages import reports


class _Column:
    def __init__(self, streamlit: "_FakeStreamlit") -> None:
        self.streamlit = streamlit

    def metric(self, label: str, value: Any, **__: Any) -> None:
        self.streamlit.metrics.append((label, value))

    def button(self, label: str, **__: Any) -> bool:
        return label == self.streamlit.clicked_button


class _FakeStreamlit:
    def __init__(self, clicked_button: str) -> None:
        self.clicked_button = clicked_button
        self.session_state: dict[str, Any] = {}
        self.metrics: list[tuple[str, Any]] = []
        self.headings: list[str] = []
        self.success_messages: list[str] = []
        self.json_values: list[dict[str, Any]] = []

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
    def error(_: str) -> None:
        return None

    def subheader(self, value: str) -> None:
        self.headings.append(value)

    def columns(self, count: int) -> list[_Column]:
        return [_Column(self) for _ in range(count)]

    def selectbox(
        self,
        label: str,
        options: list[str],
        *,
        index: int = 0,
        **__: Any,
    ) -> str:
        if label == "Report":
            return options[0]
        if label == "Severity":
            return options[index]
        return options[-1] if label == "Filter by incident" else options[0]

    def button(self, label: str, **__: Any) -> bool:
        return label == self.clicked_button

    @staticmethod
    @contextmanager
    def spinner(_: str) -> Iterator[None]:
        yield

    @staticmethod
    @contextmanager
    def expander(_: str, **__: Any) -> Iterator[None]:
        yield

    def text_area(self, label: str, **kwargs: Any) -> str:
        if label == "Reviewer Notes":
            return "Reviewed for correctness."
        return str(kwargs.get("value", ""))

    def text_input(self, label: str, **kwargs: Any) -> str:
        if label == "Root Cause":
            return "Reviewer-modified root cause"
        return str(kwargs.get("value", ""))

    @staticmethod
    def number_input(_: str, **kwargs: Any) -> float:
        return float(kwargs.get("value", 0.0))

    @staticmethod
    def success(message: str) -> None:
        return None

    @staticmethod
    def download_button(*_: Any, **__: Any) -> None:
        return None

    def json(self, value: dict[str, Any]) -> None:
        self.json_values.append(value)

    @staticmethod
    def markdown(_: str) -> None:
        return None


class _FakeApi:
    report_id = "report-1"

    def __init__(self) -> None:
        self.review_calls: list[dict[str, Any]] = []

    @staticmethod
    def get_rca_review_metrics() -> dict[str, Any]:
        return {
            "total_reviews": 4,
            "approved_count": 2,
            "rejected_count": 1,
            "modified_count": 1,
            "approval_rate": 0.5,
            "rejection_rate": 0.25,
            "modification_rate": 0.25,
        }

    @staticmethod
    def list_incidents(*, limit: int) -> dict[str, Any]:
        assert limit == 200
        return {
            "items": [
                {
                    "incident_id": "incident-1",
                    "incident_number": "INC-1",
                    "title": "Test",
                }
            ]
        }

    @staticmethod
    def list_rca_reports(**_: Any) -> dict[str, Any]:
        return {"items": [{"report_id": "report-1", "incident_id": "incident-1"}]}

    @staticmethod
    def get_rca_report(report_id: str) -> dict[str, Any]:
        assert report_id == "report-1"
        return {
            "report_id": report_id,
            "incident_id": "incident-1",
            "version": 1,
            "status": "completed",
            "root_cause": "Generated root cause",
            "impact": "Service impact",
            "severity": "P2",
            "confidence_score": 0.8,
            "evidence": [
                {
                    "category": "consequence",
                    "claim": "Requests failed",
                    "source_ids": ["chunk-1"],
                }
            ],
            "recommendations": ["Generated recommendation"],
            "preventive_actions": ["Generated preventive action"],
            "limitations": [],
        }

    def review_rca(self, **kwargs: Any) -> dict[str, Any]:
        self.review_calls.append(kwargs)
        return {"review_status": kwargs["review_status"]}

    @staticmethod
    def list_rca_review_history(report_id: str) -> dict[str, Any]:
        return {"report_id": report_id, "reviews": []}


@pytest.mark.parametrize(
    ("clicked_button", "review_status"),
    [
        ("Approve RCA", "approved"),
        ("Reject RCA", "rejected"),
        ("Modify RCA", "modified"),
    ],
)
def test_reports_page_submits_reviewer_action_and_displays_metrics(
    monkeypatch: pytest.MonkeyPatch,
    clicked_button: str,
    review_status: str,
) -> None:
    fake_streamlit = _FakeStreamlit(clicked_button)
    api = _FakeApi()
    monkeypatch.setattr(reports, "st", fake_streamlit)
    monkeypatch.setattr(ui, "st", fake_streamlit)
    monkeypatch.setattr(reports, "get_api_client", lambda: api)
    monkeypatch.setattr(reports, "render_rca_report", lambda _: None)

    reports.render()

    assert api.review_calls[0]["review_status"] == review_status
    assert api.review_calls[0]["review_notes"] == "Reviewed for correctness."
    assert "Human Review Metrics" in fake_streamlit.headings
    assert fake_streamlit.metrics == [
        ("Approval Rate", "50.0%"),
        ("Rejection Rate", "25.0%"),
        ("Modification Rate", "25.0%"),
    ]
    if review_status == "modified":
        assert api.review_calls[0]["optional_modified_rca"]["root_cause"] == (
            "Reviewer-modified root cause"
        )
        assert api.review_calls[0]["optional_modified_rca"]["consequences"] == [
            "Requests failed"
        ]
    else:
        assert api.review_calls[0]["optional_modified_rca"] is None
