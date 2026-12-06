# HISTORICAL AUDIT — Superseded

**Audit date:** 2026-12-06  
**Project context:** `v1.1.0-rc.1` portfolio release candidate with an opt-in
v1.2.0 LangGraph prototype  
**Recommendation:** **ADDITIONAL POLISH RECOMMENDED**

> **HISTORICAL AUDIT — SUPERSEDED BY
> [Screenshot_Coverage_Report.md](Screenshot_Coverage_Report.md).** This report
> records the repository state before automated screenshot capture. Its
> “3 of 15 screenshots” finding, missing-image list, readiness scores, and
> recommendation do not describe the current repository. Use the linked
> coverage report for current screenshot status.

**Follow-up:** The sample-log gap noted in this audit was addressed by adding
[Demo_Dataset.md](./Demo_Dataset.md) and four files under `datasets/samples/`.
The README screenshot inventory and checklist have since been updated.

## Executive Assessment

The repository has substantial reviewer guidance: a setup-oriented README,
architecture and RCA documentation, a timed walkthrough and demo script, a
benchmark report, explicit limitations, and a reviewer FAQ-style summary.
Local Markdown links passed a path-existence check across 19 Markdown files,
including this report.
The benchmark and portfolio caveats are generally clear and avoid presenting
fixture tests as real-world accuracy.

The main readiness gap is visual onboarding. Only three of the 15 requested
screenshot categories have image files. Those three screenshots use a
synthetic DNS example, but were captured with unrelated page elements hidden
and/or the details layout temporarily changed for capture. They are useful
illustrative crops, not faithful full-page captures of the default UI. The
The README screenshot inventory was inconsistent with the available captures
at the time of this audit.

This is suitable for a reviewer who is willing to follow the local setup and
read the technical docs. It is not yet a polished, self-contained first-time
review experience.

## 1. Screenshot Coverage Audit

| # | Requested screen | Status | Finding |
|---:|---|---|---|
| 1 | Dashboard | **Missing** | No dashboard image exists. |
| 2 | Incident Creation | **Missing** | The create form exists on Upload Logs, but has no capture. |
| 3 | Incident List | **Missing / not a dedicated view** | The UI exposes incident selectors on Upload Logs, Investigation, and RCA Reports; there is no dedicated Incident List page in the navigation. Capture the selector only if that satisfies the intended requirement, or rename the requested screen to “Incident selector.” |
| 4 | Log Upload | **Missing** | No upload receipt or processed chunk-count image exists. |
| 5 | Investigation Page | **Missing** | No capture shows the normal investigation form and mode selector before a result. |
| 6 | Standard RCA | **Missing** | Existing captures show Agentic mode, not the Standard RCA path. |
| 7 | Agentic Investigation | **Present, weak** | [06-agentic-investigation.png](./screenshots/06-agentic-investigation.png) shows a completed synthetic DNS response and selected mode, but omits much of the page context and report content. |
| 8 | Agent Trace | **Present, weak** | [07-agent-trace.png](./screenshots/07-agent-trace.png) shows all six synthetic trace entries, but lacks the “Agent Trace” section heading and surrounding application context. |
| 9 | Investigation Details | **Present, weak** | [08-investigation-details.png](./screenshots/08-investigation-details.png) shows severity, validation, chunk count, patterns, and root-cause claims. Its compact metric grid was applied only for the capture and does not faithfully show the default layout. |
| 10 | RCA Report | **Missing** | No saved report page or full report capture exists. |
| 11 | RCA Audit Trail | **Missing** | The walkthrough documents downloading JSON and inspecting `validation_audit`, but no sanitized audit JSON capture exists. |
| 12 | Benchmark Results | **Missing** | The scenario matrix exists in Markdown, but there is no benchmark-results screenshot. |
| 13 | Architecture Diagram | **Diagram exists; screenshot missing** | Mermaid diagrams are present in [Architecture.md](./Architecture.md) and [Architecture_Diagrams.md](./Architecture_Diagrams.md). A PNG is not required for GitHub rendering, but is still absent from the requested image set. |
| 14 | LangGraph Workflow | **Diagram exists; screenshot missing** | Mermaid workflow diagrams exist in the architecture and design docs; no image export exists. |
| 15 | Reviewer Demo Flow | **Text exists; screenshot missing** | [Demo_Script.md](./Demo_Script.md) is a timed script, not a visual flow diagram or screenshot. |

### Duplicate and Weak Screenshots

- **Duplicates:** No duplicate image files were found. The three existing
  images all use the same synthetic DNS investigation, as expected for
  complementary views.
