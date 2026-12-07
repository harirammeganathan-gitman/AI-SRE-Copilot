import json
import math
from typing import Any

import streamlit as st

from frontend.api_client import ApiClientError
from frontend.corpus_import import parse_corpus_import
from frontend.ui import get_api_client, show_api_error


def render() -> None:
    st.title("Incident Corpus")
    st.caption(
        "Manage labelled real incidents and compare linked reports with "
        "ground-truth and reviewer snapshots."
    )
    api = get_api_client()
    try:
        metrics = api.corpus_metrics()
    except ApiClientError as error:
        show_api_error(error)
        metrics = {}
    _render_metrics(metrics)

    st.subheader("Corpus Explorer")
    filters = st.columns(4)
    with filters[0]:
        search = st.text_input("Search incidents")
    with filters[1]:
        severity = st.selectbox(
            "Expected severity",
            ("All", "P1", "P2", "P3", "P4", "unknown"),
        )
    with filters[2]:
        source_name = st.text_input("Source name")
    with filters[3]:
        linked_filter = st.selectbox("RCA linkage", ("All", "Linked", "Unlinked"))
    page_size = int(st.selectbox("Rows per page", (10, 25, 50, 100), index=1))
    linked = (
        None
        if linked_filter == "All"
        else linked_filter == "Linked"
    )
    filter_state = (search, severity, source_name, linked_filter, page_size)
    if st.session_state.get("incident_corpus_filter_state") != filter_state:
        st.session_state["incident_corpus_page"] = 1
        st.session_state["incident_corpus_filter_state"] = filter_state
    parameters = {
        "search": search or None,
        "severity": None if severity == "All" else severity,
        "source_name": source_name or None,
        "linked": linked,
        "page": 1,
        "page_size": page_size,
    }
    try:
        page_data = api.list_corpus(**parameters)
    except ApiClientError as error:
        show_api_error(error)
        page_data = {"items": [], "total": 0}
    total = int(page_data.get("total", 0))
    page_count = max(1, math.ceil(total / page_size))
    requested_page = int(st.session_state.get("incident_corpus_page", 1))
    st.session_state["incident_corpus_page"] = min(requested_page, page_count)
    page_number = int(
        st.number_input(
            "Page",
            min_value=1,
            max_value=page_count,
            step=1,
            key="incident_corpus_page",
        )
    )
    if page_number > 1:
        parameters["page"] = page_number
        try:
            page_data = api.list_corpus(**parameters)
        except ApiClientError as error:
            show_api_error(error)
            page_data = {"items": [], "total": total}
    entries = page_data.get("items", [])
    if not isinstance(entries, list) or not all(
        isinstance(entry, dict) for entry in entries
    ):
        st.error("Incident corpus response has an invalid shape.")
        return
    st.caption(f"{total} matching incidents · Page {page_number} of {page_count}")
    if entries:
        st.dataframe(
            [_display_entry(entry) for entry in entries],
            hide_index=True,
            use_container_width=True,
        )
    else:
        st.info("No incidents match these filters.")

    _render_entry_editor(api, entries)
    _render_import(api)


def _render_metrics(metrics: dict[str, Any]) -> None:
    st.subheader("Corpus Metrics")
    definitions = (
        ("Total Incidents", "total_incidents", "count"),
        ("Linked Incidents", "linked_incidents", "count"),
        ("Evaluated Incidents", "evaluated_incidents", "count"),
        ("Corpus Accuracy", "corpus_accuracy", "percent"),
        ("Root Cause", "root_cause_accuracy", "percent"),
        ("Severity", "severity_accuracy", "percent"),
        ("Impact", "impact_accuracy", "percent"),
        ("Consequences", "consequence_accuracy", "percent"),
    )
    columns = st.columns(4)
    for index, (label, key, kind) in enumerate(definitions):
        value = metrics.get(key)
        if value is None:
            display = "—"
        elif kind == "percent":
            display = f"{float(value):.1%}"
        else:
            display = str(value)
        columns[index % 4].metric(label, display)
    st.caption(
        "Generated/reviewed agreement: "
        f"{_format_percent(metrics.get('generated_reviewed_agreement_rate'))} · "
        "Reviewed/ground-truth agreement: "
        f"{_format_percent(metrics.get('reviewed_ground_truth_agreement_rate'))}. "
        "Accuracy is macro-averaged over available RCA fields; missing values "
        "are excluded."
    )


