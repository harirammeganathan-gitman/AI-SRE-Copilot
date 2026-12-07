# AI SRE Copilot — System Design

## 1. Purpose

AI SRE Copilot is an incident-investigation platform that combines
incident-scoped retrieval, structured LLM-assisted RCA, deterministic
validation, human review, evaluation datasets, and GitHub Actions failure
ingestion.

The design prioritizes evidence traceability and controlled failure behavior
over unconstrained agent autonomy. The existing RCA service and validator
remain authoritative for both standard and LangGraph-assisted investigations.

## 2. Scope and Status

### In scope

- Incident and log ingestion.
- Semantic evidence retrieval with source provenance.
- Structured RCA generation and validation.
- Optional dynamic specialist routing.
- Human review and review history.
- Dataset and ground-truth evaluation read models.
- Signed GitHub Actions webhooks and manual imports.
- Streamlit operational and evaluation pages.

### Not a current guarantee

- Production availability, security certification, or operational SLOs.
- Measured accuracy on a representative real-world incident corpus.
- Autonomous remediation or independent multi-LLM agent consensus.
- Automatic model training from reviewer feedback.

## 3. Requirements

### Functional

1. Associate evidence with an incident.
2. Retrieve and cite incident-relevant evidence.
3. Generate structured RCA output with uncertainty where evidence is weak.
4. Validate claims and report consistency before accepting the result.
5. Persist reports and validation audit information.
6. Allow approve, reject, and modify review actions.
7. Compare generated, reviewed, and labelled incident data.
8. Convert GitHub workflow failures into evidence-backed incidents.
9. Expose traces and aggregate metrics through the UI and API.

### Reliability and safety properties

- The vector index is not the source of truth.
- Generated text is untrusted until it passes validation.
- Failed or exhausted generation paths are represented explicitly.
- Retrieval and evidence stay incident-scoped.
- Recommendations remain advisory; the platform does not execute them.
- Webhook authenticity is verified before event processing.
- GitHub Actions logs have size and redirect-host limits and are redacted
  before persistence.

## 4. Architecture

```mermaid
flowchart TB
    subgraph Clients
        OP[Responder / Reviewer]
        GH[GitHub Actions]
    end
    subgraph Presentation
        ST[Streamlit: Operations, Reviews, Evaluation]
    end
    subgraph API
        FAST[FastAPI v1]
        WH[Signed GitHub Webhook]
    end
    subgraph Application
        ING[Document Ingestion]
        RAG[Incident-scoped RAG]
        RCA[Existing RCA Service]
        GRAPH[Opt-in LangGraph]
        REV[Review Service]
        EVAL[Evaluation Read Models]
        GHI[GitHub Integration Service]
    end
    subgraph Data
        PG[(PostgreSQL)]
        VEC[(ChromaDB)]
    end
    subgraph Models
        EMB[Ollama Embeddings]
        CHAT[Ollama Chat Model]
        CLS[Deterministic Classifiers]
    end
    OP --> ST --> FAST
    GH -->|HMAC-SHA256| WH --> GHI
    FAST --> ING
    FAST --> RAG
    FAST --> RCA
    FAST --> GRAPH
    FAST --> REV
    FAST --> EVAL
    GHI --> ING
    GHI --> GRAPH
    ING --> PG
    ING --> EMB --> VEC
    RAG --> VEC
    RAG --> PG
    RCA --> RAG
    RCA --> CLS
    RCA --> CHAT
    GRAPH --> RAG
    GRAPH --> RCA
    GRAPH --> PG
    REV --> PG
    EVAL --> PG
```

### Component responsibilities

| Component | Responsibility |
|---|---|
| Streamlit | Incident workflows, RCA review, integration history, and evaluation views. |
| FastAPI | Versioned API, request validation, dependency wiring, and error mapping. |
| Application services | Use-case orchestration; framework-independent service boundaries. |
| PostgreSQL | Authoritative incident, document, chunk, report, validation audit, review, corpus, and GitHub integration records. |
| ChromaDB | Vector search over embedded chunks and metadata. |
| Ollama | Local embedding and chat inference in the current configuration. |
| Classifiers | Deterministic operational pattern, canonical evidence, and severity guidance. |
| Validator | Evidence, citation, schema, severity, and actionability checks. |

