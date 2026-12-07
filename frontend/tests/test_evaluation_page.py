from typing import Any

import pytest

from frontend.pages import evaluation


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
        self.headings: list[str] = []
        self.metrics: list[tuple[str, str]] = []
        self.charts: list[dict[str, Any]] = []
        self.infos: list[str] = []
        self.downloads: list[tuple[str, dict[str, Any]]] = []

    def title(self, value: str) -> None:
        self.headings.append(value)

    @staticmethod
    def caption(_: str) -> None:
        return None

    def subheader(self, value: str) -> None:
        self.headings.append(value)

    def columns(self, count: int) -> list[_Column]:
        return [_Column(self) for _ in range(count)]

    def markdown(self, _: str) -> None:
        return None

    def bar_chart(self, value: dict[str, Any]) -> None:
        self.charts.append(value)

    def line_chart(self, value: dict[str, Any]) -> None:
        self.charts.append(value)

    def download_button(self, label: str, **kwargs: Any) -> None:
        self.downloads.append((label, kwargs))

    def info(self, value: str) -> None:
        self.infos.append(value)

    @staticmethod
    def dataframe(*_: Any, **__: Any) -> None:
        return None


@pytest.mark.parametrize(
    ("section", "key"),
    [
        ("RCA Statistics", "rca_statistics"),
        ("Human Review Metrics", "human_review_metrics"),
        ("RCA Quality Metrics", "rca_quality_metrics"),
        ("LangGraph Metrics", "langgraph_metrics"),
        ("Benchmark Metrics", "benchmark_metrics"),
        ("Audit Metrics", "audit_metrics"),
        ("GitHub Actions Integration", "rca_statistics"),
    ],
)
def test_evaluation_page_renders_all_sections_and_benchmark_pending_message(
    monkeypatch: pytest.MonkeyPatch,
    section: str,
    key: str,
) -> None:
    fake_streamlit = _FakeStreamlit()
    payload: dict[str, Any] = {
        "rca_statistics": {
            "total_reports": 5,
            "validated_reports": 3,
            "degraded_reports": 1,
            "fallback_rate": 0.2,
        },
        "human_review_metrics": {
            "approval_rate": 0.5,
            "rejection_rate": 0.25,
            "modification_rate": 0.25,
        },
        "rca_quality_metrics": {
            "confidence_distribution": [{"label": "0.80-1.00", "count": 3}],
            "severity_distribution": [{"label": "P2", "count": 2}],
            "root_cause_categories": [{"label": "DNS", "count": 2}],
        },
        "langgraph_metrics": {
            "tracked_investigations": 2,
            "multi_agent_investigation_count": 1,
            "tracking_note": "Tracked from v1.4.0.",
            "agent_participation": [
                {"agent": "DNS Agent", "investigation_count": 1}
            ],
            "agent_routing_frequency": [{"label": "DNS Agent", "count": 1}],
            "most_active_agents": [],
        },
        "benchmark_metrics": {
            "status": "pending",
            "pass_count": 0,
            "partial_pass_count": 0,
            "pending_count": None,
            "coverage_percentage": None,
            "message": "No benchmark results recorded.",
        },
        "audit_metrics": {
            "validation_failures": 3,
            "total_retries": 1,
            "reports_retried": 1,
            "retry_rate": 0.2,
            "most_common_rejection_rules": [
                {"label": "citations.claim_quotes_source", "count": 2}
            ],
        },
    }
    monkeypatch.setattr(evaluation, "st", fake_streamlit)
    api = type(
        "Api",
        (),
        {
            "evaluation_dashboard": lambda self: payload,
            "review_intelligence": lambda self: {
                "approval_rate": 0.6,
                "rejection_rate": 0.2,
                "modification_rate": 0.2,
                "reviewer_correction_rate": 0.75,
                "corrected_reviews": 3,
                "modified_reviews": 4,
                "root_cause_changes": 1,
                "impact_changes": 1,
                "consequence_changes": 0,
                "severity_changes": 2,
                "recommendation_changes": 3,
                "approval_trends": [{"week": "2026-11-30", "count": 2}],
                "modification_trends": [{"week": "2026-11-30", "count": 1}],
                "most_modified_root_causes": [{"label": "Memory", "count": 1}],
                "most_rejected_rca_categories": [{"label": "root_cause", "count": 2}],
                "most_modified_severity_levels": [{"label": "P2 → P1", "count": 1}],
            },
            "review_feedback_dataset": lambda self, **_: {
                "items": [
                    {
                        "generated_rca": {"root_cause": "Generated"},
                        "reviewed_rca": {"root_cause": "Reviewed"},
                        "approval_status": "modified",
                    }
                ],
                "next_cursor": None,
            },
            "evaluation_dataset_stats": lambda self: {
                "total_samples": 4,
                "approved_samples": 2,
                "modified_samples": 1,
                "rejected_samples": 1,
                "approval_rate": 0.5,
                "modification_rate": 0.25,
                "rejection_rate": 0.25,
                "top_corrections": [{"label": "Memory", "count": 1}],
                "most_modified_rca_categories": [
                    {"label": "Root cause", "count": 1}
                ],
            },
            "evaluation_metrics": lambda self: {
                "overall_accuracy": 0.8,
                "root_cause_accuracy": 0.75,
                "severity_accuracy": 0.8,
                "impact_accuracy": 0.7,
                "consequence_accuracy": 0.9,
                "recommendation_acceptance_rate": 0.85,
                "approval_rate": 0.5,
                "modification_rate": 0.25,
                "rejection_rate": 0.25,
                "evaluated_samples": 3,
                "category_accuracy": [
                    {"category": "Root Cause", "accuracy": 0.75}
                ],
                "top_modified_categories": [
                    {"label": "Severity", "count": 1}
                ],
                "accuracy_trends": [
                    {
                        "week": "2026-11-30",
                        "overall_accuracy": 0.8,
                        "evaluated_samples": 3,
                    }
                ],
            },
            "corpus_metrics": lambda self: {
                "total_incidents": 10,
                "linked_incidents": 8,
                "evaluated_incidents": 7,
                "corpus_accuracy": 0.75,
                "root_cause_accuracy": 0.8,
                "severity_accuracy": 0.9,
                "impact_accuracy": 0.6,
                "consequence_accuracy": 0.7,
                "generated_reviewed_agreement_rate": 0.8,
                "reviewed_ground_truth_agreement_rate": 0.9,
            },
            "github_integration_metrics": lambda self: {
                "imported_runs": 2,
                "linked_incidents": 2,
                "investigation_attempts": 1,
                "successful_investigations": 1,
                "investigation_success_rate": 1.0,
                "review_count": 1,
                "approved_reviews": 1,
                "rejected_reviews": 0,
                "modified_reviews": 0,
                "approval_rate": 1.0,
                "rejection_rate": 0.0,
                "modification_rate": 0.0,
            },
        },
    )()
    monkeypatch.setattr(evaluation, "get_api_client", lambda: api)

    evaluation.render()

    assert section in fake_streamlit.headings
    assert key in payload
    assert "Review Intelligence" in fake_streamlit.headings
    assert "Ground Truth Accuracy" in fake_streamlit.headings
    assert "Real Incident Corpus" in fake_streamlit.headings
    assert "GitHub Actions Integration" in fake_streamlit.headings
    assert fake_streamlit.charts
    assert ("Reviewer Correction Rate", "75.0%") in fake_streamlit.metrics
    assert ("Overall Accuracy", "80.0%") in fake_streamlit.metrics
    assert ("Corpus Accuracy", "75.0%") in fake_streamlit.metrics
    assert fake_streamlit.downloads[0][0] == "Download feedback dataset (JSONL)"
    assert '"approval_status":"modified"' in fake_streamlit.downloads[0][1]["data"]
    if section == "Benchmark Metrics":
        assert any("Pending" in info for info in fake_streamlit.infos)
        assert ("PENDING", "—") in fake_streamlit.metrics
