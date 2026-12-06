from __future__ import annotations

import re
from typing import Any

import streamlit as st

from backend.app.core.config import Settings, get_settings
from frontend.api_client import ApiClient, ApiClientError

_FALLBACK_CHROMA_QUERY_TIMEOUT_SECONDS = 60
_FALLBACK_POSTGRES_COMMAND_TIMEOUT_SECONDS = 30
_FALLBACK_RCA_POSTGRES_COMMAND_COUNT = 3
_FALLBACK_RCA_PROCESSING_MARGIN_SECONDS = 60


def get_api_client() -> ApiClient:
    settings = get_settings()
    return _cached_api_client(
        settings.api_base_url,
        settings.api_v1_prefix,
        _rca_request_timeout_seconds(settings),
    )


def _rca_request_timeout_seconds(settings: Settings) -> float:
    retry_delay = settings.rca_retry_backoff_seconds * sum(
        2**attempt for attempt in range(settings.rca_max_attempts - 1)
    )
    return float(
        settings.rca_timeout_seconds * (settings.rca_max_attempts + 1)
        + retry_delay
        + _FALLBACK_CHROMA_QUERY_TIMEOUT_SECONDS
        + (
            _FALLBACK_RCA_POSTGRES_COMMAND_COUNT
            * _FALLBACK_POSTGRES_COMMAND_TIMEOUT_SECONDS
        )
        + _FALLBACK_RCA_PROCESSING_MARGIN_SECONDS
    )


@st.cache_resource
def _cached_api_client(
    base_url: str,
    api_prefix: str,
    rca_request_timeout_seconds: float,
) -> ApiClient:
    return ApiClient(
        base_url,
        api_prefix=api_prefix,
        rca_request_timeout_seconds=rca_request_timeout_seconds,
    )


def show_api_error(error: ApiClientError) -> None:
    st.error(f"**API request failed:** {error}")
    if error.status_code == 503:
        st.info("Check backend readiness and confirm the required services are configured.")


def render_health_status(api: ApiClient) -> dict[str, Any] | None:
    try:
        health = api.health()
    except ApiClientError as error:
        st.error(f"Unable to read backend health: {error}")
        return None

    is_ready = health.get("status") == "ready"
    if is_ready:
        st.success("All configured services are ready.")
    else:
        st.warning("The platform is not fully ready. Some workflows may be unavailable.")
    checks = health.get("checks", {})
    if isinstance(checks, dict) and checks:
        st.caption("Dependency checks")
        columns = st.columns(min(len(checks), 4))
        for index, (name, healthy) in enumerate(checks.items()):
            with columns[index % len(columns)]:
                st.metric(name.replace("_", " ").title(), "Ready" if healthy else "Unavailable")
    return health


def render_sources(sources: list[dict[str, Any]]) -> None:
    if not sources:
        st.info("No source citations were returned.")
        return
    st.markdown("#### Source citations")
    for index, source in enumerate(sources, start=1):
        source_file = source.get("source_file", "Unknown source")
        lines = f"{source.get('start_line', '?')}–{source.get('end_line', '?')}"
        with st.expander(f"[{index}] {source_file} · lines {lines}"):
            st.code(
                f"Document: {source.get('document_id', '—')}\n"
                f"Chunk: {source.get('chunk_id', '—')}",
                language="text",
            )


