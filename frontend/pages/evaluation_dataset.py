import csv
import io
import json
import math
from typing import Any

import streamlit as st

from frontend.api_client import ApiClientError
from frontend.ui import get_api_client, show_api_error


def render() -> None:
    st.title("Evaluation Dataset")
    st.caption(
        "Explore reviewed RCA samples for offline evaluation. "
        "This dataset does not update RCA generation or validation."
    )
    api = get_api_client()
    try:
        stats = api.evaluation_dataset_stats()
    except ApiClientError as error:
        show_api_error(error)
        return
    _render_statistics(stats)

    st.subheader("Dataset Explorer")
    filters = st.columns(5)
    with filters[0]:
        search = st.text_input("Search RCA content")
    with filters[1]:
        approval_status = st.selectbox(
            "Approval status",
            ("All", "approved", "modified", "rejected"),
        )
    with filters[2]:
        severity = st.selectbox(
            "Generated severity",
            ("All", "P1", "P2", "P3", "P4", "unknown"),
        )
    with filters[3]:
        category = st.text_input("Evidence category")
    with filters[4]:
        sort_by = st.selectbox(
            "Sort by",
            ("reviewed_at", "severity", "root_cause", "confidence_score", "approval_status"),
        )

    options = st.columns(2)
    with options[0]:
        sort_order = st.selectbox("Sort order", ("desc", "asc"))
    with options[1]:
        page_size = int(st.selectbox("Rows per page", (10, 25, 50, 100), index=1))

    page_count = max(1, math.ceil(int(stats.get("total_samples", 0)) / page_size))
    page = int(st.number_input("Page", min_value=1, max_value=page_count, value=1, step=1))
    parameters: dict[str, Any] = {
        "search": search or None,
        "approval_status": None if approval_status == "All" else approval_status,
        "severity": None if severity == "All" else severity,
        "category": category or None,
        "sort_by": sort_by,
        "sort_order": sort_order,
        "page": page,
        "page_size": page_size,
    }
    try:
        result = api.evaluation_dataset(**parameters)
    except ApiClientError as error:
        show_api_error(error)
        return

    total_samples = int(result.get("total_samples", 0))
    filtered_page_count = max(1, math.ceil(total_samples / page_size))
    if page > filtered_page_count:
        page = filtered_page_count
        parameters["page"] = page
        try:
            result = api.evaluation_dataset(**parameters)
        except ApiClientError as error:
            show_api_error(error)
            return

    records = result.get("items", [])
    if not isinstance(records, list) or not all(
        isinstance(record, dict) for record in records
    ):
        st.error("Evaluation dataset response has an invalid shape.")
        return
    total_samples = int(result.get("total_samples", 0))
    st.caption(
        f"{total_samples} matching samples · Page {page} of "
        f"{max(1, math.ceil(total_samples / page_size))}"
    )
    display_rows = [_display_record(record) for record in records]
    if display_rows:
        st.dataframe(display_rows, hide_index=True, use_container_width=True)
    else:
        st.info("No evaluation samples match these filters.")

    st.subheader("Export current page")
    export_columns = st.columns(3)
    for column, file_format, mime_type in zip(
        export_columns,
        ("JSON", "JSONL", "CSV"),
        ("application/json", "application/x-ndjson", "text/csv"),
        strict=True,
    ):
        column.download_button(
            f"Download {file_format}",
            data=_export_records(records, file_format),
            file_name=f"rca-evaluation-dataset-page-{page}.{file_format.lower()}",
            mime=mime_type,
            disabled=not records,
        )
    st.caption("Exports contain the current filtered page only.")


def _render_statistics(stats: dict[str, Any]) -> None:
    st.subheader("Dataset Statistics")
    definitions = (
        ("Total Samples", "total_samples", "count"),
        ("Approved Samples", "approved_samples", "count"),
        ("Modified Samples", "modified_samples", "count"),
        ("Rejected Samples", "rejected_samples", "count"),
        ("Approval", "approval_rate", "percent"),
        ("Modification", "modification_rate", "percent"),
        ("Rejection", "rejection_rate", "percent"),
    )
    columns = st.columns(len(definitions))
    for column, (label, key, kind) in zip(columns, definitions, strict=True):
        value = stats.get(key, 0)
        display = f"{float(value):.1%}" if kind == "percent" else str(value)
        column.metric(label, display)


def _display_record(record: dict[str, Any]) -> dict[str, str]:
    return {
        "Generated RCA": json.dumps(
            record.get("generated_rca", {}),
            ensure_ascii=False,
            sort_keys=True,
        ),
        "Reviewed RCA": json.dumps(
            record.get("reviewed_rca", {}),
            ensure_ascii=False,
            sort_keys=True,
        ),
        "Approval Status": str(record.get("approval_status", "")),
        "Review Timestamp": str(record.get("reviewed_at", "")),
    }


def _export_records(records: list[dict[str, Any]], file_format: str) -> str:
    normalized_format = file_format.upper()
    if normalized_format == "JSON":
        return json.dumps(records, ensure_ascii=False, indent=2)
    if normalized_format == "JSONL":
        return "\n".join(
            json.dumps(record, ensure_ascii=False, separators=(",", ":"))
            for record in records
        )
    if normalized_format == "CSV":
        output = io.StringIO(newline="")
        writer = csv.DictWriter(
            output,
            fieldnames=(
                "generated_rca",
                "reviewed_rca",
                "approval_status",
                "reviewed_at",
            ),
        )
        writer.writeheader()
        for record in records:
            writer.writerow(
                {
                    "generated_rca": json.dumps(
                        record.get("generated_rca", {}),
                        ensure_ascii=False,
                        sort_keys=True,
                    ),
                    "reviewed_rca": json.dumps(
                        record.get("reviewed_rca", {}),
                        ensure_ascii=False,
                        sort_keys=True,
                    ),
                    "approval_status": record.get("approval_status", ""),
                    "reviewed_at": record.get("reviewed_at", ""),
                }
            )
        return output.getvalue()
    raise ValueError(f"Unsupported dataset export format: {file_format}")
