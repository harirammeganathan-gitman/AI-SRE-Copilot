import json

import streamlit as st

from frontend.api_client import ApiClient, ApiClientError
from frontend.ui import (
    get_api_client,
    render_rca_report,
    render_review_metrics,
    show_api_error,
)


def render() -> None:
    st.title("RCA reports")
    st.caption("Browse saved investigations, inspect citations, and export a report as JSON.")
    api = get_api_client()

    st.subheader("Human Review Metrics")
    try:
        render_review_metrics(api.get_rca_review_metrics())
    except ApiClientError as error:
        show_api_error(error)

    try:
        incidents = api.list_incidents(limit=200).get("items", [])
    except ApiClientError as error:
        show_api_error(error)
        return
    incident_by_id = {item["incident_id"]: item for item in incidents}
    incident_options = ["", *incident_by_id]
    incident_filter = st.selectbox(
        "Filter by incident",
        incident_options,
        format_func=lambda value: (
            "All incidents"
            if not value
            else f"{incident_by_id[value]['incident_number']} · "
            f"{incident_by_id[value]['title']}"
        ),
    )
    filter_key = incident_filter or "all"
    items_key = f"rca_report_items_{filter_key}"
    cursor_key = f"rca_report_cursor_{filter_key}"
    if st.button("Refresh reports"):
        st.session_state[items_key] = None
        st.session_state[cursor_key] = None

    if st.session_state.get(items_key) is None:
        try:
            result = api.list_rca_reports(
                limit=50,
                incident_id=incident_filter or None,
            )
        except ApiClientError as error:
            show_api_error(error)
            return
        st.session_state[items_key] = result.get("items", [])
        st.session_state[cursor_key] = result.get("next_cursor")

    reports = st.session_state[items_key]
    if not reports:
        st.info("No RCA reports were found for this incident filter.")
        return

    report_by_id = {item["report_id"]: item for item in reports}

    def report_label(report_id: str) -> str:
        report = report_by_id[report_id]
        incident_id = report.get("incident_id", "")
        incident_number = incident_by_id.get(incident_id, {}).get("incident_number", incident_id)
        return (
            f"{report.get('generated_at', '')[:19]} · {incident_number} · "
            f"v{report.get('version', 1)} · {report.get('severity', 'unknown')}"
        )

    selected_id = st.selectbox(
        "Report",
        list(report_by_id),
        format_func=report_label,
        key=f"selected_rca_report_{filter_key}",
    )

    try:
        with st.spinner("Loading report details..."):
            report = api.get_rca_report(selected_id)
    except ApiClientError as error:
        show_api_error(error)
        return

    st.caption(
        f"Report ID: {report['report_id']} · Version {report['version']} · "
        f"Status: {report['status']}"
    )
    render_rca_report(report)
    _render_reviewer_actions(api, report)
    st.download_button(
        "Download JSON",
        data=json.dumps(report, indent=2, ensure_ascii=False),
        file_name=f"rca-{report['report_id']}.json",
        mime="application/json",
        type="primary",
    )
    next_cursor = st.session_state.get(cursor_key)
    if next_cursor and st.button("Load older reports"):
        try:
            older = api.list_rca_reports(
                limit=50,
                cursor=next_cursor,
                incident_id=incident_filter or None,
            )
        except ApiClientError as error:
            show_api_error(error)
        else:
            st.session_state[items_key].extend(older.get("items", []))
            st.session_state[cursor_key] = older.get("next_cursor")
            st.rerun()


