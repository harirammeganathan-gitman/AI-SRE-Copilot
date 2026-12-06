# Automated Screenshot Coverage Report

**Review date:** 2026-12-06  
**Project:** AI SRE Copilot reviewer/demo assets  
**Demo data:** Synthetic DNS failure log

## Result

- **Requested screenshots present:** 15 / 15 (100%)
- **Missing requested screenshots:** 0
- **Low-quality requested screenshots:** 0 after visual inspection
- **Additional legacy files:** 3 older captures, retained and marked as
  superseded

The UI screenshots show the locally running Streamlit application. The saved
RCA report and validation audit, architecture, workflow, demo-flow, and
benchmark visuals are rendered documentation/report assets because those
views are not exposed as dedicated application pages or could not be captured
cleanly at the embedded browser's narrow viewport. No image represents
production data or measured real-world accuracy.

## Screenshot Coverage Matrix

| # | Required view | File | Status | Quality / evidence notes |
|---:|---|---|---|---|
| 1 | Dashboard | [01-dashboard.png](screenshots/01-dashboard.png) | PRESENT | Platform health and all seven dependency statuses are readable. The crop focuses on service health rather than knowledge-base totals. |
| 2 | Incident Creation | [02-incident-creation.png](screenshots/02-incident-creation.png) | PRESENT | Shows the create form populated with synthetic incident values. |
| 3 | Incident Selector | [03-incident-selector.png](screenshots/03-incident-selector.png) | PRESENT | Shows the selected DNS incident and upload controls. The application has no dedicated Incident List page. |
| 4 | Log Upload | [04-log-upload.png](screenshots/04-log-upload.png) | PRESENT | Shows `dns_failure.log` selected before submission; it is not an upload receipt. The live demo run separately verified successful processing of one chunk. |
| 5 | Investigation Page | [05-investigation-page.png](screenshots/05-investigation-page.png) | PRESENT | Shows the DNS question, incident selection, and both investigation modes. |
| 6 | Standard RCA | [06-standard-rca.png](screenshots/06-standard-rca.png) | PRESENT | Shows the standard RCA assessment, findings, cited DNS evidence, and recommendations. |
| 7 | Agentic Investigation | [07-agentic-investigation.png](screenshots/07-agentic-investigation.png) | PRESENT | Shows the completed synthetic Agentic RCA and its assessment. |
| 8 | Agent Trace | [08-agent-trace.png](screenshots/08-agent-trace.png) | PRESENT | Shows Supervisor, Retriever, Analyzer, RCA, Validator, retry, and finalization entries. |
| 9 | Investigation Details | [09-investigation-details.png](screenshots/09-investigation-details.png) | PRESENT | Shows severity, validation, one retrieved chunk, detected pattern, and supported claim. |
| 10 | RCA Report | [10-rca-report.png](screenshots/10-rca-report.png) | PRESENT | Rendered view from persisted report v1 data, with its identity, assessment, cited findings, evidence, recommendations, and synthetic-data caveat. |
| 11 | Validation Audit | [11-validation-audit.png](screenshots/11-validation-audit.png) | PRESENT | Rendered from persisted report v1 JSON; matches the report ID in screenshot 10 and shows the retry and accepted evidence support. |
| 12 | Benchmark Results | [12-benchmark-report.png](screenshots/12-benchmark-report.png) | PRESENT | All ten fixture scenarios and the real-corpus-pending caveat are visible. |
| 13 | Architecture Diagram | [13-architecture-diagram.png](screenshots/13-architecture-diagram.png) | PRESENT | Rendered from repository architecture documentation; labels and persistence paths are readable. |
| 14 | LangGraph Workflow | [14-langgraph-workflow.png](screenshots/14-langgraph-workflow.png) | PRESENT | Rendered graph includes retry and degraded-fallback paths. |
| 15 | Reviewer Demo Flow | [15-reviewer-demo-flow.png](screenshots/15-reviewer-demo-flow.png) | PRESENT | Rendered 5-minute synthetic DNS walkthrough with the synthetic-data label visible. |

## Screenshot Inventory

The 15 requested files above are the current reviewer set. Three older images
remain in `docs/screenshots/`; they are not used by the current inventory:

| Legacy file | Superseded by |
|---|---|
| `06-agentic-investigation.png` | `07-agentic-investigation.png` |
| `07-agent-trace.png` | `08-agent-trace.png` |
| `08-investigation-details.png` | `09-investigation-details.png` |

These are duplicate topic captures, not additional required coverage.

## Missing, Weak, and Recommended Assets

### Missing

None of the 15 requested filenames or categories is missing. The selector
capture covers the incident-selection step; there is no dedicated incident
list page in the application.

### Weaknesses / Scope Notes

- The log-upload screenshot is a clean pre-submit selection state, not a
  processed-receipt screen. A successful one-chunk ingestion was verified in
  the live demo, but the screenshot does not claim that result.
- Screenshots 10 and 11 are report visualizations, not application report or
  audit panels. The Streamlit report page exposes `validation_audit` through
  downloaded report JSON.
- Screenshot 12 is a rendered benchmark summary. Its `PASS` and `PARTIAL
  PASS` statuses describe deterministic fixture checks only.
- Screenshots 13–15 are rendered documentation visuals rather than browser
  captures.

### Recommended Additional Screenshots

- Capture the upload receipt after a fresh disposable-demo incident if a
  reviewer specifically needs to see the processed document/chunk count.
- Capture a separate dashboard view that includes knowledge-base totals if
  those metrics are a review focus.

## Verification Evidence

The local FastAPI, Streamlit, ChromaDB, Ollama, and PostgreSQL services were
reachable during the demo. The synthetic DNS log was processed as one chunk.
The Standard RCA report showed severity `P2`, 90% confidence, a 100/100
consistency score, and cited DNS evidence. The Agentic Investigation trace
included all five agent roles, a retryable generation failure, a successful
draft, validation pass, and Supervisor finalization. Its details showed
severity `P2`, validation passed, and one retrieved chunk.

## Documentation References

- [README screenshot inventory](../README.md#12-screenshots)
- [Screenshot checklist](Screenshot_Checklist.md)
- [Agentic Investigation demo](Agentic_Investigation_Demo.md)
- [Demo script](Demo_Script.md)
- [Demo dataset guide](Demo_Dataset.md)

## Readiness

- **Screenshot filename coverage:** 100% (15 / 15)
- **Screenshot category coverage:** 100% (15 / 15)
- **Reviewer visual readiness:** 95 / 100

The remaining five points reflect the pre-submit upload view and the absence
of a dedicated incident-list page, not missing required screenshot files.
The screenshots do not change the project's release status: real-corpus
evaluation, quantitative accuracy measurements, and production validation
remain pending.