- **Weak captures:** All three should be considered illustrative, not final
  showcase captures. The page was selectively filtered for the RCA and trace
  images, and the details metrics were temporarily reflowed. Recapture them
  from the unmodified application at a consistent desktop size before
  presenting them as representative UI screenshots.
- **README inconsistency (resolved after this audit):** README section 12 did
  not accurately describe the available screenshot files. It now links the
  complete current inventory.
- **Checklist coverage:** [Screenshot_Checklist.md](./Screenshot_Checklist.md)
  has nine rows, not the requested 15. Its current numbering also assigns
  Agentic Investigation, Agent Trace, and Investigation Details to 6–8, while
  the 15-item audit numbers them 7–9. Adopt one stable naming and numbering
  scheme.

### Missing Assets List

Required or recommended captures still outstanding:

- Dashboard
- Incident creation
- Incident selector/list (clarify the label; no dedicated list page exists)
- Log upload receipt and processed chunk count
- Investigation form and mode selector
- Standard RCA result
- Saved RCA report
- Sanitized RCA validation-audit JSON
- Benchmark results and fixture-vs-real-corpus qualification
- Architecture diagram export (optional where Mermaid renders correctly)
- LangGraph workflow export (optional where Mermaid renders correctly)
- Reviewer demo-flow visual (optional; the timed text script already exists)

## 2. Reviewer Walkthrough Validation

**Result: Pass with improvements.**

The walkthrough provides a coherent path through incident creation, log
upload, Standard or Agentic investigation, report review, audit JSON, and
benchmark interpretation. It names the relevant UI pages and distinguishes
the ephemeral agent trace from the persisted validation audit. The
5–10-minute estimate is plausible **after** PostgreSQL, ChromaDB, Ollama, the
configured models, and the application are already running and ready.

### Friction and Ambiguities

1. **Sample-log availability (resolved after this audit).** The walkthrough
   now links to `datasets/samples/dns_failure.log`; the
   [Demo Dataset guide](Demo_Dataset.md) lists the other scenario files.
2. **The UUID instruction sounds mandatory for the UI.** Section 1 says to
   keep the UUID for a Section 6 API request. The Streamlit flow uses the
   selected incident and does not require the reviewer to copy the UUID. Mark
   the PowerShell request as an optional API-only path.
3. **The time estimate excludes setup.** The README setup provisions
   PostgreSQL, applies migrations, configures ChromaDB and Ollama, and pulls
   models. State prominently that 5–10 minutes is the review time after setup,
   not a cold-start install-and-demo time.
4. **The report and audit path needs explicit UI labels.** The walkthrough
   correctly says to download JSON, but a short note that the audit is a
   property inside the report JSON—not a dedicated UI panel—should remain
   adjacent to that step.
5. **The graph's returned root-cause claims are not the classifier's full
   candidate list.** The UI already states this limitation. The walkthrough
   should preserve the same terminology and avoid calling these displayed
   claims “all root cause candidates.”

No broken local Markdown links were found in the repository scan.

## 3. Demo Flow Validation

**Result: Pass with improvements.**

The timed script covers incident creation, upload, Standard RCA, Agentic
Investigation, trace, validation result, report JSON/audit, and benchmark
evidence. Its 0:00–4:00 sections fit the stated 3–5-minute target in a
pre-warmed environment.

Improvements:

- The final 40 seconds allocate report selection, JSON download, audit
  explanation, and benchmark review; this is tight for an unfamiliar UI.
- The script runs Standard RCA before Agentic Investigation. For a strict
  three-minute presentation, make Standard RCA an optional comparison rather
  than a required branch.
- Use the checked-in synthetic DNS sample linked from the script and dataset
  guide; keep it clearly labeled as synthetic during the presentation.
- Add an explicit contingency for slow/unavailable Ollama: show a previously
  captured, clearly labeled synthetic result rather than imply a live result.
- State that the report is persisted and then opened on RCA Reports, while the
  validation audit is inspected in the downloaded JSON. This separates
  “RCA Report” from the investigation-page rendering.

## 4. README Review

### Strengths

- Clear portfolio value proposition and visible `v1.1.0-rc.1`/not-production-
  ready status.
- Explains the incident-scoped RAG pipeline, source attribution, validation,
  audit, and the limits of fixture-based benchmarks.
- Contains architecture and RCA flow Mermaid diagrams, benchmark summary,
  roadmap, and setup instructions.
- Links to the walkthrough, demo script, architecture, benchmark, limitations,
  and other reviewer documents.
