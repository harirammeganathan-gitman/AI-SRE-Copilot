# Screenshot Checklist

The 15 requested assets are stored in `docs/screenshots/`. Use synthetic or
sanitized incident data and inspect each image for secrets, clipped content,
and readable text before sharing.

| # | Required screen | Filename | Capture guidance |
|---:|---|---|---|
| 1 | Dashboard | `01-dashboard.png` | Show platform health and readable dependency status. |
| 2 | Incident Creation | `02-incident-creation.png` | Show the Create incident form with synthetic values. |
| 3 | Incident Selector | `03-incident-selector.png` | Show the selected synthetic incident on the upload page. |
| 4 | Log Upload | `04-log-upload.png` | Show `dns_failure.log` selected before submission; successful ingestion is verified during the live demo. |
| 5 | Investigation Page | `05-investigation-page.png` | Show the incident question and Standard/Agentic mode selector. |
| 6 | Standard RCA | `06-standard-rca.png` | Show assessment, findings, cited evidence, and recommendations. |
| 7 | Agentic Investigation | `07-agentic-investigation.png` | Show Agentic mode and a completed synthetic RCA. |
| 8 | Agent Trace | `08-agent-trace.png` | Show the Supervisor, Retriever, Analyzer, RCA, and Validator steps. |
| 9 | Investigation Details | `09-investigation-details.png` | Show patterns, validation, retrieved chunk count, severity, and supported claims. |
| 10 | RCA Report | `10-rca-report.png` | Render the assessment, citations, and recommendations from persisted report data. |
| 11 | Validation Audit | `11-validation-audit.png` | Show audit information derived from a persisted report; the UI exposes it through report JSON, not a dedicated panel. |
| 12 | Benchmark Results | `12-benchmark-report.png` | Show all ten fixture statuses and the real-corpus evaluation caveat. |
| 13 | Architecture Diagram | `13-architecture-diagram.png` | Render the system architecture documentation. |
| 14 | LangGraph Workflow | `14-langgraph-workflow.png` | Render the graph stages, bounded retry, and fallback route. |
| 15 | Reviewer Demo Flow | `15-reviewer-demo-flow.png` | Show the timed synthetic DNS review sequence. |

Screenshots 10–15 are rendered report or documentation visuals rather than
live application UI captures. The report and audit visuals summarize
persisted report data; the benchmark visual summarizes fixture results.
These are not claims of production accuracy.

## Capture Standards

- Use a consistent desktop viewport, readable text, and no browser developer
  tools or terminal overlap.
- Prefer a successful representative run, but keep relevant degraded status
  and limitations visible.
- Capture Agent Trace and Investigation Details from the Streamlit agentic
  view. Do not label displayed supported claims as the classifier's complete
  candidate list.
- Do not use screenshots to imply measured accuracy or production readiness.
- The legacy files `06-agentic-investigation.png`, `07-agent-trace.png`, and
  `08-investigation-details.png` are retained but superseded by the numbered
  07–09 captures above.
- See the [Screenshot Coverage Report](Screenshot_Coverage_Report.md) for the
  inspected inventory and quality findings.
