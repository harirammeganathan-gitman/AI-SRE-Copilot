# AI SRE Copilot — Architecture Summary

## One-Line Description

An evidence-grounded incident investigation platform that combines
incident-scoped RAG, structured RCA generation, explicit validation, human
review, evaluation read models, and GitHub Actions failure ingestion.

## System Diagram

```mermaid
flowchart LR
    SOURCES[Logs / GitHub Actions] --> INGEST[Incident and evidence ingestion]
    INGEST --> PG[(PostgreSQL source of truth)]
    INGEST --> EMB[Ollama embeddings]
    EMB --> CH[(ChromaDB vector index)]
    USER[Responder] --> UI[Streamlit]
    UI --> API[FastAPI]
    API --> RAG[Incident-scoped RAG]
    CH --> RAG
    PG --> RAG
    RAG --> CLS[Deterministic classifiers]
    CLS --> MODEL[Ollama chat model]
    MODEL --> VALIDATE[RCA validator]
    VALIDATE --> REPORT[Persist report and audit]
    REPORT --> PG
    API --> GRAPH[Opt-in LangGraph orchestration]
    GRAPH --> SPECIALISTS[DNS / Storage / Memory / Kubernetes / Security / Network / CI-CD]
    SPECIALISTS --> GRAPH
    GRAPH --> RAG
    GRAPH --> MODEL
    GRAPH --> VALIDATE
    REPORT --> REVIEW[Human approve / reject / modify]
    REVIEW --> FEEDBACK[(Review snapshots)]
    FEEDBACK --> EVAL[Evaluation and review intelligence]
    CORPUS[(Labelled incident corpus)] --> EVAL
```

## Architectural Boundaries

- **PostgreSQL:** source of truth for incidents, documents, chunks, reports,
  validation audit, review feedback, corpus labels, and GitHub run/failure
  records.
- **ChromaDB:** vector search index. Retrieved hits are resolved back to
  PostgreSQL source records before being used as evidence.
- **RCA engine:** owns structured generation, validation, retry, fallback,
  persistence, and audit semantics.
- **LangGraph:** opt-in orchestration layer; the Supervisor routes retrieved
  evidence to deterministic specialist nodes, then hands off to the shared
  RCA and validator stages.
- **Human review:** stores decisions and modified snapshots without mutating
  generated reports.
- **Evaluation:** read-side comparisons over report, review, and corpus data;
  results do not automatically update model behavior.
- **GitHub integration:** authenticated event ingestion and incident/evidence
  creation through existing services; no separate RCA pipeline.

## Core Request Paths

### Standard incident investigation

`Question → incident-scoped retrieval → source resolution/reranking → structured RCA → validation/retry/fallback → report + audit`

### Dynamic investigation

`Question → retrieval → deterministic Supervisor → matched specialists → shared RCA → shared validator → report + trace`

### GitHub workflow failure

`Signed event/manual import → idempotent P3 incident → sanitized evidence ingestion → optional/manual investigation → review/evaluation`

## Main Technologies

| Concern | Current implementation |
|---|---|
| API | FastAPI |
| UI | Streamlit |
| Durable data | PostgreSQL |
| Vector index | ChromaDB |
| Embeddings and chat | Ollama-backed local model integration |
| Orchestration | LangGraph `StateGraph` |
| RCA evidence guidance | Deterministic classifiers and canonical evidence mappings |
| Validation | Structured, citation, evidence, severity, and actionability checks |

## Trust and Safety Model

1. Logs, webhook payloads, and model output are treated as untrusted.
2. Webhooks require HMAC-SHA256 signature verification.
3. Retrieved sources are incident-scoped and resolved from PostgreSQL.
4. RCA claims must cite retrieved evidence or verified canonical support.
5. Retry exhaustion and missing evidence produce explicit degraded or
   uncertain outcomes.
6. Recommendations are advisory; the application does not execute them.
7. Review feedback is retained separately from generated output.
8. Metrics are explicitly descriptive and not presented as production
   telemetry or real-corpus accuracy unless those are measured.

## Current Readiness

The application has deterministic and integration test coverage. The current
suite reports 332 passed and one skipped; the skipped live end-to-end test
requires PostgreSQL, ChromaDB, and Ollama. Live database migration validation,
live GitHub API validation, real-corpus RCA quality, production security
review, and production operational readiness remain open.

See the [System Design](System_Design.md) for detailed flows and the [Key
Engineering Decisions](Key_Engineering_Decisions.md) for rationale and
tradeoffs.
