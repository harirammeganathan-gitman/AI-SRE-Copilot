import json
from typing import Any

import pytest

from frontend.pages import evaluation_quality


class _Column:
    def __init__(self, streamlit: "_FakeStreamlit") -> None:
        self.streamlit = streamlit

    def __enter__(self) -> "_Column":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def metric(self, label: str, value: str) -> None:
        self.streamlit.metrics.append((label, value))


class _FakeStreamlit:
    def __init__(self) -> None:
        self.session_state: dict[str, Any] = {}
        self.headings: list[str] = []
        self.metrics: list[tuple[str, str]] = []
        self.tables: list[list[dict[str, str]]] = []
        self.charts: list[dict[str, Any]] = []

    def title(self, value: str) -> None:
        self.headings.append(value)

    def subheader(self, value: str) -> None:
        self.headings.append(value)

    @staticmethod
    def caption(_: str) -> None:
        return None

    def columns(self, count: int) -> list[_Column]:
        return [_Column(self) for _ in range(count)]

    @staticmethod
    def markdown(_: str) -> None:
        return None

    def bar_chart(self, value: dict[str, Any]) -> None:
        self.charts.append(value)

    def line_chart(self, value: dict[str, Any]) -> None:
        self.charts.append(value)

    def dataframe(self, value: list[dict[str, str]], **_: Any) -> None:
        self.tables.append(value)

    @staticmethod
    def info(_: str) -> None:
        return None

    @staticmethod
    def button(_: str, *, disabled: bool = False) -> bool:
        del disabled
        return False

    @staticmethod
    def rerun() -> None:
        raise AssertionError("Unexpected rerun")

    @staticmethod
    def error(_: str) -> None:
        raise AssertionError("Unexpected UI error")


def test_evaluation_quality_page_renders_scorecards_and_comparison_records(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    streamlit = _FakeStreamlit()
    api = type(
        "Api",
        (),
        {
            "evaluation_metrics": lambda self: {
                "total_reviews": 2,
                "evaluated_samples": 1,
                "overall_accuracy": 0.8,
                "root_cause_accuracy": 1.0,
                "severity_accuracy": 1.0,
                "impact_accuracy": 1.0,
                "consequence_accuracy": 1.0,
                "recommendation_acceptance_rate": 0.0,
                "approval_rate": 0.5,
                "modification_rate": 0.5,
                "rejection_rate": 0.0,
                "category_accuracy": [
                    {"category": "Root Cause", "accuracy": 1.0}
                ],
                "top_modified_categories": [
                    {"label": "Recommendations", "count": 1}
                ],
                "accuracy_trends": [
                    {
                        "week": "2026-11-30",
                        "overall_accuracy": 0.8,
                        "evaluated_samples": 1,
                    }
                ],
            },
            "evaluation_comparison": lambda self, **_: {
                "items": [
                    {
                        "generated_rca": {"root_cause": "Generated"},
                        "reviewed_rca": None,
                        "approval_status": "rejected",
                        "reviewed_at": "2026-12-01T00:00:00Z",
                        "field_comparison": {"root_cause": None},
                        "recommendation_acceptance": None,
                    }
                ],
                "next_cursor": None,
            },
        },
    )()
    monkeypatch.setattr(evaluation_quality, "st", streamlit)
    monkeypatch.setattr(evaluation_quality, "get_api_client", lambda: api)

    evaluation_quality.render()

    assert streamlit.headings == [
        "Evaluation Quality",
        "Accuracy Scorecards",
        "Evaluation Records",
    ]
    assert ("Overall Accuracy", "80.0%") in streamlit.metrics
    assert len(streamlit.charts) == 3
    comparison = streamlit.tables[0][0]
    assert comparison["Approval Status"] == "rejected"
    assert comparison["Reviewed RCA"] == "Not supplied for rejected review"
    assert json.loads(comparison["Field-Level Comparison"]) == {
        "root_cause": None
    }
