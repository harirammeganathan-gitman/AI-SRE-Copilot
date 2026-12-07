import json
from typing import Any

import streamlit as st

from frontend.api_client import ApiClientError
from frontend.ui import get_api_client, show_api_error


def render() -> None:
    st.title("Evaluation Dashboard")
    st.caption("AI reliability, RCA quality, orchestration, review, and audit metrics.")

    try:
        metrics = get_api_client().evaluation_dashboard()
    except ApiClientError as error:
        show_api_error(error)
        return

    _render_rca_statistics(metrics.get("rca_statistics", {}))
    _render_review_metrics(metrics.get("human_review_metrics", {}))
    _render_review_intelligence()
    _render_dataset_metrics()
    _render_ground_truth_metrics()
    _render_corpus_metrics()
    _render_github_metrics()
    _render_quality_metrics(metrics.get("rca_quality_metrics", {}))
    _render_langgraph_metrics(metrics.get("langgraph_metrics", {}))
    _render_benchmark_metrics(metrics.get("benchmark_metrics", {}))
    _render_audit_metrics(metrics.get("audit_metrics", {}))


def _render_rca_statistics(data: dict[str, Any]) -> None:
    st.subheader("RCA Statistics")
    definitions = (
        ("Total Reports", "total_reports", "count"),
        ("Validated Reports", "validated_reports", "count"),
        ("Degraded Reports", "degraded_reports", "count"),
        ("Fallback Rate", "fallback_rate", "percent"),
    )
    _render_metrics(data, definitions)


def _render_review_metrics(data: dict[str, Any]) -> None:
    st.subheader("Human Review Metrics")
    definitions = (
        ("Approval Rate", "approval_rate", "percent"),
        ("Rejection Rate", "rejection_rate", "percent"),
        ("Modification Rate", "modification_rate", "percent"),
    )
    _render_metrics(data, definitions)


def _render_review_intelligence() -> None:
    st.subheader("Review Intelligence")
    api = get_api_client()
    try:
        intelligence = api.review_intelligence()
    except ApiClientError as error:
        show_api_error(error)
        return

    _render_metrics(
        intelligence,
        (
            ("Approval", "approval_rate", "percent"),
            ("Rejection", "rejection_rate", "percent"),
            ("Modification", "modification_rate", "percent"),
            ("Reviewer Correction Rate", "reviewer_correction_rate", "percent"),
        ),
    )
    st.caption(
        f"Corrections: {intelligence.get('corrected_reviews', 0)} of "
        f"{intelligence.get('modified_reviews', 0)} modified reviews changed at "
        "least one tracked RCA field."
    )

    change_columns = st.columns(5)
    for column, (label, key) in zip(
        change_columns,
        (
            ("Root Cause Changes", "root_cause_changes"),
            ("Impact Changes", "impact_changes"),
            ("Consequence Changes", "consequence_changes"),
            ("Severity Changes", "severity_changes"),
            ("Recommendation Changes", "recommendation_changes"),
        ),
        strict=True,
    ):
        column.metric(label, str(int(intelligence.get(key, 0))))

    trend_columns = st.columns(2)
    with trend_columns[0]:
        st.markdown("**Approval Trends · Weekly**")
        _render_trend_chart(intelligence.get("approval_trends"))
    with trend_columns[1]:
        st.markdown("**Modification Trends · Weekly**")
        _render_trend_chart(intelligence.get("modification_trends"))

    insight_columns = st.columns(3)
    with insight_columns[0]:
        st.markdown("**Most Modified Root Causes**")
        _render_count_chart(intelligence.get("most_modified_root_causes"))
    with insight_columns[1]:
        st.markdown("**Most Rejected RCA Categories**")
        _render_count_chart(intelligence.get("most_rejected_rca_categories"))
    with insight_columns[2]:
        st.markdown("**Most Modified Severity Levels**")
        _render_count_chart(intelligence.get("most_modified_severity_levels"))

    try:
        dataset = api.review_feedback_dataset(limit=1000)
    except ApiClientError as error:
        show_api_error(error)
        return
    records = dataset.get("items", [])
    if not isinstance(records, list):
        st.error("Review feedback dataset response has an invalid shape.")
        return
    jsonl = "\n".join(
        json.dumps(record, ensure_ascii=False, separators=(",", ":"))
        for record in records
        if isinstance(record, dict)
    )
    st.download_button(
        "Download feedback dataset (JSONL)",
        data=jsonl,
        file_name="rca-review-feedback.jsonl",
        mime="application/x-ndjson",
        disabled=not records,
    )
    if dataset.get("next_cursor"):
        st.caption(
            "The download contains this page (up to 1,000 records). "
            "Use the dataset API cursor to retrieve subsequent pages."
        )