def render_rca_report(report: dict[str, Any]) -> None:
    if report.get("degraded", False):
        st.warning("This is a degraded RCA generated from retrieved evidence and rules.")

    st.subheader("Assessment")
    assessment_columns = st.columns(3)
    with assessment_columns[0]:
        st.metric("Severity", report.get("severity", "unknown"))
    with assessment_columns[1]:
        st.metric("Confidence", f"{float(report.get('confidence_score', 0)):.0%}")
    with assessment_columns[2]:
        st.metric("Consistency score", f"{report.get('consistency_score', 0)}/100")

    evidence = report.get("evidence", [])
    sources = report.get("sources", [])
    source_by_id: dict[str, dict[str, Any]] = {}
    source_index: dict[str, int] = {}
    for source in sources:
        chunk_id = source.get("chunk_id")
        if isinstance(chunk_id, str) and chunk_id not in source_by_id:
            source_by_id[chunk_id] = source
            source_index[chunk_id] = len(source_index) + 1

    def citation_labels(source_ids: list[str]) -> str:
        labels = [
            f"[{source_index[source_id]}]"
            for source_id in dict.fromkeys(source_ids)
            if source_id in source_index
        ]
        return " " + " ".join(labels) if labels else ""

    def render_finding(label: str, text: str, source_ids: list[str]) -> None:
        st.markdown(f"- **{label}:** {text}{citation_labels(source_ids)}")

    claims_by_category: dict[str, list[dict[str, Any]]] = {}
    for item in evidence:
        category = item.get("category")
        if isinstance(category, str):
            claims_by_category.setdefault(category, []).append(item)

    st.subheader("Findings")
    root_cause_claims = claims_by_category.get("root_cause", [])
    root_cause_source_ids = [
        source_id
        for item in root_cause_claims
        for source_id in item.get("source_ids", [])
    ]
    root_cause = report.get("root_cause", "Not provided")
    render_finding("Root cause", root_cause, root_cause_source_ids)

    seen_symptoms: set[str] = set()
    for item in claims_by_category.get("symptom", []):
        claim = str(item.get("claim", "")).strip()
        normalized_claim = claim.casefold()
        if claim and normalized_claim not in seen_symptoms:
            seen_symptoms.add(normalized_claim)
            render_finding("Symptom", claim, item.get("source_ids", []))

    impact_claims = claims_by_category.get("impact", [])
    impact_source_ids = [
        source_id for item in impact_claims for source_id in item.get("source_ids", [])
    ]
    render_finding(
        "Impact",
        str(report.get("impact", "Not established")),
        impact_source_ids,
    )

    seen_consequences: set[str] = set()
    for item in claims_by_category.get("consequence", []):
        claim = str(item.get("claim", "")).strip()
        normalized_claim = claim.casefold()
        if claim and normalized_claim not in seen_consequences:
            seen_consequences.add(normalized_claim)
            render_finding("Consequence", claim, item.get("source_ids", []))

    st.subheader("Evidence")
    cited_source_ids = list(
        dict.fromkeys(
            source_id
            for item in evidence
            for source_id in item.get("source_ids", [])
        )
    )
    if cited_source_ids:
        for source_id in cited_source_ids:
            source = source_by_id.get(source_id)
            if source is not None:
                lines = f"{source.get('start_line', '?')}–{source.get('end_line', '?')}"
                st.markdown(
                    f"- [{source_index[source_id]}] "
                    f"{source.get('source_file', 'Unknown source')} · lines {lines}"
                )
    else:
        st.info("No source citations were returned.")

    st.subheader("Recommendations")
    _render_bullets(report.get("recommendations", []))

    st.subheader("Preventive Actions")
    _render_bullets(report.get("preventive_actions", []))

    st.subheader("Limitations")
    limitations = report.get("limitations", [])
    if limitations:
        _render_bullets(limitations)
    else:
        st.caption("None")


def render_agentic_investigation(result: dict[str, Any]) -> None:
    report = result.get("rca")
    if not isinstance(report, dict):
        st.error("Agentic investigation response is missing its RCA report.")
        return

    st.subheader("Agentic RCA")
    render_rca_report(report)
    render_agent_trace(result.get("agent_trace"))
    render_investigation_details(result, report)
    render_agent_workflow()


def render_agent_trace(trace: Any) -> None:
    st.subheader("Agent Trace")
    if not isinstance(trace, list) or not trace:
        st.info("No agent trace was returned by the investigation API.")
        return
    for step in trace:
        if not isinstance(step, str):
            st.error("Agent trace contains an invalid step.")
            return
        st.markdown(f"**{_agent_for_trace(step)}** — {step}")


