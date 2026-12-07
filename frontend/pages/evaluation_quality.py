import json
from typing import Any

import streamlit as st

from frontend.api_client import ApiClientError
from frontend.ui import get_api_client, show_api_error

_CURSOR_KEY = "evaluation_quality_cursor"
_HISTORY_KEY = "evaluation_quality_cursor_history"


def render() -> None:
    st.title("Evaluation Quality")
    st.caption(
        "Ground-truth scorecards and generated-versus-reviewed RCA comparisons."
    )
    api = get_api_client()
    try:
        metrics = api.evaluation_metrics()
    except ApiClientError as error:
        show_api_error(error)
        return

    st.subheader("Accuracy Scorecards")
    _render_scorecards(metrics)
    st.caption(
        f"{metrics.get('evaluated_samples', 0)} of "
        f"{metrics.get('total_reviews', 0)} reviews have usable ground truth. "
        "Rejected reviews without a corrected RCA are excluded from field accuracy."
    )

    columns = st.columns(3)
    with columns[0]:
        st.markdown("**Category Accuracy**")
        _render_category_chart(metrics.get("category_accuracy"))
    with columns[1]:
        st.markdown("**Top Modified Categories**")
        _render_modified_chart(metrics.get("top_modified_categories"))
    with columns[2]:
        st.markdown("**Overall Accuracy Trend · Weekly**")
        _render_trend_chart(metrics.get("accuracy_trends"))

    st.subheader("Evaluation Records")
    st.caption(
        "Generated versions are immutable report snapshots. Approved reviews "
        "use that version as accepted ground truth; modified reviews use the "
        "reviewer snapshot. Rejected reviews have no reviewed RCA snapshot."
    )
    cursor = st.session_state.get(_CURSOR_KEY)
    try:
        page = api.evaluation_comparison(limit=100, cursor=cursor)
    except ApiClientError as error:
        show_api_error(error)
        return
    records = page.get("items", [])
    if not isinstance(records, list) or not all(
        isinstance(record, dict) for record in records
    ):
        st.error("Evaluation comparison response has an invalid shape.")
        return
    if records:
        st.dataframe(
            [_comparison_row(record) for record in records],
            hide_index=True,
            use_container_width=True,
        )
    else:
        st.info("No review comparison records are available.")

    previous_columns = st.columns(2)
    history = st.session_state.get(_HISTORY_KEY, [])
    if not isinstance(history, list):
        history = []
    with previous_columns[0]:
        if st.button("Previous comparison page", disabled=not history):
            st.session_state[_CURSOR_KEY] = history.pop() if history else None
            st.session_state[_HISTORY_KEY] = history
            st.rerun()
    next_cursor = page.get("next_cursor")
    with previous_columns[1]:
        if st.button("Next comparison page", disabled=not next_cursor):
            history.append(cursor)
            st.session_state[_CURSOR_KEY] = next_cursor
            st.session_state[_HISTORY_KEY] = history
            st.rerun()


def _render_scorecards(metrics: dict[str, Any]) -> None:
    definitions = (
        ("Overall Accuracy", "overall_accuracy"),
        ("Root Cause Accuracy", "root_cause_accuracy"),
        ("Severity Accuracy", "severity_accuracy"),
        ("Impact Accuracy", "impact_accuracy"),
        ("Consequence Accuracy", "consequence_accuracy"),
        (
            "Recommendation Acceptance",
            "recommendation_acceptance_rate",
        ),
        ("Approval Rate", "approval_rate"),
        ("Modification Rate", "modification_rate"),
        ("Rejection Rate", "rejection_rate"),
    )
    columns = st.columns(5)
    for index, (label, key) in enumerate(definitions):
        if index and index % 5 == 0:
            columns = st.columns(5)
        value = metrics.get(key)
        display = "—" if value is None else f"{float(value):.1%}"
        columns[index % 5].metric(label, display)


def _render_category_chart(value: object) -> None:
    if not isinstance(value, list):
        st.info("No category accuracy data is available.")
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
        st.info("No category accuracy data is available.")


def _render_modified_chart(value: object) -> None:
    if not isinstance(value, list):
        st.info("No modified categories are recorded.")
        return
    counts = {
        str(item["label"]): int(item["count"])
        for item in value
        if isinstance(item, dict)
        and isinstance(item.get("label"), str)
        and isinstance(item.get("count"), int)
    }
    if counts:
        st.bar_chart({"Modified reviews": counts})
    else:
        st.info("No modified categories are recorded.")


def _render_trend_chart(value: object) -> None:
    if not isinstance(value, list):
        st.info("No accuracy trend is available.")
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
        st.info("No accuracy trend is available.")


def _comparison_row(record: dict[str, Any]) -> dict[str, str]:
    reviewed = record.get("reviewed_rca")
    return {
        "Review Timestamp": str(record.get("reviewed_at", "")),
        "Approval Status": str(record.get("approval_status", "")),
        "Generated RCA": json.dumps(
            record.get("generated_rca", {}),
            ensure_ascii=False,
            sort_keys=True,
        ),
        "Reviewed RCA": (
            json.dumps(reviewed, ensure_ascii=False, sort_keys=True)
            if isinstance(reviewed, dict)
            else "Not supplied for rejected review"
        ),
        "Field-Level Comparison": json.dumps(
            record.get("field_comparison", {}),
            ensure_ascii=False,
            sort_keys=True,
        ),
        "Recommendation Acceptance": (
            f"{float(record['recommendation_acceptance']):.1%}"
            if record.get("recommendation_acceptance") is not None
            else "N/A"
        ),
    }
