# Screenshot Checklist

Capture screenshots from a local demo using synthetic or sanitized incident
data. Remove credentials, hostnames, customer information, and real log
contents before sharing publicly.

| # | Required screen | Recommended filename | Capture guidance |
|---:|---|---|---|
| 1 | Dashboard | `01-dashboard.png` | Show platform health and knowledge-base metrics. |
| 2 | Incident Creation | `02-incident-creation.png` | Show the Create incident form with synthetic values, before or after a successful creation. |
| 3 | Log Upload | `03-log-upload.png` | Show the selected incident, upload receipt, and processed chunk count. |
| 4 | RCA Generation | `04-rca-generation.png` | Show the assessment, findings, citations, recommendations, and limitations. |
| 5 | Audit Trail | `05-validation-audit.png` | Show the `validation_audit` section from the downloaded report JSON. |
| 6 | Agentic Investigation | `06-agentic-investigation.png` | Show Agentic Investigation mode selected and a completed RCA response. |
| 7 | Agent Trace | `07-agent-trace.png` | Show the Supervisor, Retriever, Analyzer, RCA, and Validator execution steps in Streamlit. |
| 8 | Investigation Details | `08-investigation-details.png` | Show patterns, validation result, retrieved chunk count, severity, and root-cause claims in Streamlit. |
| 9 | Benchmark Report | `09-benchmark-report.png` | Show the scenario status table and the fixture-vs-real-corpus qualification. |

## Capture Standards

- Use consistent window size and readable text; crop unrelated desktop content.
- Prefer a successful representative run, but do not hide degraded status or
  limitations if they are part of the result shown.
- Capture Agent Trace and Investigation Details from the Streamlit agentic
  view; retain the API response shape in test evidence if a field is not
  available.
- Do not use screenshots to imply measured accuracy or production readiness.
- Store reviewed images under `docs/screenshots/` and use the filenames above.
- Before committing screenshots, inspect every image for secrets and sensitive
  operational data.