def render_investigation_details(
    result: dict[str, Any],
    report: dict[str, Any],
) -> None:
    st.subheader("Investigation Details")
    validation = result.get("validation_result")
    validation = validation if isinstance(validation, dict) else {}
    passed = validation.get("passed")
    validation_label = (
        "Passed" if passed is True else "Failed" if passed is False else "Not reported"
    )
    severity = report.get("severity")
    st.metric("Severity", severity if isinstance(severity, str) else "Not reported")
    st.metric("Validation result", validation_label)

    chunk_count = _retrieved_chunk_count(result)
    st.metric(
        "Retrieved chunk count",
        chunk_count if chunk_count is not None else "Not reported",
    )

    st.markdown("**Detected patterns**")
    patterns = result.get("detected_patterns")
    if isinstance(patterns, list) and all(isinstance(item, str) for item in patterns):
        pattern_items = patterns
    elif isinstance(patterns, str):
        pattern_items = [patterns]
    else:
        pattern = _trace_detail(result.get("agent_trace"), "Analyzer detected ")
        pattern_items = [pattern] if pattern else []
    if pattern_items:
        for pattern in pattern_items:
            st.markdown(f"- {pattern}")
    else:
        st.caption("Pattern details were not reported by the investigation API.")

    st.markdown("**Root cause candidates / supported claims**")
    candidates = result.get("root_cause_candidates")
    if isinstance(candidates, list):
        candidate_items = [
            item.get("root_cause", item.get("claim", ""))
            if isinstance(item, dict)
            else item
            for item in candidates
        ]
        candidate_items = [item for item in candidate_items if isinstance(item, str) and item]
        st.caption("Candidate list returned by the investigation API.")
    else:
        evidence = report.get("evidence", [])
        candidate_items = [
            item["claim"]
            for item in evidence
            if isinstance(item, dict)
            and item.get("category") == "root_cause"
            and isinstance(item.get("claim"), str)
        ] if isinstance(evidence, list) else []
        st.caption(
            "The API does not expose the classifier's full candidate list; "
            "showing root-cause claims in the returned RCA."
        )
    if candidate_items:
        for candidate in dict.fromkeys(candidate_items):
            st.markdown(f"- {candidate}")
    else:
        st.caption("No root-cause candidate or supported claim was returned.")

    if validation.get("degraded") is True:
        st.warning("The investigation used the existing degraded fallback.")
    failed_rules = validation.get("failed_rules")
    if isinstance(failed_rules, list) and failed_rules:
        st.markdown("**Validation failures from prior attempts**")
        for rule in failed_rules:
            if isinstance(rule, str):
                st.markdown(f"- {rule}")


def render_agent_workflow() -> None:
    st.subheader("Agent Workflow Visualization")
    st.code(
        "Supervisor\n"
        "    ↓\n"
        "Retriever\n"
        "    ↓\n"
        "Analyzer\n"
        "    ↓\n"
        "RCA\n"
        "    ↓\n"
        "Validator",
        language="text",
    )


def _agent_for_trace(step: str) -> str:
    for prefix, agent in (
        ("Supervisor", "Supervisor"),
        ("Retriever", "Retriever"),
        ("Analyzer", "Analyzer"),
        ("RCA Agent", "RCA"),
        ("Validator", "Validator"),
    ):
        if step.startswith(prefix):
            return agent
    return "Workflow"


def _retrieved_chunk_count(result: dict[str, Any]) -> int | None:
    count = result.get("retrieved_chunk_count")
    if isinstance(count, int) and not isinstance(count, bool) and count >= 0:
        return count
    trace = result.get("agent_trace")
    if not isinstance(trace, list):
        return None
    for step in trace:
        if isinstance(step, str):
            match = re.fullmatch(r"Retriever found (\d+) chunks?", step)
            if match:
                return int(match.group(1))
    return None


def _trace_detail(trace: Any, prefix: str) -> str | None:
    if not isinstance(trace, list):
        return None
    for step in trace:
        if isinstance(step, str) and step.startswith(prefix):
            return step[len(prefix):].strip()
    return None


def _render_bullets(items: list[str]) -> None:
    if items:
        for item in items:
            st.markdown(f"- {item}")
    else:
        st.caption("None provided.")