## 5. Data Model and Ownership

Existing and added records have distinct responsibilities:

- **Incidents, documents, chunks, RCA reports:** operational investigation
  records; PostgreSQL is authoritative.
- **Validation audit:** retries, failed rules, support details, and validation
  outcomes associated with report generation.
- **Review feedback:** append-only approve/reject/modify action, reviewer
  notes, timestamp, and optional full modified RCA snapshot. A review does
  not overwrite the generated report.
- **Evaluation corpus:** separately curated expected root cause, severity,
  impact, and consequence labels, with optional report linkage.
- **GitHub workflow runs:** repository/run identity, workflow metadata,
  incident link, and investigation/report status.
- **GitHub workflow failures:** job/step metadata, sanitized failure message,
  bounded log excerpt, and incident link.
- **ChromaDB vectors:** retrieval index entries. These are resolved to
  PostgreSQL chunks before evidence is used downstream.

Migrations 007–010 introduce review feedback, evaluation observability,
labelled corpus, and GitHub integration data respectively. Apply migrations
in numeric order. A live database migration was not part of the test suite
described here.

## 6. RAG and RCA Request Flow

```mermaid
sequenceDiagram
    actor User
    participant API as FastAPI
    participant RAG as RAG Service
    participant Vec as ChromaDB
    participant DB as PostgreSQL
    participant Class as Classifiers
    participant Model as Ollama
    participant Val as RCA Validator

    User->>API: Incident ID + investigation question
    API->>RAG: Search with incident scope
    RAG->>Model: Embed normalized query
    RAG->>Vec: Retrieve bounded vector candidates
    RAG->>DB: Resolve candidate chunk IDs for incident
    RAG->>RAG: Lexical/semantic rerank and assemble source context
    RAG-->>API: Context + evidence references
    API->>Class: Derive candidate patterns and guidance
    API->>Model: Request structured RCA
    Model-->>API: Candidate report
    API->>Val: Validate report against retrieved sources
    alt Accepted
        Val-->>API: Validated support
    else Correctable failure within retry bound
        Val-->>API: Failed rules and safe correction feedback
        API->>Model: Bounded retry
        Model-->>API: Revised candidate
    else Exhausted
        API->>API: Explicit degraded fallback
    end
    API->>DB: Persist report and validation audit
    API-->>User: Report, source references, and status
```

### Retrieval mechanics

The retrieval implementation embeds the query, requests up to the configured
candidate limit (default 15), resolves hits against incident-scoped
PostgreSQL chunks, and reranks to a smaller set (default 5). The current
reranker uses:

`score = 0.7 × lexical_overlap + 0.3 × vector_similarity`

This simple blend gives query term overlap a visible role while retaining
semantic similarity. It is an initial engineering choice, not a benchmarked
optimal formula. The selected chunks carry stable chunk IDs, source file, line
range, excerpt, and relevance score into evidence context.

## 7. Generation and Validation

The RCA response is structured rather than free-form. Generation receives
retrieved context and candidate classifier guidance. Validation verifies
claims against retrieved evidence and checks cited source IDs, required
evidence, severity consistency, and actionable recommendations and preventive
actions.

The service uses a bounded retry policy. On exhaustion, it records a degraded
fallback rather than representing an invalid model output as a normal
validated report. When sources are absent, it requires explicit root-cause
uncertainty and low confidence. Exact output and audit details remain
persisted for subsequent human review.

## 8. LangGraph Design

The graph state is typed and scoped to one investigation. It includes
retrieved evidence, detected patterns, participating agents, source-linked
findings, routing decision, trace, draft, validation state, retry count, and
final report. Service clients and repositories are injected into the graph
rather than serialized into state.

The Supervisor is deterministic. After retrieval it selects matching
specialists from evidence and existing classifier results. Selected nodes run
sequentially in a stable order:

1. DNS
2. Storage
3. Memory
4. Kubernetes
5. Security
6. Network
7. CI/CD

