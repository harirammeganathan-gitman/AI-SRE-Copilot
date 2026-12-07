# AI SRE Copilot Architecture

## High-Level System Architecture

```mermaid
flowchart TD
    USER[User / SRE responder] --> UI[Streamlit application]
    UI --> API[FastAPI REST API]
    GITHUB[GitHub Actions] --> GH_API[Signed workflow webhook]
    GH_API --> GH_SERVICE[GitHub integration service]
    UI --> GH_IMPORT[Manual workflow import]
    GH_IMPORT --> GH_SERVICE
    GH_SERVICE --> INCIDENTS[Existing incident service]
    INCIDENTS --> PG
    GH_SERVICE --> LOGS[Existing document ingestion]
    LOGS --> PG
    LOGS --> EMBED
    EMBED --> CHROMA
    GH_SERVICE --> GRAPH
    API --> APP[Application services]
    APP --> RAG[RAG engine]
    RAG --> CLASSIFIER[Root-cause and canonical evidence classifiers]
    CLASSIFIER --> LLM[Ollama - Llama 3.1]
    LLM --> VALIDATOR[RCA validator]
    VALIDATOR --> AUDIT[Validation audit]
    AUDIT --> PG[(PostgreSQL)]
    USER --> REVIEW[Human review actions]
    REVIEW --> REVIEW_API[POST /api/v1/review-rca]
    REVIEW_API --> REVIEW_SERVICE[RCA review service]
    REVIEW_SERVICE --> FEEDBACK[(incident_review_feedback)]
    REVIEW_SERVICE --> RCA_REPORT[RCA report lookup]
    RCA_REPORT --> PG
    UI --> EVAL_PAGE[Evaluation Dashboard]
    UI --> DATASET_PAGE[Evaluation Dataset]
    UI --> QUALITY_PAGE[Evaluation Quality]
    EVAL_PAGE --> EVAL_API[GET /api/v1/dashboard/evaluation]
    EVAL_API --> EVAL_SERVICE[Evaluation aggregation service]
    EVAL_SERVICE --> PG
    EVAL_API --> REVIEW_ANALYTICS[Review Intelligence service]
    REVIEW_ANALYTICS --> FEEDBACK[(incident_review_feedback)]
    REVIEW_ANALYTICS --> REPORTS[(rca_reports)]
    DATASET_PAGE --> DATASET_API[GET /api/v1/evaluation/dataset and /stats]
    DATASET_API --> REVIEW_ANALYTICS
    REVIEW_ANALYTICS --> DATASET[Filtered evaluation dataset and aggregates]
    QUALITY_PAGE --> QUALITY_API[GET /api/v1/evaluation/metrics and /comparison]
    QUALITY_API --> GROUND_TRUTH[Ground-truth evaluation service]
    GROUND_TRUTH --> FEEDBACK
    GROUND_TRUTH --> REPORTS
    UI --> CORPUS_PAGE[Incident Corpus]
    UI --> EVAL_PAGE[Evaluation Dashboard]
    CORPUS_PAGE --> CORPUS_API[Corpus CRUD / import / metrics API]
    EVAL_PAGE --> CORPUS_API
    CORPUS_API --> CORPUS_SERVICE[Corpus management and evaluation service]
    CORPUS_SERVICE --> CORPUS[(real_incident_corpus)]
    CORPUS_SERVICE --> REPORTS
    CORPUS_SERVICE --> FEEDBACK
    GRAPH[LangGraph investigation] --> TRACE[(agentic_investigation_traces)]
    TRACE --> PG
    API --> INGEST[Log ingestion and chunking]
    INGEST --> PG
    INGEST --> EMBED[Ollama embedding model]
    EMBED --> CHROMA[(ChromaDB)]
    CHROMA --> RAG
    PG --> RAG
```

The classifier supplies candidate patterns and evidence guidance to generation;
it does not independently establish a cause. The validator checks the generated
report against retrieved source material before it is accepted or stored.

```mermaid
sequenceDiagram
    actor User
    participant UI as Streamlit
    participant API as FastAPI
    participant RAG as RAG / retrieval
    participant DB as PostgreSQL
    participant Vec as ChromaDB
    participant Model as Ollama / Llama 3.1
    participant Validator as RCA validator

    User->>UI: Upload logs and ask incident question
    UI->>API: Send incident-scoped request
    API->>DB: Store incident, document, and chunks
    API->>Vec: Index chunk embeddings and metadata
    API->>RAG: Retrieve evidence for the question
    RAG->>Vec: Search relevant vectors
    RAG->>DB: Resolve authoritative source records
    RAG->>Model: Request structured, source-grounded RCA
    Model-->>RAG: Candidate RCA
    RAG->>Validator: Validate claims, citations, and consistency
    Validator-->>RAG: Validated result or validation failures
    RAG->>DB: Persist report and audit
    API-->>UI: Return report, sources, and status
    UI-->>User: Display findings for human review
    User->>UI: Approve, reject, or modify; add notes
    UI->>API: POST /api/v1/review-rca
    API->>DB: Append review action and optional modified snapshot
    API-->>UI: Return persisted review feedback
    UI-->>User: Display review history and aggregate rates
```

## Layer Responsibilities

### User and Streamlit

The user creates or selects an incident, uploads operational log files, asks an
incident-specific question, and reviews the resulting report and source
citations. The Streamlit UI presents results; it is not the system of record.

### FastAPI

The API exposes versioned incident, ingestion, health, and RCA operations. It
validates request shapes, scopes work to an incident, and delegates use cases
through application services.

### Application Services

Application services coordinate ingestion, retrieval, generation, retries,
validation, persistence, report history, and human review. This layer owns the workflow
without making the domain depend on Streamlit, FastAPI, or database libraries.

