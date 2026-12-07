# Roadmap

Completed prototype work is identified explicitly below. Future entries are
intentions, not delivery commitments.

## v1.1.0 - Benchmark and Evaluation Expansion

- Expand the deterministic scenario benchmark.
- Establish a versioned, appropriately curated real-incident corpus.
- Define evaluation protocols and acceptance thresholds before scoring.
- Report root-cause and severity metrics, recommendation review, validation
  false-accept/false-reject behavior, retrieval metrics, and end-to-end latency.
- Use results to review readiness for a stable `v1.1.0` release.

## v1.2.0 - Dynamic LangGraph Multi-Agent Investigation (Implemented)

An opt-in `StateGraph` workflow is implemented at
`POST /api/v1/investigate-agentic`. It reuses the existing RCA engine and keeps
the original incident RCA route unchanged. See the
[agentic investigation demo](Agentic_Investigation_Demo.md) and
[v1.2.0 LangGraph design](LangGraph_Investigation_Design.md).

Implemented graph roles:

- **Supervisor:** evidence-driven specialist selection, retry bounds, and finalization.
- **Retriever:** incident-scoped RAG search.
- **Specialists:** DNS, Storage, Memory, Kubernetes, Security, and Network
  agents run only for matched retrieved patterns and emit source-linked
  findings.
- **RCA:** existing structured RCA generation and fallback.
- **Validator:** existing validator and audit path.

Supervisor-selected specialist nodes run sequentially. Findings do not
supersede or modify the existing RCA candidates; the existing RCA generation,
validator, report audit, ChromaDB retrieval, and PostgreSQL persistence remain
the source of truth. Only RCA generation invokes the chat model. The API
returns participating agents, source-linked findings, routing decision, and
investigation summary; Streamlit displays these alongside the existing report
and trace. Real-corpus and production evaluation remain pending.

## v1.3.0 - Human-in-the-Loop RCA Review (Implemented)

- Add `incident_review_feedback` with append-only review actions, notes,
  timestamps, and modified RCA snapshots; generated reports remain immutable.
- Expose `POST /api/v1/review-rca`, review history, and aggregate action rates.
- Provide Streamlit approve, reject, modify, and reviewer-notes controls on the
  RCA Reports page.
- Show approval, rejection, and modification rates with review-action counts.
- Record modified human RCA snapshots separately; do not alter or revalidate
  the authoritative RCA engine output.

## v1.4.0 - Evaluation & Observability Dashboard (Implemented)

- Add `GET /api/v1/dashboard/evaluation` to aggregate RCA, review, quality,
  LangGraph, benchmark-status, and audit metrics from existing persisted data.
- Add the Streamlit Evaluation Dashboard with charts for distributions,
  participation, routing, and rejection rules.
- Persist LangGraph participants, route decisions, and trace with each
  agentic report from migration 008 onward; earlier investigations are not
  backfilled.
- Keep benchmark metrics explicitly pending until benchmark-run outcomes have
  a defined runtime source; do not infer them from RCA or pytest results.
- Preserve the existing RCA generation, validation, and review behavior.

## v1.5.0 - Feedback Learning & Review Intelligence (Implemented)

- Compare generated report snapshots with immutable reviewer modifications
  for root-cause, impact, consequence, severity, and recommendation changes.
- Add review intelligence metrics for reviewer correction rate, modified
  root-cause labels, changed severity levels, rejection evidence categories,
  and weekly approval/modification trends.
- Add cursor-paginated `GET /api/v1/review-rca/dataset` records containing
  `generated_rca`, `reviewed_rca`, and `approval_status`, with a JSONL download
  on the Evaluation Dashboard.
- Reuse existing review/report data; no database schema change or RCA/
  validator change. Analytics are not used to train or alter inference.

## v1.6.0 - Evaluation Dataset Management (Implemented)

- Add `GET /api/v1/evaluation/dataset` with search, status/severity/evidence
  category filters, safe sorting, and page-based pagination.
- Add `GET /api/v1/evaluation/stats` for sample counts, review rates, top
  corrections, and changed RCA field categories.
- Add a Streamlit Evaluation Dataset page with generated/reviewed RCA,
  approval status, review timestamp, and JSON/JSONL/CSV exports.
- Integrate dataset metrics into the Evaluation Dashboard.
- Reuse PostgreSQL review/report records without changing the RCA generation
  or validation paths or adding a dataset migration.

## v1.7.0 - Ground Truth Evaluation Engine (Implemented)

- Add `GET /api/v1/evaluation/metrics` with root-cause, severity, impact,
  consequence, recommendation acceptance, approval, modification, and
  rejection metrics.
- Add paginated `GET /api/v1/evaluation/comparison` records containing
  generated and reviewed versions plus field-level comparisons.
- Add overall/category accuracy, top modified categories, and weekly accuracy
  trends to the Evaluation Dashboard and a dedicated Evaluation Quality page.
- Use approved reports and modified reviewer snapshots as ground truth;
  exclude rejected reviews without a corrected RCA from field-accuracy
  denominators while retaining them in action rates.
- Calculate comparison records from existing persisted reports and review
  snapshots; do not change RCA generation/validation or duplicate their
  source-of-truth data.

## v1.8.0 - Real Incident Corpus Management (Implemented)

  - Add migration 009 for a separately managed `real_incident_corpus` with
    expected root cause, severity, impact, and consequence labels plus optional
    linkage to an immutable RCA report.
  - Add `GET /api/v1/corpus`, `POST /api/v1/corpus`,
    `PUT /api/v1/corpus/{corpus_id}`, `POST /api/v1/corpus/import`, and
    `GET /api/v1/corpus/metrics`.
  - Support server-side search, severity/source/link filters, pagination, and
    atomic batches of up to 500 JSON, JSONL, or CSV records through the
    Incident Corpus page.
  - Compare generated and latest reviewed RCA snapshots to corpus ground truth;
    expose root-cause, severity, impact, consequence, overall macro accuracy,
    and generated/reviewed and reviewed/ground-truth agreement rates.
  - Keep corpus analytics observational; do not modify RCA generation,
    validation, report persistence, or review history.

## v2.0.0 - GitHub Actions Incident Integration (Implemented)

- Add signed `workflow_run` and `workflow_job` webhook ingestion and manual
  workflow-failure import. Reject unsigned webhooks; successful and unrelated
  events are acknowledged without creating incidents.
- Add migration 010 with `github_workflow_runs` and
  `github_workflow_failures`, including run identity, job/step details,
  failure evidence, incident linkage, and investigation status.
- Reuse incident creation and document ingestion so each workflow failure
  creates one idempotent P3 incident and indexes sanitized log/evidence in the
  existing retrieval system.
- Optionally retrieve GitHub Actions job logs with a read-scoped GitHub token.
  Manual import accepts a relevant log excerpt. Auto-investigation remains
  disabled by default and can be enabled by configuration or started manually.
- Add the CI/CD Agent for test, build, Docker build, and deployment failure
  patterns, alongside the existing specialists and shared RCA/validation path.
- Add the GitHub Integrations page, run/incident history and
  `GET /api/v1/integrations/github/metrics` for imported incidents,
  investigation success, and human review outcomes.
- Preserve the existing RCA engine, validator, audit, retrieval, and persistence
  workflows as authoritative; GitHub analytics are observational.

## Release Discipline

Each milestone should preserve human review, explicit uncertainty, evidence
provenance, and documented evaluation limits. Production deployment work
requires separate security, reliability, and operations planning.
