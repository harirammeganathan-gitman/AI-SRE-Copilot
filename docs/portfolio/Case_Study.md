# AI SRE Copilot: Evidence-Grounded Incident Investigation

## Executive Summary

AI SRE Copilot is a portfolio project exploring how to make AI-assisted
incident investigation more traceable, reviewable, and measurable. It turns
operational evidence and GitHub Actions failures into structured root-cause
analysis (RCA) reports, then validates and persists those reports for human
review and evaluation.

The central engineering decision is to keep the RCA generation and validation
pipeline authoritative. Retrieval, deterministic classifiers, specialist
agents, and local model inference contribute evidence and candidate analysis;
they do not bypass the validator or independently make operational changes.
The system provides recommendations only. It does not execute remediation.

This is a demonstrated engineering prototype, not a production-certified
incident platform. Real-corpus evaluation and live service validation remain
open work.

## The Problem

Incident evidence is often fragmented across logs, workflow output, and
infrastructure signals. Responders must identify relevant evidence, establish
which sources support a hypothesis, communicate impact and severity, and
decide what to investigate next. A general-purpose language model can produce
plausible explanations, but plausibility alone is not adequate for operational
use.

This project addresses the workflow problem: how to organize evidence
retrieval, generate a structured hypothesis, check that hypothesis against
retrieved sources, expose uncertainty, preserve a review trail, and evaluate
the system against human and curated labels.

## Goals and Boundaries

**Goals**

- Ingest incident logs and GitHub Actions failure context.
- Retrieve evidence scoped to an incident and preserve source identifiers.
- Produce a structured RCA with evidence, impact, consequence, severity,
  recommendations, and preventive actions.
- Validate the result before persistence and expose degraded outcomes.
- Allow reviewers to approve, reject, or modify reports with notes.
- Compare generated reports with reviewer feedback and labelled incidents.
- Demonstrate opt-in, evidence-driven LangGraph routing with traceable
  specialist findings.

**Explicit boundaries**

- The project does not claim that a generated RCA is always correct.
- It does not execute remediation or make changes to production systems.
- Human corrections are evaluation data; they do not automatically retrain
  the model or alter generation and validation behavior.
- Dynamic routing is a deterministic prototype, not a set of independent,
  production-validated autonomous LLM agents.

## System at a Glance

```mermaid
flowchart LR
    LOGS[Operational logs] --> INGEST[Existing ingestion service]
    GH[GitHub Actions failure] --> WEBHOOK[Signed webhook or manual import]
    WEBHOOK --> GH_SVC[GitHub integration service]
    GH_SVC --> INCIDENT[Existing incident service]
    GH_SVC --> INGEST
    INGEST --> PG[(PostgreSQL: source of truth)]
    INGEST --> EMBED[Ollama embeddings]
    EMBED --> CHROMA[(ChromaDB: vector index)]
    UI[Streamlit] --> API[FastAPI]
    API --> RAG[Incident-scoped RAG]
    CHROMA --> RAG
    PG --> RAG
    RAG --> CLASSIFIER[Deterministic classifiers]
    CLASSIFIER --> MODEL[Ollama chat model]
    MODEL --> VALIDATOR[RCA validator]
    VALIDATOR --> REPORT[Persist report and audit]
    REPORT --> PG
    API --> GRAPH[Opt-in LangGraph workflow]
    GRAPH --> RAG
    GRAPH --> MODEL
    GRAPH --> VALIDATOR
    REVIEW[Human review] --> FEEDBACK[(Review feedback)]
    REPORT --> REVIEW
    FEEDBACK --> EVAL[Review and quality evaluation]
    CORPUS[(Labelled incident corpus)] --> EVAL
```

PostgreSQL stores authoritative incident and report records. ChromaDB is a
retrieval index. The vector store helps find candidates; source records are
resolved from PostgreSQL before they are presented to generation and
validation.

## Investigation Design

### Retrieval-Augmented Generation

Uploaded content is normalized and split into chunks with deterministic
identifiers and line metadata. Chunk records are persisted, embedded with the
configured Ollama embedding model, and indexed in ChromaDB with incident-aware
metadata.

For an RCA question, the RAG service:

1. Embeds the normalized query.
2. Retrieves a bounded candidate set from the vector index, applying the
   incident scope.
3. Resolves candidate chunk identifiers back to persisted PostgreSQL source
   records.
4. Reranks candidates with a lightweight lexical/semantic score.
5. Builds context and evidence references containing source IDs, excerpts,
   file names, and line ranges.

The current defaults retrieve up to 15 candidates and rerank to 5. The
reranker combines lexical overlap and vector similarity; this is a pragmatic,
transparent baseline, not a learned reranker or a claim of optimal retrieval.