- Explicitly discloses that `pyproject.toml` package metadata remains `0.1.0`,
  separate from the GitHub release-candidate tag.

### Weaknesses and Missing Sections

- The screenshot introduction contradicts the three linked screenshot rows.
- The primary README architecture diagrams describe the Standard RCA path but
  do not include LangGraph. The opt-in graph is described later in text and in
  a separate document, leaving the first architecture view incomplete for
  someone evaluating the current UI.
- No dedicated “Known Limitations” section exists in the README. The caveats
  are visible in the release notice, benchmark section, and linked document,
  but a short summary near the status/architecture overview would improve
  scanability.
- The README is extensive. A short “5-minute reviewer path” near the top
  should point to prerequisites, sample data, the demo, and known limitations
  without requiring readers to navigate several long sections first.
- The local setup is Windows-oriented and includes several external services
  and model downloads. The README acknowledges equivalent manual setup, but
  does not offer a fast, reproducible reviewer/demo bundle.

## 5. Architecture Consistency Review

### Verified Implementation Shape

The code uses `StateGraph(InvestigationState)` with `supervisor`, `retriever`,
`analyzer`, `rca_agent`, `validator`, and `finalize` nodes. The FastAPI route
accepts `incident_id` and `question`, returns `rca`, `agent_trace`, and
`validation_result`, and the Streamlit Investigation page selects between
Standard RCA and Agentic Investigation. Finalization delegates report
persistence through the existing RCA generation service.

See [agentic_investigation.py](../backend/app/application/services/agentic_investigation.py),
[state.py](../backend/app/application/investigation/state.py),
[agentic_investigation.py API route](../backend/app/interfaces/api/v1/endpoints/agentic_investigation.py),
and [investigation.py UI](../frontend/pages/investigation.py).

### Inconsistencies to Correct in Documentation

1. **Agentic route bypasses the UI in the system diagram.**
   [Architecture_Diagrams.md](./Architecture_Diagrams.md) shows
   `USER --> AGENTIC_ROUTE`, while the implemented reviewer UI path is
   `User -> Streamlit -> FastAPI -> /investigate-agentic -> StateGraph`.
   A direct API caller is also supported, but should be drawn as an optional
   second entry path.
2. **Fallback is depicted as a separate graph node.** The implementation has
   no graph node named `fallback`: the Supervisor routes the `fallback`
   handoff to `rca_agent`, which builds the existing degraded content; the
   resulting draft is validated and then finalized. The separate FALLBACK
   node in `Architecture_Diagrams.md` and the “fallback node” wording in the
   design flow should be labeled as a path within the RCA Agent, not a
   StateGraph node.
3. **The README's main architecture omits the optional graph.** It should
   either include an optional FastAPI-to-LangGraph branch or clearly label its
   diagram as the Standard RCA path.
4. **Preserve the distinction between trace and audit.** The documentation
   mostly gets this right: `agent_trace` is per-response orchestration output;
   `validation_audit` is persisted with the report. Keep this explicit in any
   new diagram or screenshot captions.

The intended reviewer-facing flow is:

```text
User -> Streamlit -> FastAPI -> optional LangGraph StateGraph
     -> Supervisor-coordinated Retriever -> Analyzer -> RCA -> Validator
     -> existing report finalization / PostgreSQL persistence
```

The graph is not a strictly linear chain: the Supervisor controls handoffs,
validation retries, and the fallback route. ChromaDB remains the vector index;
PostgreSQL remains authoritative for incident/source/report records.

## 6. Reviewer FAQ

1. **Why use LangGraph?**  
   It makes the investigation stages, conditional handoffs, retry bounds, and
   trace explicit while keeping the existing RCA engine authoritative.

2. **Are these five independent autonomous LLM agents?**  
   No. They are bounded graph nodes implemented as application logic. The
   existing RCA generation stage is the only one that calls the chat model.

3. **How do the agents communicate?**  
   Nodes read and update a typed `InvestigationState`; graph edges return
   control to the deterministic Supervisor. The human-readable trace records
   orchestration events, not chain-of-thought.

4. **How is hallucination risk reduced?**  
   The workflow retrieves incident-scoped sources, constrains report output,
   validates citations and evidence support, retries bounded failures, and
   returns explicit uncertainty or degraded results. These controls reduce
   risk; they do not guarantee correctness.

5. **How is an RCA validated?**  
   The existing validator checks report structure and evidence/citation
   support, including canonical evidence and consistency rules. Failed
   attempts can be retried within configured bounds.

6. **How is auditability achieved?**  
   Validation attempts and support details are stored with the RCA report.
   The graph trace is returned for the run but is not itself the durable audit
   record.