def _render_dataset_metrics() -> None:
    st.subheader("Evaluation Dataset")
    try:
        stats = get_api_client().evaluation_dataset_stats()
    except ApiClientError as error:
        show_api_error(error)
        return
    _render_metrics(
        stats,
        (
            ("Total Samples", "total_samples", "count"),
            ("Approved Samples", "approved_samples", "count"),
            ("Modified Samples", "modified_samples", "count"),
            ("Rejected Samples", "rejected_samples", "count"),
            ("Approval", "approval_rate", "percent"),
            ("Modification", "modification_rate", "percent"),
            ("Rejection", "rejection_rate", "percent"),
        ),
    )
    columns = st.columns(2)
    with columns[0]:
        st.markdown("**Top Corrections**")
        _render_count_chart(stats.get("top_corrections"))
    with columns[1]:
        st.markdown("**Most Modified RCA Categories**")
        _render_count_chart(stats.get("most_modified_rca_categories"))
    st.caption("Browse, filter, and export samples on the Evaluation Dataset page.")


def _render_ground_truth_metrics() -> None:
    st.subheader("Ground Truth Accuracy")
    try:
        metrics = get_api_client().evaluation_metrics()
    except ApiClientError as error:
        show_api_error(error)
        return
    _render_metrics(
        metrics,
        (
            ("Overall Accuracy", "overall_accuracy", "percent"),
            ("Root Cause", "root_cause_accuracy", "percent"),
            ("Severity", "severity_accuracy", "percent"),
            ("Impact", "impact_accuracy", "percent"),
            ("Consequences", "consequence_accuracy", "percent"),
            (
                "Recommendation Acceptance",
                "recommendation_acceptance_rate",
                "percent",
            ),
            ("Approval", "approval_rate", "percent"),
            ("Modification", "modification_rate", "percent"),
            ("Rejection", "rejection_rate", "percent"),
        ),
    )
    columns = st.columns(3)
    with columns[0]:
        st.markdown("**Accuracy by Category**")
        _render_accuracy_chart(metrics.get("category_accuracy"))
    with columns[1]:
        st.markdown("**Top Modified Categories**")
        _render_count_chart(metrics.get("top_modified_categories"))
    with columns[2]:
        st.markdown("**Accuracy Trends · Weekly**")
        _render_accuracy_trend(metrics.get("accuracy_trends"))
    st.caption(
        f"Field accuracy uses {metrics.get('evaluated_samples', 0)} "
        "approved or modified reviews. Rejected reviews lack corrected RCA "
        "ground truth and are excluded from field-accuracy denominators."
    )


def _render_corpus_metrics() -> None:
    st.subheader("Real Incident Corpus")
    try:
        metrics = get_api_client().corpus_metrics()
    except ApiClientError as error:
        show_api_error(error)
        return
    _render_metrics(
        metrics,
        (
            ("Corpus Incidents", "total_incidents", "count"),
            ("Linked Reports", "linked_incidents", "count"),
            ("Evaluated Reports", "evaluated_incidents", "count"),
            ("Corpus Accuracy", "corpus_accuracy", "percent"),
            ("Root Cause Accuracy", "root_cause_accuracy", "percent"),
            ("Severity Accuracy", "severity_accuracy", "percent"),
            ("Impact Accuracy", "impact_accuracy", "percent"),
            ("Consequence Accuracy", "consequence_accuracy", "percent"),
            (
                "Generated/Reviewed Agreement",
                "generated_reviewed_agreement_rate",
                "percent",
            ),
            (
                "Reviewed/Ground-Truth Agreement",
                "reviewed_ground_truth_agreement_rate",
                "percent",
            ),
        ),
    )
    st.caption("Browse, edit, and import labelled incidents on the Incident Corpus page.")


def _render_github_metrics() -> None:
    st.subheader("GitHub Actions Integration")
    try:
        metrics = get_api_client().github_integration_metrics()
    except ApiClientError as error:
        show_api_error(error)
        return
    _render_metrics(
        metrics,
        (
            ("GitHub-Created Runs", "imported_runs", "count"),
            ("Linked Incidents", "linked_incidents", "count"),
            ("Investigation Attempts", "investigation_attempts", "count"),
            ("Investigation Success Rate", "investigation_success_rate", "percent"),
            ("Review Outcomes", "review_count", "count"),
            ("Approval Rate", "approval_rate", "percent"),
            ("Rejection Rate", "rejection_rate", "percent"),
            ("Modification Rate", "modification_rate", "percent"),
        ),
    )
    st.caption(
        "Review outcomes include persisted human reviews linked to GitHub-created incidents. "
        "Investigation success is successful runs divided by attempted investigations."
    )



def _render_quality_metrics(data: dict[str, Any]) -> None:
    st.subheader("RCA Quality Metrics")
    columns = st.columns(2)
    with columns[0]:
        st.markdown("**Confidence Distribution**")
        _render_count_chart(data.get("confidence_distribution"))
        st.markdown("**Severity Distribution**")
        _render_count_chart(data.get("severity_distribution"))
    with columns[1]:
        st.markdown("**Root Cause Categories**")
        _render_count_chart(data.get("root_cause_categories"))