### RCA Generation and Validation

The generation path uses deterministic root-cause and canonical-evidence
classifiers to provide candidate guidance, then requests structured output
from the configured local Ollama chat model. Model output is treated as
untrusted input.

The existing validator checks report structure, retrieved source ownership,
cited source IDs, evidence support, severity consistency, and actionable
recommendations and preventive actions. Correctable failures can be retried
within a configured bound. If generation remains invalid, the system follows
an explicitly degraded fallback path; insufficient evidence yields a
conservative, uncertain report rather than an invented cause. Reports and
validation attempts are persisted for later review.

### Dynamic LangGraph Orchestration

An opt-in `StateGraph` retrieves evidence once, asks a deterministic
Supervisor to select relevant specialists, and runs matched specialists
sequentially in a stable order. Current specialists cover DNS, Storage,
Memory, Kubernetes, Security, Network, and CI/CD. They return source-linked
findings rather than replacing the existing RCA engine.

The graph then uses the shared RCA generation and validation stages. Its
human-readable trace records routing and handoffs; it is not model
chain-of-thought or a telemetry stream. The original RCA endpoint remains
available independently of the agentic route.

### GitHub Actions Integration

Signed `workflow_run` and `workflow_job` events, or normalized manual imports,
are converted into idempotently linked P3 incidents. Failure metadata and
available log excerpts are passed through existing document ingestion so
retrieval can use them as incident evidence. Optional GitHub log fetching
requires a configured token; downloaded content is bounded, redirects are
host-checked, and common credential patterns are redacted before persistence.

Automatic investigation defaults off. An operator can trigger investigation
manually, or an installation can explicitly enable automatic investigation.
The CI/CD specialist identifies test, build, Docker build, and deployment
failure patterns, then hands off to the shared RCA and validator path.

## Human Governance and Evaluation

Reviewers can approve, reject, or modify an RCA and include notes. Review
actions and modified snapshots are stored separately from generated reports,
preserving the generated version for comparison.

The project exposes several evaluation layers:

- **Review intelligence:** field-level generated-versus-reviewed changes,
  action rates, and correction trends.
- **Evaluation dataset:** searchable, filterable, paginated review samples
  with JSON, JSONL, and CSV export.
- **Ground-truth evaluation:** field accuracy and recommendation acceptance
  comparisons using approved or modified review outcomes.
- **Real incident corpus:** separately managed expected root cause, severity,
  impact, and consequence labels, linked optionally to persisted reports.
- **Dashboard:** persisted RCA, validation, review, LangGraph, and integration
  aggregates.

These are read-side evaluation capabilities. They do not feed corrections
back into generation. The real-corpus evaluation protocol and representative
corpus results are not yet certified.

## Engineering Outcomes

The project demonstrates end-to-end integration of typed API boundaries,
application services, PostgreSQL persistence, vector retrieval, local model
inference, validation, review workflows, evaluation read models, and external
event ingestion. The current repository test suite reports **332 passed and
1 skipped**; the skipped live end-to-end test requires local PostgreSQL,
ChromaDB, and Ollama. This is a code-level validation result, not a measure of
RCA accuracy, production availability, or real-world incident impact.

## Lessons and Tradeoffs

- **Grounding is a pipeline property.** A prompt asking for citations is not
  enough; source ownership, citation resolution, claim support, and audit
  persistence need explicit checks.
- **Keep the system of record distinct from the search index.** PostgreSQL
  preserves source and report records; ChromaDB serves retrieval.
- **Determinism is useful at control boundaries.** Deterministic routing,
  bounded retries, and structured validation make behavior easier to test and
  explain.
- **Human feedback is not automatically truth.** Approvals and modifications
  are useful evaluation signals, but rejected records without a correction do
  not provide field-level ground truth.
- **Prototype scope matters.** A traceable graph and useful dashboard do not
  establish production-grade security, latency, or incident accuracy.

## Portfolio Impact

AI SRE Copilot is a flagship portfolio example because it demonstrates more
than a model call: it connects retrieval, controlled generation, validation,
human governance, evaluation, and event-driven ingestion into a cohesive
system. It also makes its limitations visible. The strongest follow-up work
is a curated and reviewed incident corpus, retrieval and RCA quality
measurement, live migration/integration validation, and operational controls
for production deployment.

## Further Reading

- [System Design](System_Design.md)
- [Architecture Summary](Architecture_Summary.md)
- [Key Engineering Decisions](Key_Engineering_Decisions.md)
- [v2.0.0 Release Notes](GitHub_v2.0.0_Release_Notes.md)
- [Technical Blog Draft](Technical_Blog_Draft.md)
- [Interview Preparation Guide](Interview_Preparation_Guide.md)
