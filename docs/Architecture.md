# AI SRE Copilot Architecture

## High-Level System Architecture

```mermaid
flowchart TD
    USER[User / SRE responder] --> UI[Streamlit application]
    UI --> API[FastAPI REST API]
    API --> APP[Application services]
    APP --> RAG[RAG engine]
    RAG --> CLASSIFIER[Root-cause and canonical evidence classifiers]
    CLASSIFIER --> LLM[Ollama - Llama 3.1]
    LLM --> VALIDATOR[RCA validator]
    VALIDATOR --> AUDIT[Validation audit]
    AUDIT --> PG[(PostgreSQL)]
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
validation, persistence, and report history. This layer owns the workflow
without making the domain depend on Streamlit, FastAPI, or database libraries.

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
records, chunks, versioned RCA reports, and validation audit information.
Reports and audit data are stored so they can be retrieved for later review.

### ChromaDB

ChromaDB stores vector representations and metadata used to find relevant
chunks. It is a retrieval index, not the authoritative incident or report
store; PostgreSQL retains the durable source records.

### Ollama Embeddings

The embedding model converts chunks and retrieval queries into vectors.
Embeddings are indexed in ChromaDB and used as one part of evidence retrieval.

## Data and Trust Boundaries

- Uploaded logs and model output are untrusted inputs.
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