7. **What does ChromaDB store, and why is PostgreSQL also used?**  
   ChromaDB supports vector similarity retrieval. PostgreSQL is authoritative
   for incidents, documents, source chunks, reports, and validation audit.

8. **Does the benchmark prove real-world RCA accuracy?**  
   No. The documented suite reports six fixture-level PASS and four PARTIAL
   PASS scenarios. All ten real-corpus evaluations and quantitative accuracy
   measures remain pending.

9. **Can the system remediate an incident?**  
   No. Recommendations are advisory; the system does not execute
   remediation. A responder must review evidence and choose any action.

10. **Is the project production ready?**  
    No. It is a portfolio/training release candidate. Real-corpus evaluation,
    measured accuracy, production deployment validation, SLAs, and production
    observability remain outstanding.

## 7. Portfolio Readiness Ratings

Scores assess demonstrated portfolio value from repository evidence, not
production maturity.

| Area | Score / 10 | Rationale |
|---|---:|---|
| Software Engineering | 8 | Layered boundaries, typed state/contracts, tests, and explicit error/validation paths are documented and visible in the graph implementation. |
| Backend Engineering | 8 | FastAPI routes, async use cases, PostgreSQL persistence, dependency injection, and API error mapping are represented; production operation is not validated. |
| RAG Engineering | 7 | Ingestion, chunking, embeddings, incident-scoped retrieval, reranking, and provenance are described; no relevance-labeled precision/recall results exist. |
| Knowledge Engineering | 6 | Root-cause and canonical evidence mappings are integrated, but classifier coverage is finite and lacks measured coverage on labeled incidents. |
| AI Reliability Engineering | 7 | Validation, retries, conservative fallback, audit, and human-review boundaries are strong design elements; false-accept/false-reject rates are unmeasured. |
| Evaluation Harness Engineering | 6 | Ten fixture scenarios and deterministic regressions exist; the real corpus, score thresholds, and quantitative measurements are pending. |
| LangGraph | 8 | Explicit StateGraph routing, shared typed state, bounded retries, fallback, finalization, API response trace, and UI selection are implemented. |
| Agentic AI | 7 | The workflow demonstrates controlled, observable handoffs; it is deliberately not five independent autonomous LLM agents and has no real-corpus evaluation. |

## 8. Final Readiness Scores

| Dimension | Score / 10 | Basis |
|---|---:|---|
| Reviewer Readiness | 6 | Strong written guides and sample logs, but most requested visuals are missing. |
| Submission Readiness | 6 | The project can be reviewed after local setup; first-time setup and screenshot gaps add avoidable friction. |
| GitHub Readiness | 7 | Good value proposition and limitations; the screenshot inventory is corrected, but most requested captures are still missing. |
| Documentation Score | 8 | Broad and technically useful documentation with no broken local links; some diagrams and historical design sections need clearer current-state labeling. |
| Demo Score | 6 | Timed flow covers the core story and now has sample data, but depends on warmed services and has a compressed closing segment. |
| **Overall Readiness** | **66%** | Equal-weight mean of the five dimensions above. |

## 9. Improvement Suggestions

### Before Training Portal Submission

1. Expand the screenshot checklist to the 15 requested categories, or label
   diagrams/textual artifacts as alternatives to screenshot files.
2. Recapture the three existing UI screenshots from the unmodified application
   at a consistent desktop viewport. Avoid hiding page content or changing the
   layout for the capture.
3. Clarify that the 5–10-minute walkthrough assumes the environment and
   models are already ready. Mark the PowerShell endpoint call as optional.
4. Update architecture diagrams to show both UI/API and optional direct API
   entry, describe the fallback as an RCA Agent path, and show finalization
   before persistence.

### Nice to Have

- Add a benchmark screenshot that shows fixture statuses and the
  real-corpus-pending caveat together.
- Add a redacted audit JSON image and one saved RCA report view.
- Add a concise “Start here” reviewer section near the top of README with
  prerequisites, demo data, run order, and expected duration.
- Mark the design document’s proposed folder structure and implementation plan
  clearly as historical context to distinguish them from implemented behavior.

## Final Recommendation

**ADDITIONAL POLISH RECOMMENDED**

The engineering and written explanation are strong enough to support training
review, and the limitations are responsibly stated. However, the current
repository does not yet satisfy the requested visual coverage: only 3 of 15
screens exist and all 3 need more faithful captures. Provide the missing
high-value screenshots and corrected diagrams before describing the repository
as a complete reviewer-ready showcase.