### GitHub Actions Integration

The GitHub integration accepts signed `workflow_run` and `workflow_job`
webhooks and normalized manual imports. It uses the existing incident service
to create an idempotent P3 incident, then passes failure context through the
existing document-ingestion service so logs are persisted and indexed for
incident-scoped retrieval. If `AI_SRE_GITHUB_TOKEN` is configured, a bounded
GitHub Actions API client fetches failed job logs; snippets are size-limited
and common token/credential formats are redacted before persistence.

Auto-investigation is disabled by default. When enabled in configuration, or
requested explicitly, the integration invokes the existing LangGraph runner
after evidence ingestion. The CI/CD specialist contributes source-linked
findings for test, build, Docker build, and deployment patterns. It does not
replace RCA generation or validation. Run metadata, failure details,
investigation status, and report linkage are stored in the dedicated GitHub
integration tables.

### RAG Engine

The RAG flow retrieves relevant chunks for an incident-specific question,
reranks and assembles source context, and returns source identifiers and
metadata. Sources are resolved against PostgreSQL records to preserve
incident ownership and provenance.

### Root-Cause and Canonical Evidence Classifiers

Deterministic classifiers identify supported operational patterns and produce
candidate root causes, impacts, consequences, and severity guidance. Their
outputs are candidate evidence aids; they are not proof and are subject to
source verification by the validator.

### Llama 3.1 via Ollama

Ollama provides local model inference for structured RCA generation. The model
receives a constrained prompt containing retrieved evidence and candidate
guidance. Its output is untrusted until parsed and validated.

### RCA Validator

The validator checks schema expectations, cited source identifiers, source
quotes or verified canonical support, evidence categories, consistency,
severity, and actionable recommendations. Invalid generations can be retried
with feedback; retry exhaustion leads to an explicitly degraded result.

### Audit Trail

Validation attempts retain rejection categories, failed rules, reasons,
generated output, and support details such as source ID, supporting quote, and
validated claim. The audit makes validation decisions reviewable; it is not a
replacement for service telemetry or an external immutable audit system.

### PostgreSQL

PostgreSQL is the durable source of truth for incidents, uploaded document
records, chunks, versioned RCA reports, validation audit information, and
GitHub workflow run/failure records.
Reports and audit data are stored so they can be retrieved for later review.

Human review actions are stored in `incident_review_feedback`, linked to both
incident and report. Modify actions store a full RCA snapshot in `modified_rca`;
they do not update the generated `rca_reports` row.

The Evaluation Dashboard aggregates report quality, review, LangGraph, and
validation-audit metrics from PostgreSQL. Migration 008 stores participating
agents, routing decisions, and trace for new LangGraph reports; historical
investigations are not backfilled. Benchmark outcomes remain pending because
no runtime benchmark result store or runner is configured. The dashboard
does not modify RCA generation or validation.

Review Intelligence joins immutable generated reports with append-only
review-feedback snapshots. It calculates field-level changes, correction
rates, review trends, and paginated evaluation/training records. Dataset
exports omit incident/report identifiers, reviewer notes, and source IDs.
Rejected categories summarize evidence categories present on rejected reports;
the system does not store a field-specific rejection reason. These aggregates
are observational only and are not fed back into RCA generation or validation.

The Evaluation Dataset page adds text search, review-status/severity/evidence
category filters, whitelisted sorting, and page-based pagination over those
same records. Its stats endpoint reuses review metrics and tracked field
correction counts. JSON, JSONL, and CSV downloads contain the current filtered
page. No dataset-specific schema is introduced.

The Evaluation Quality page uses an evaluation read model over the same
immutable report and append-only review snapshots. Approved reviews treat the
generated report as accepted ground truth; modified reviews compare against
their stored reviewer snapshot. Rejected reviews without a corrected RCA have
no field ground truth and are excluded from accuracy denominators. Comparison
records expose both versions and calculated field matches; they are computed
from persisted source snapshots rather than duplicated in a second table, so
they remain consistent with review history. The engine is observational and
does not feed results into RCA generation or validation.

The Incident Corpus page manages external or curated labelled incidents in
`real_incident_corpus`, separate from the operational incident registry.
Migration 009 stores expected root cause, severity, impact, and consequences,
plus an optional link to an immutable report. The API provides create, update,
search/filter/paginated browse, and transactional batch import for JSON, JSONL,
and CSV. Its metrics compare generated and latest reviewed RCA snapshots with
the labelled fields and report field accuracy and agreement rates. Missing
values are excluded; unavailable rates are `null`. This read model does not
modify RCA generation, validation, report persistence, or review history.

### ChromaDB

ChromaDB stores vector representations and metadata used to find relevant
chunks. It is a retrieval index, not the authoritative incident or report
store; PostgreSQL retains the durable source records.

### Ollama Embeddings

The embedding model converts chunks and retrieval queries into vectors.
Embeddings are indexed in ChromaDB and used as one part of evidence retrieval.

## Data and Trust Boundaries

- Uploaded logs and model output are untrusted inputs.
- GitHub webhooks must include a valid HMAC-SHA256 signature; the configured
  webhook secret is never returned by the API.
- GitHub log downloads use a scoped token only for the GitHub API. Redirected
  archive URLs are host-validated and fetched without forwarding that token.
- Retrieval is incident-scoped; cited source IDs must resolve to retrieved
  evidence.
- Canonical classifier mappings are accepted only when linked to verified
  retrieved evidence.
- Recommendations are advisory. The system does not execute remediation.
- RCA findings require human review before operational action.

## Architecture Status

The architecture is implemented and validated through focused deterministic
regressions and local development flows. Real-corpus quality, production
deployment, operational observability, and production availability have not
been certified. See [Known Limitations](Known_Limitations.md).
