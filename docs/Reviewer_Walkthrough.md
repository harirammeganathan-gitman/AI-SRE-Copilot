# Reviewer Walkthrough

**Estimated review time:** 5–10 minutes

## Before the Review

Start the local services, apply the PostgreSQL migrations, and launch the
backend and Streamlit UI as described in the README's
[Local Setup](../README.md#13-local-setup). Confirm PostgreSQL, ChromaDB, and
Ollama are ready. The configured Ollama models must include the chat model and
embedding model used by the local setup.

Use synthetic or sanitized logs only. The Streamlit UI is available on the
configured local port (the documented quick start uses `8502`); the API
defaults to `http://localhost:8000`.

## Section 1 — Create Incident

1. Open **Upload Logs** from the Streamlit navigation.
2. Expand **Create incident**.
3. Enter an incident number such as `INC-REVIEW-DNS`, a short title, and
   severity `P2`; submit.
4. The Streamlit walkthrough uses the incident selector. Keep the returned
   UUID only if you also want to try the optional API request in Section 6.

The incident UUID scopes uploaded documents and retrieval.

## Section 2 — Upload Log

1. On **Upload Logs**, select the new incident.
2. Choose [`datasets/samples/dns_failure.log`](../datasets/samples/dns_failure.log)
   for this walkthrough. The [Demo Dataset guide](Demo_Dataset.md) lists all
   scenario samples and their suggested source types.
3. Select source type **application**, then choose **Upload and process**.
4. Confirm the upload receipt reports a processed document and chunk count.

The supported upload extensions are `.log`, `.txt`, and `.md`.

## Section 3 — Run Investigation

1. Open **Incident Investigation**.
2. Select the incident and enter: `Why did DNS resolution fail?`
3. Optionally select **Search knowledge base** to inspect retrieved context and
   source metadata.
4. Choose **Standard RCA** or **Agentic Investigation** in the **Investigation
   Mode** selector.
5. Select **Generate RCA** or **Run Agentic Investigation**, respectively.

The default mode is Standard RCA and continues to use the original endpoint.
Agentic Investigation calls the separate LangGraph API route.

## Section 4 — Generate and Review RCA

Review the report's severity, confidence, consistency score, root cause,
symptoms, impact, evidence citations, recommendations, preventive actions, and
limitations. Compare claims with the cited source file and line ranges. Treat
the recommendations as suggestions, not executed remediation.

The existing UI RCA report and the agentic API response both use the same RCA
report shape. The agentic response nests it under `rca`.

Open **RCA Reports**, select the report, and use **Reviewer Actions** to
**Approve RCA**, **Reject RCA**, or **Modify RCA**. Add reviewer notes before
submitting an action. For Modify, edit the RCA fields in **Modified RCA
content** and submit the full amended snapshot. The generated report remains
unchanged; the action, notes, and modification history are stored separately.
The same page displays aggregate Approval, Rejection, and Modification Rates.

## Section 5 — View Audit Trail

1. Open **RCA Reports** and select the report for the incident.
2. Select **Download JSON**.
3. Inspect the `validation_audit` array in the downloaded report. Each attempt
   can include failed rules, rejection reasons, and support details.

The `validation_audit` remains the RCA engine's audit in the downloaded report.
Human actions and notes appear in the report page's **Review History** and are
available through `GET /api/v1/review-rca/history/{report_id}`. These are
separate audit records.

## Section 6 — View Agent Trace

After an Agentic Investigation completes, review **Agent Trace** and **Agent
Workflow Visualization** on the Incident Investigation page. **Investigation
Details** shows detected patterns, validation result, retrieved chunk count,
severity, and root-cause claims.

The same response can be inspected directly through the API. From PowerShell,
replace the incident UUID below with the one created in Section 1:

```powershell
$api = "http://localhost:8000"
$incidentId = "<incident-uuid>"
$body = @{
    incident_id = $incidentId
    question = "Why did DNS resolution fail?"
} | ConvertTo-Json

$agentic = Invoke-RestMethod `
    -Uri "$api/api/v1/investigate-agentic" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body

$agentic.agent_trace
$agentic.validation_result | Format-List
$agentic.rca | ConvertTo-Json -Depth 10
```

Review the ordered trace and confirm the validation result before examining
the RCA. The trace is per-response orchestration output; the validation audit
is part of the persisted report. Review actions use
`POST /api/v1/review-rca`; rates come from `GET /api/v1/review-rca/metrics`.

## Section 7 — Review Benchmark Results

Open the [RCA Benchmark](RCA_Benchmark.md). It distinguishes fixture-level
`PASS`, `PARTIAL PASS`, and `PENDING` real-corpus evaluation. The documented
scenario results are not measured production accuracy. Discuss the gaps in
the [Known Limitations](Known_Limitations.md).

## Reviewer Exit Questions

- Can each central RCA finding be traced to returned source evidence?
- Does validation or an explicit limitation make uncertainty visible?
- Is the distinction between fixture tests and real-world accuracy clear?
- Is the LangGraph prototype's separate API boundary clear?

