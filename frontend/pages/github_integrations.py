from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import streamlit as st

from frontend.api_client import ApiClientError
from frontend.ui import (
    get_api_client,
    is_demo_mode,
    render_demo_mode_banner,
    show_api_error,
)


def render() -> None:
    demo_mode = is_demo_mode()
    st.title("GitHub Integrations")
    st.caption(
        "Import failed Actions runs, persist their failure details, and invoke "
        "the existing investigation workflow."
    )
    if demo_mode:
        render_demo_mode_banner(
            "Workflow imports and incident tracking remain available; evidence "
            "indexing and RCA investigation are disabled."
        )
    api = get_api_client()
    _render_metrics(api)
    _render_import_form(api, demo_mode=demo_mode)

    st.subheader("Workflow Run History")
    try:
        runs_response = api.github_workflow_runs(limit=100)
        incidents_response = api.github_created_incidents(limit=100)
    except ApiClientError as error:
        show_api_error(error)
        return
    runs = _items(runs_response)
    incidents = _items(incidents_response)
    if runs is None or incidents is None:
        st.error("GitHub integration response has an invalid shape.")
        return
    if runs:
        st.dataframe(
            [_run_row(run) for run in runs],
            hide_index=True,
            use_container_width=True,
        )
        _render_failure_details(runs)
        if demo_mode:
            st.info("Manual and automatic RCA investigations are disabled in demo mode.")
        else:
            _render_manual_investigation(api, runs)
    else:
        st.info("No GitHub Actions failures have been imported.")

    st.subheader("Created Incidents")
    if incidents:
        st.dataframe(
            [
                {
                    "Incident": item.get("incident_number", ""),
                    "Title": item.get("incident_title", ""),
                    "Repository": item.get("repository", ""),
                    "Workflow": item.get("workflow", ""),
                    "Run ID": item.get("run_id", ""),
                    "Incident ID": item.get("incident_id", ""),
                }
                for item in incidents
            ],
            hide_index=True,
            use_container_width=True,
        )
    else:
        st.info("No GitHub-created incidents are available.")


def _render_metrics(api: Any) -> None:
    st.subheader("GitHub Actions Evaluation")
    try:
        metrics = api.github_integration_metrics()
    except ApiClientError as error:
        show_api_error(error)
        return
    definitions = (
        ("GitHub Runs", "imported_runs", "count"),
        ("Created Incidents", "linked_incidents", "count"),
        ("Investigation Success", "investigation_success_rate", "percent"),
        ("Reviews", "review_count", "count"),
        ("Approval", "approval_rate", "percent"),
        ("Rejection", "rejection_rate", "percent"),
        ("Modification", "modification_rate", "percent"),
    )
    columns = st.columns(4)
    for index, (label, key, kind) in enumerate(definitions):
        value = metrics.get(key)
        display = (
            "—"
            if value is None
            else f"{float(value):.1%}"
            if kind == "percent"
            else str(value)
        )
        columns[index % 4].metric(label, display)


def _render_import_form(api: Any, *, demo_mode: bool = False) -> None:
    st.subheader("Manual Workflow Failure Import")
    if demo_mode:
        st.caption(
            "Webhook events require AI_SRE_GITHUB_WEBHOOK_SECRET. Configure "
            "AI_SRE_GITHUB_TOKEN to retrieve Actions job logs. Imports create "
            "database-backed incidents and retain failure details, but do not "
            "index evidence or run investigations."
        )
    else:
        st.caption(
            "Webhook events require AI_SRE_GITHUB_WEBHOOK_SECRET. Configure "
            "AI_SRE_GITHUB_TOKEN to retrieve Actions job logs. Auto-investigation "
            "is off by default; use the manual action below or enable it in backend settings."
        )
    with st.form("github-workflow-import"):
        first, second = st.columns(2)
        repository = first.text_input("Repository (owner/name)")
        workflow = second.text_input("Workflow")
        first, second, third = st.columns(3)
        run_id = first.number_input("Run ID", min_value=1, step=1, value=1)
        branch = second.text_input("Branch")
        commit_sha = third.text_input("Commit SHA")
        first, second, third = st.columns(3)
        job_id = first.text_input("Job ID (optional)")
        job_name = second.text_input("Job name")
        failed_step = third.text_input("Failed step")
        failure_message = st.text_input("Failure message")
        log_snippet = st.text_area("Relevant log snippet")
        submitted = st.form_submit_button("Import failure", type="primary")
    if not submitted:
        return
    payload: dict[str, Any] = {
        "event_type": "manual",
        "repository": repository,
        "workflow": workflow,
        "branch": branch,
        "commit_sha": commit_sha,
        "run_id": int(run_id),
        "status": "completed",
        "conclusion": "failure",
        "triggered_at": datetime.now(UTC).isoformat(),
        "job_name": job_name,
        "failed_step": failed_step,
        "failure_message": failure_message,
        "log_snippet": log_snippet,
    }
    if job_id.strip():
        try:
            payload["job_id"] = int(job_id)
        except ValueError:
            st.error("Job ID must be a positive integer.")
            return
    try:
        result = api.import_github_workflow(payload)
    except ApiClientError as error:
        show_api_error(error)
        return
    st.success(
        f"Incident {result.get('incident_number')} "
        f"({'created' if result.get('created') else 'already existed'})."
    )
    st.rerun()


def _render_manual_investigation(api: Any, runs: list[dict[str, Any]]) -> None:
    st.subheader("Manual Investigation")
    candidates = [
        run
        for run in runs
        if run.get("investigation_status") != "succeeded"
        and isinstance(run.get("repository"), str)
        and isinstance(run.get("run_id"), int)
    ]
    if not candidates:
        st.caption("All listed failures have a completed investigation.")
        return
    selected = st.selectbox(
        "Select workflow run",
        candidates,
        format_func=lambda item: (
            f"{item['repository']} · {item['workflow']} · run {item['run_id']}"
        ),
    )
    if not st.button("Investigate selected run"):
        return
    try:
        result = api.investigate_github_run(
            repository=str(selected["repository"]),
            run_id=int(selected["run_id"]),
        )
    except ApiClientError as error:
        show_api_error(error)
        return
    st.success(
        f"Investigation status: {result.get('investigation_status')}."
    )
    st.rerun()


def _render_failure_details(runs: list[dict[str, Any]]) -> None:
    for run in runs:
        failures = run.get("failures", [])
        if not isinstance(failures, list) or not failures:
            continue
        with st.expander(
            f"{run.get('repository')} · run {run.get('run_id')} failure details"
        ):
            for failure in failures:
                if not isinstance(failure, dict):
                    continue
                st.markdown(
                    f"**{failure.get('job_name', 'Job')} / "
                    f"{failure.get('failed_step', 'Failed step')}**"
                )
                st.write(failure.get("failure_message", ""))
                snippet = failure.get("log_snippet")
                if isinstance(snippet, str) and snippet:
                    st.code(snippet, language="text")


def _items(response: dict[str, Any]) -> list[dict[str, Any]] | None:
    items = response.get("items")
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        return None
    return items


def _run_row(run: dict[str, Any]) -> dict[str, Any]:
    return {
        "Repository": run.get("repository", ""),
        "Workflow": run.get("workflow", ""),
        "Branch": run.get("branch", ""),
        "Commit": run.get("commit_sha", ""),
        "Run ID": run.get("run_id", ""),
        "Conclusion": run.get("conclusion", ""),
        "Triggered": run.get("triggered_at", ""),
        "Investigation": run.get("investigation_status", ""),
        "Incident": run.get("incident_number", ""),
    }
