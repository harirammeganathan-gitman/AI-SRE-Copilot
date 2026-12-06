# Architecture Diagrams

These diagrams distinguish the existing Standard RCA workflow from the
opt-in LangGraph workflow, which is now selectable in the Streamlit
Investigation page and remains available through its API endpoint.

## System Architecture

```mermaid
flowchart LR
    USER[Reviewer / SRE] --> UI[Streamlit UI]
    UI --> API[FastAPI]
    API --> RCA_ROUTE[Existing incident RCA route]
    RCA_ROUTE --> RCA_ENGINE[Existing RCA Engine]

    USER --> AGENTIC_ROUTE[POST /api/v1/investigate-agentic]
    AGENTIC_ROUTE --> GRAPH[LangGraph StateGraph]
    GRAPH --> SHARED[Shared RCA Engine stages]
    RCA_ENGINE --> RAG[RAG retrieval]
    SHARED --> RAG

    INGEST[Log upload and ingestion] --> PG[(PostgreSQL)]
    INGEST --> EMBED[Ollama embeddings]
    EMBED --> CHROMA[(ChromaDB vector index)]
    RAG --> CHROMA
    RAG --> PG
    RCA_ENGINE --> PG
    SHARED --> PG
```

PostgreSQL is the source of truth for incidents, documents, chunks, reports,
and report validation audit. ChromaDB is the vector retrieval index. Ollama
provides embeddings and the existing RCA generation model. The graph reuses
these components rather than creating replacements.

## Agent Flow

```mermaid
flowchart TD
    START([Start]) --> SUP[Supervisor initializes and routes]
    SUP --> RET[Retriever: incident-scoped RAG search]
    RET --> SUP
    SUP --> ANALYZER[Analyzer: root-cause and canonical classifiers]
    ANALYZER --> SUP
    SUP --> RCA[RCA Agent: shared structured RCA generation]
    RCA --> SUP
    SUP --> VALIDATOR[Validator: existing RCA validator]
    VALIDATOR -->|accepted| SUP
    VALIDATOR -->|rejected, retries remain| SUP
    SUP -->|retry| RCA
    SUP -->|attempts exhausted| FALLBACK[Existing degraded fallback]
    FALLBACK --> SUP
    SUP -->|accepted report| FINALIZE[Persist report and validation audit]
    FINALIZE --> END([End; return RCA, trace, validation result])
```

Only the RCA generation stage invokes the chat model. Supervisor routing,
retrieval, classification, and validation are application logic; “agents”
denotes bounded graph nodes, not independent autonomous LLMs.

## Integration Boundary

```mermaid
sequenceDiagram
    actor Reviewer
    participant API as FastAPI agentic route
    participant Graph as LangGraph
    participant RAG as Existing RAG service
    participant Engine as Shared RCA generation stages
    participant Validator as Existing RCA validator
    participant DB as PostgreSQL
    participant Vector as ChromaDB

    Reviewer->>API: incident_id and question
    API->>Graph: ainvoke(InvestigationState)
    Graph->>RAG: retrieve incident-scoped evidence
    RAG->>Vector: query vector index
    RAG->>DB: resolve authoritative source records
    RAG-->>Graph: evidence and context
    Graph->>Engine: classify and generate draft
    Engine-->>Graph: structured RCA draft
    Graph->>Validator: validate against retrieved evidence
    Validator-->>Graph: support or rejection
    Graph->>DB: persist accepted report and existing audit
    Graph-->>API: RCA, agent_trace, validation_result
    API-->>Reviewer: JSON response
```
