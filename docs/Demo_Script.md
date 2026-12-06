# Demo Script

- **Presenter:** AI SRE Copilot Review
- **Target duration:** 3–5 minutes
- **Demo data:** Synthetic DNS failure log and a disposable local incident.
- **Visual guide:** [15-reviewer-demo-flow.png](screenshots/15-reviewer-demo-flow.png)
  | [Screenshot checklist](Screenshot_Checklist.md)

## 0:00–0:30 — Introduce the Project

> “AI SRE Copilot is an engineering prototype for evidence-grounded incident
> investigation. It combines incident-scoped retrieval, structured RCA,
> deterministic validation, report auditability, and an opt-in LangGraph
> workflow. Results are advisory and not production-certified.”

## 0:30–1:10 — Create an Incident

1. Open **Upload Logs**.
2. Create an incident such as `INC-DEMO-DNS`, title it **DNS resolution
   failure**, and select severity `P2`.
3. Note the returned incident UUID.

## 1:10–1:45 — Upload DNS Evidence

1. Select the new incident.
2. Upload [`datasets/samples/dns_failure.log`](../datasets/samples/dns_failure.log),
   the synthetic DNS sample described in the [Demo Dataset guide](Demo_Dataset.md).
3. Confirm ingestion produced a document and chunks.

The [log upload screenshot](screenshots/04-log-upload.png) shows the DNS
sample selected before submission.

## 1:45–2:30 — Generate and Review an RCA

1. Open **Incident Investigation**, select the incident, and ask
   `Why did DNS resolution fail?`.
2. Run **Search knowledge base** to inspect retrieved context if time permits.
3. Select **Generate RCA** and review the root cause, severity, impact,
   citations, recommendations, and limitations.

> “The model is not trusted by default. The report uses retrieved evidence and
> must pass the existing validator; unsupported or invalid output can be
> retried or returned as a marked degraded result.”

## 2:30–3:20 — Run Agentic Investigation

1. On the **Incident Investigation** page, select **Agentic Investigation**.
2. Enter the same question and choose **Run Agentic Investigation**.
3. Show the RCA, validation result, agent trace, workflow visualization, and
   investigation details.

Captured references: [Agentic Investigation](screenshots/07-agentic-investigation.png),
[Agent Trace](screenshots/08-agent-trace.png), and
[Investigation Details](screenshots/09-investigation-details.png).

> “LangGraph coordinates deterministic Supervisor, Retriever, Analyzer, RCA,
> and Validator nodes. Only the existing RCA generation stage calls the LLM.
> The graph returns a readable trace alongside the validated RCA.”

The same flow is available directly through `POST
/api/v1/investigate-agentic` for API-focused review.

## 3:20–4:00 — Inspect Audit and Benchmark

1. Open **RCA Reports**, select the saved report, and download its JSON.
2. Point out `validation_audit`, failed rules (if any), and support details.
3. Open [RCA Benchmark](RCA_Benchmark.md); explain that scenario tests are
   fixture-level and real-corpus accuracy remains pending.

## Closing

> “The project demonstrates the engineering controls around an LLM workflow:
> evidence retrieval, validation, audit, deterministic tests, and explicit
> limits. It is suitable for training review, not production deployment.”