def _render_entry_editor(api: Any, entries: list[dict[str, Any]]) -> None:
    st.subheader("Create or Update Incident")
    ids = [str(entry["corpus_id"]) for entry in entries]
    selection = st.selectbox(
        "Edit existing entry",
        ("New entry", *ids),
        format_func=lambda value: (
            "New entry"
            if value == "New entry"
            else next(
                (
                    f"{entry.get('external_id')} · {entry.get('title')}"
                    for entry in entries
                    if str(entry["corpus_id"]) == value
                ),
                value,
            )
        ),
    )
    existing = next(
        (entry for entry in entries if str(entry["corpus_id"]) == selection),
        None,
    )
    with st.form("incident-corpus-entry-form"):
        first, second, third = st.columns(3)
        external_id = first.text_input(
            "External incident ID",
            value=str(existing.get("external_id", "")) if existing else "",
        )
        source_name = second.text_input(
            "Source name",
            value=str(existing.get("source_name", "manual")) if existing else "manual",
        )
        title = third.text_input(
            "Title",
            value=str(existing.get("title", "")) if existing else "",
        )
        description = st.text_area(
            "Description",
            value=str(existing.get("description", "")) if existing else "",
        )
        first, second, third = st.columns(3)
        severity_options = ("P1", "P2", "P3", "P4", "unknown")
        previous_severity = existing.get("expected_severity") if existing else "P3"
        severity_index = (
            severity_options.index(previous_severity)
            if previous_severity in severity_options
            else 2
        )
        expected_severity = first.selectbox(
            "Expected severity",
            severity_options,
            index=severity_index,
        )
        service_name = second.text_input(
            "Service name",
            value=str(existing.get("service_name") or "") if existing else "",
        )
        occurred_at = third.text_input(
            "Occurred at (ISO 8601 with timezone)",
            value=str(existing.get("occurred_at") or "") if existing else "",
        )
        expected_root_cause = st.text_area(
            "Expected root cause",
            value=str(existing.get("expected_root_cause", "")) if existing else "",
        )
        expected_impact = st.text_area(
            "Expected impact",
            value=str(existing.get("expected_impact", "")) if existing else "",
        )
        consequence_value = (
            "\n".join(existing.get("expected_consequences", []))
            if existing
            else ""
        )
        expected_consequences = st.text_area(
            "Expected consequences (one per line)",
            value=consequence_value,
        )
        first, second = st.columns(2)
        source_url = first.text_input(
            "Source URL",
            value=str(existing.get("source_url") or "") if existing else "",
        )
        report_id = second.text_input(
            "Linked RCA report ID (optional)",
            value=str(existing.get("report_id") or "") if existing else "",
        )
        submitted = st.form_submit_button(
            "Update entry" if existing else "Create entry",
            type="primary",
        )
    if not submitted:
        return
    payload: dict[str, Any] = {
        "external_id": external_id,
        "source_name": source_name,
        "title": title,
        "description": description,
        "occurred_at": occurred_at or None,
        "service_name": service_name or None,
        "expected_root_cause": expected_root_cause,
        "expected_severity": expected_severity,
        "expected_impact": expected_impact,
        "expected_consequences": [
            item.strip() for item in expected_consequences.splitlines() if item.strip()
        ],
        "source_url": source_url or None,
        "report_id": report_id or None,
    }
    try:
        if existing:
            api.update_corpus_entry(str(existing["corpus_id"]), payload)
            st.success("Corpus incident updated.")
        else:
            api.create_corpus_entry(payload)
            st.success("Corpus incident created.")
    except ApiClientError as error:
        show_api_error(error)
        return
    st.rerun()


def _render_import(api: Any) -> None:
    st.subheader("Import Incidents")
    st.caption(
        "Import up to 500 records per batch. CSV expected_consequences can be "
        "a JSON array or semicolon-separated text."
    )
    uploaded_file = st.file_uploader(
        "Corpus data file",
        type=["json", "jsonl", "ndjson", "csv"],
        key="corpus-import-file",
        help="Maximum file size: 10 MiB. Imports are limited to 500 records.",
    )
    if uploaded_file is None or not st.button("Import corpus file"):
        return
    try:
        records = parse_corpus_import(
            uploaded_file.getvalue(),
            uploaded_file.name,
        )
        result = api.import_corpus(records)
    except ValueError as error:
        st.error(str(error))
        return
    except ApiClientError as error:
        show_api_error(error)
        return
    st.success(f"Imported {result.get('imported_count', 0)} incident records.")
    st.rerun()


def _display_entry(entry: dict[str, Any]) -> dict[str, str]:
    return {
        "External ID": str(entry.get("external_id", "")),
        "Source": str(entry.get("source_name", "")),
        "Title": str(entry.get("title", "")),
        "Expected Severity": str(entry.get("expected_severity", "")),
        "Expected Root Cause": str(entry.get("expected_root_cause", "")),
        "Expected Impact": str(entry.get("expected_impact", "")),
        "Expected Consequences": "; ".join(
            str(item) for item in entry.get("expected_consequences", [])
        ),
        "Generated RCA": _json_field(entry.get("generated_rca")),
        "Review Status": str(entry.get("review_status") or "Not reviewed"),
        "Reviewed RCA": _json_field(entry.get("reviewed_rca")),
        "Report ID": str(entry.get("report_id") or ""),
    }


def _json_field(value: object) -> str:
    if not isinstance(value, dict):
        return "—"
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _format_percent(value: object) -> str:
    if not isinstance(value, (int, float)):
        return "N/A"
    return f"{float(value):.1%}"