def _render_reviewer_actions(api: ApiClient, report: dict[str, object]) -> None:
    st.subheader("Reviewer Actions")
    report_id = report.get("report_id")
    if not isinstance(report_id, str):
        st.error("Cannot review an RCA report without its report ID.")
        return
    reviewer_notes = st.text_area(
        "Reviewer Notes",
        key=f"review_notes_{report_id}",
        max_chars=4000,
    )
    with st.expander("Modified RCA content", expanded=False):
        root_cause = st.text_input(
            "Root Cause",
            value=str(report.get("root_cause") or ""),
            key=f"review_root_cause_{report_id}",
        )
        impact = st.text_input(
            "Impact",
            value=str(report.get("impact") or ""),
            key=f"review_impact_{report_id}",
        )
        consequences = st.text_area(
            "Consequences (one per line)",
            value="\n".join(_consequence_claims(report)),
            key=f"review_consequences_{report_id}",
        )
        severity = st.selectbox(
            "Severity",
            ("P1", "P2", "P3", "P4", "unknown"),
            index=_severity_index(report.get("severity")),
            key=f"review_severity_{report_id}",
        )
        report_confidence = report.get("confidence_score")
        confidence_value = (
            float(report_confidence)
            if isinstance(report_confidence, (int, float))
            and not isinstance(report_confidence, bool)
            else 0.0
        )
        confidence = st.number_input(
            "Confidence",
            min_value=0.0,
            max_value=1.0,
            value=confidence_value,
            step=0.01,
            key=f"review_confidence_{report_id}",
        )
        recommendations = st.text_area(
            "Recommendations (one per line)",
            value="\n".join(_string_list(report.get("recommendations"))),
            key=f"review_recommendations_{report_id}",
        )
        preventive_actions = st.text_area(
            "Preventive Actions (one per line)",
            value="\n".join(_string_list(report.get("preventive_actions"))),
            key=f"review_preventive_actions_{report_id}",
        )
        limitations = st.text_area(
            "Limitations (one per line)",
            value="\n".join(_string_list(report.get("limitations"))),
            key=f"review_limitations_{report_id}",
        )

    action_columns = st.columns(3)
    actions = (
        ("Approve RCA", "approved"),
        ("Reject RCA", "rejected"),
        ("Modify RCA", "modified"),
    )
    selected_action = next(
        (
            status
            for column, (label, status) in zip(action_columns, actions, strict=True)
            if column.button(label, key=f"{label}_{report_id}")
        ),
        None,
    )
    if selected_action is not None:
        modified_rca = None
        if selected_action == "modified":
            modified_rca = {
                "root_cause": root_cause,
                "impact": impact,
                "consequences": _lines(consequences),
                "severity": severity,
                "confidence_score": confidence,
                "recommendations": _lines(recommendations),
                "preventive_actions": _lines(preventive_actions),
                "limitations": _lines(limitations),
            }
        try:
            api.review_rca(
                report_id=report_id,
                review_status=selected_action,
                review_notes=reviewer_notes,
                optional_modified_rca=modified_rca,
            )
        except ApiClientError as error:
            show_api_error(error)
        else:
            st.success(f"RCA review recorded: {selected_action}.")

    try:
        history = api.list_rca_review_history(report_id)
    except ApiClientError as error:
        show_api_error(error)
        return
    st.subheader("Review History")
    reviews = history.get("reviews", [])
    if not isinstance(reviews, list) or not reviews:
        st.info("No reviewer actions have been recorded for this report.")
        return
    for review in reviews:
        if not isinstance(review, dict):
            st.error("Review history contains an invalid entry.")
            return
        st.markdown(
            f"**{review.get('review_status', 'unknown')}** · "
            f"{review.get('reviewed_at', 'timestamp not reported')}"
        )
        notes = review.get("review_notes")
        if isinstance(notes, str) and notes:
            st.text(f"Reviewer Notes: {notes}")
        modified = review.get("modified_rca")
        if isinstance(modified, dict):
            st.json(modified)


def _severity_index(value: object) -> int:
    severities = ("P1", "P2", "P3", "P4", "unknown")
    return severities.index(value) if value in severities else 4


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def _consequence_claims(report: dict[str, object]) -> list[str]:
    evidence = report.get("evidence")
    if not isinstance(evidence, list):
        return []
    return [
        claim
        for item in evidence
        if isinstance(item, dict)
        and item.get("category") == "consequence"
        and isinstance((claim := item.get("claim")), str)
    ]


def _lines(value: str) -> list[str]:
    return [line.strip() for line in value.splitlines() if line.strip()]