def _render_langgraph_metrics(data: dict[str, Any]) -> None:
    st.subheader("LangGraph Metrics")
    _render_metrics(
        data,
        (
            ("Tracked Investigations", "tracked_investigations", "count"),
            (
                "Multi-Agent Investigations",
                "multi_agent_investigation_count",
                "count",
            ),
        ),
    )
    tracking_note = data.get("tracking_note")
    if isinstance(tracking_note, str) and tracking_note:
        st.caption(tracking_note)
    columns = st.columns(2)
    with columns[0]:
        st.markdown("**Agent Participation**")
        _render_agent_chart(data.get("agent_participation"))
    with columns[1]:
        st.markdown("**Agent Routing Frequency · Most Active Agents**")
        _render_count_chart(data.get("agent_routing_frequency"))
        active_agents = data.get("most_active_agents")
        if isinstance(active_agents, list):
            st.dataframe(active_agents, hide_index=True, use_container_width=True)


def _render_benchmark_metrics(data: dict[str, Any]) -> None:
    st.subheader("Benchmark Metrics")
    status = data.get("status", "pending")
    status_text = str(status).replace("_", " ").title()
    columns = st.columns(4)
    for column, (label, key) in zip(
        columns,
        (
            ("PASS", "pass_count"),
            ("PARTIAL PASS", "partial_pass_count"),
            ("PENDING", "pending_count"),
            ("Coverage", "coverage_percentage"),
        ),
        strict=True,
    ):
        value = data.get(key)
        if value is None:
            display = "—"
        elif key == "coverage_percentage":
            display = f"{float(value):.1f}%"
        else:
            display = str(value)
        column.metric(label, display)
    st.info(f"Benchmark status: {status_text}. {data.get('message', '')}")


def _render_audit_metrics(data: dict[str, Any]) -> None:
    st.subheader("Audit Metrics")
    _render_metrics(
        data,
        (
            ("Validation Failures", "validation_failures", "count"),
            ("Total Retries", "total_retries", "count"),
            ("Reports Retried", "reports_retried", "count"),
            ("Retry Rate", "retry_rate", "percent"),
        ),
    )
    st.markdown("**Most Common Rejection Rules**")
    _render_count_chart(data.get("most_common_rejection_rules"))


def _render_metrics(
    data: dict[str, Any],
    definitions: tuple[tuple[str, str, str], ...],
) -> None:
    columns = st.columns(len(definitions))
    for column, (label, key, format_type) in zip(columns, definitions, strict=True):
        value = data.get(key)
        if value is None:
            display = "—"
        elif format_type == "percent":
            display = f"{float(value):.1%}"
        else:
            display = str(value)
        column.metric(label, display)


def _render_count_chart(value: object) -> None:
    counts = _count_mapping(value)
    if counts:
        st.bar_chart({"Count": counts})
    else:
        st.info("No data recorded.")


def _render_agent_chart(value: object) -> None:
    if not isinstance(value, list):
        st.info("No agent participation recorded.")
        return
    counts = {
        str(item["agent"]): int(item["investigation_count"])
        for item in value
        if isinstance(item, dict)
        and isinstance(item.get("agent"), str)
        and isinstance(item.get("investigation_count"), int)
    }
    if counts:
        st.bar_chart({"Investigations": counts})
    else:
        st.info("No agent participation recorded.")


def _render_trend_chart(value: object) -> None:
    if not isinstance(value, list):
        st.info("No review trends recorded.")
        return
    counts = {
        str(item["week"]): int(item["count"])
        for item in value
        if isinstance(item, dict)
        and isinstance(item.get("week"), str)
        and isinstance(item.get("count"), int)
    }
    if counts:
        st.line_chart({"Reviews": counts})
    else:
        st.info("No review trends recorded.")


def _render_accuracy_chart(value: object) -> None:
    if not isinstance(value, list):
        st.info("No accuracy comparisons recorded.")
        return
    scores = {
        str(item["category"]): float(item["accuracy"]) * 100
        for item in value
        if isinstance(item, dict)
        and isinstance(item.get("category"), str)
        and isinstance(item.get("accuracy"), (int, float))
    }
    if scores:
        st.bar_chart({"Accuracy %": scores})
    else:
        st.info("No accuracy comparisons recorded.")


def _render_accuracy_trend(value: object) -> None:
    if not isinstance(value, list):
        st.info("No accuracy trends recorded.")
        return
    scores = {
        str(item["week"]): float(item["overall_accuracy"]) * 100
        for item in value
        if isinstance(item, dict)
        and isinstance(item.get("week"), str)
        and isinstance(item.get("overall_accuracy"), (int, float))
    }
    if scores:
        st.line_chart({"Overall Accuracy %": scores})
    else:
        st.info("No accuracy trends recorded.")


def _count_mapping(value: object) -> dict[str, int]:
    if not isinstance(value, list):
        return {}
    return {
        str(item["label"]): int(item["count"])
        for item in value
        if isinstance(item, dict)
        and isinstance(item.get("label"), str)
        and isinstance(item.get("count"), int)
    }