Specialists produce bounded, source-linked findings. The RCA Agent then
reuses the existing generation path, and the Validator node reuses the
existing validator. The graph is opt-in and does not change the standard RCA
endpoint contract.

## 9. GitHub Actions Integration

### Ingestion path

1. Receive `workflow_run` or `workflow_job` webhook.
2. Verify `X-Hub-Signature-256` against the configured webhook secret using
   HMAC-SHA256 and constant-time comparison.
3. Ignore unrelated or successful events; normalize failed events.
4. Create or retrieve the deterministic P3 incident for `(repository, run_id)`.
5. Persist run metadata and failure information.
6. Optionally fetch job logs with a configured GitHub token.
7. Pass sanitized evidence through the existing document-ingestion service.
8. Leave investigation manual unless auto-investigation is explicitly
   configured or requested.
9. Reuse the LangGraph/standard RCA, review, and evaluation workflows.

Log retrieval limits the archive and job log sizes, validates redirected
download hosts, does not forward the GitHub API token to the archive host, and
redacts common token/credential formats before persistence.

### API surface

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/integrations/github/webhook` | Signed GitHub workflow events. |
| `POST /api/v1/integrations/github/import` | Normalized manual import. |
| `GET /api/v1/integrations/github/runs` | Persisted run history. |
| `GET /api/v1/integrations/github/incidents` | Incident-linked integration history. |
| `GET /api/v1/integrations/github/metrics` | Import, investigation, and review aggregates. |
| `POST /api/v1/integrations/github/runs/{run_id}/investigate` | Manually start investigation for a run. |

## 10. Human Review and Evaluation

Review actions are persisted separately from the generated report. An
approved report is treated as accepted reviewer ground truth; a modified
report provides a corrected snapshot. A rejected report without a correction
does not provide field-level truth and is excluded from accuracy denominators.

The evaluation services aggregate:

- RCA totals, validation/degraded counts, and fallback rates.
- Review approval, rejection, modification, and correction rates.
- Field-level generated-versus-reviewed comparisons.
- Root-cause, severity, impact, consequence, and recommendation metrics.
- LangGraph participation and routing frequencies.
- Corpus accuracy and agreement rates where labels and reports are linked.
- GitHub import, investigation, and review outcomes.

Metric APIs are read models over persisted records. They are not Prometheus
telemetry and do not imply production service-level observability.

## 11. Security and Trust Boundaries

- Uploaded logs, webhook payloads, and model output are untrusted.
- Webhook processing fails closed if the signing secret is absent or invalid.
- The GitHub token is optional and used only for GitHub API calls.
- Redirected archives are restricted to expected HTTPS hosts; API credentials
  are not forwarded to them.
- Evidence retrieval is incident-scoped and source references are resolved
  against durable records.
- Failure snippets have size bounds and common credential patterns are
  redacted before persistence.
- Reviewer notes and raw logs are not returned in integration metrics.
- Recommendations are advisory; no remediation execution interface exists.

## 12. Failure Handling and Observability

- Invalid or empty questions fail explicitly.
- Missing evidence yields a conservative uncertain report.
- Invalid structured generations are retried within a configured bound.
- Exhausted retries are identified as degraded and audited.
- GitHub imports are idempotent on repository and run identity.
- Investigation status records not requested, running, succeeded, or failed.
- Agent trace is human-readable and distinct from validation audit.
- Dashboard aggregates are persistence-backed and should not be confused with
  external telemetry or availability monitoring.

## 13. Testing and Current Readiness

The repository currently reports **332 passed, 1 skipped** in the project
test suite, with Ruff and mypy passing. The skipped live end-to-end test
requires PostgreSQL, ChromaDB, and Ollama. This validates implemented code
paths and deterministic test fixtures; it does not establish real-corpus
accuracy or production readiness.

Next design validation steps:

1. Apply migrations 001–010 to a disposable PostgreSQL instance and test
   repository queries/upserts against the target database version.
2. Run signed webhook fixtures through a real local API deployment.
3. Exercise GitHub API log retrieval against a controlled repository with
   least-privilege token permissions.
4. Evaluate retrieval recall and RCA fields on a reviewed incident corpus.
5. Define deployment security, retention, privacy, availability, and
   observability requirements before operational use.
