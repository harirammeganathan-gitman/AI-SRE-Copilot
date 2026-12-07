# Architecture Diagrams

These diagrams distinguish the existing Standard RCA workflow from the
opt-in LangGraph workflow, which is now selectable in the Streamlit
Investigation page and remains available through its API endpoint.

## System Architecture

```mermaid
flowchart LR
    USER[Reviewer / SRE] --> UI[Streamlit UI]
    UI --> API[FastAPI]
    GITHUB[GitHub Actions] -->|workflow_run / workflow_job| GH_API[Signed webhook]
    GH_API --> GH_SERVICE[GitHub integration service]
    UI -->|manual import / investigate| GH_SERVICE
    GH_SERVICE --> INCIDENT_SERVICE[Existing incident service]
    INCIDENT_SERVICE --> PG[(PostgreSQL)]
    GH_SERVICE --> LOG_INGEST[Existing log ingestion]
    LOG_INGEST --> PG
    LOG_INGEST --> EMBED[Ollama embeddings]
    EMBED --> CHROMA[(ChromaDB)]
    GH_SERVICE --> GRAPH
    GH_SERVICE --> GH_TABLES[(github_workflow_runs / github_workflow_failures)]
    GH_TABLES --> PG
    API --> RCA_ROUTE[Existing incident RCA route]
    RCA_ROUTE --> RCA_ENGINE[Existing RCA Engine]

    USER --> AGENTIC_ROUTE[POST /api/v1/investigate-agentic]
    AGENTIC_ROUTE --> GRAPH[LangGraph StateGraph]
    GRAPH --> SHARED[Shared RCA Engine stages]
    UI --> REVIEW_API[POST /api/v1/review-rca]
    REVIEW_API --> REVIEW_SERVICE[Review service]
    REVIEW_SERVICE --> REVIEW_STORE[(incident_review_feedback)]
    REVIEW_SERVICE --> REPORT_STORE[(rca_reports lookup)]
    UI --> EVAL_UI[Evaluation Dashboard]
    EVAL_UI --> EVAL_API[GET /api/v1/dashboard/evaluation]
    EVAL_API --> EVAL_SERVICE[Evaluation aggregation service]
    EVAL_SERVICE --> PG
    GRAPH --> TRACE_STORE[(agentic_investigation_traces)]
    TRACE_STORE --> PG
    EVAL_API --> REVIEW_ANALYTICS[Review Intelligence]
    REVIEW_ANALYTICS --> REVIEW_STORE
    REVIEW_ANALYTICS --> RCA_REPORTS[(rca_reports)]
    REVIEW_ANALYTICS --> DATASET[Paginated feedback dataset]
    UI --> CORPUS_UI[Incident Corpus page]
    CORPUS_UI --> CORPUS_API[Corpus CRUD / import / metrics API]
    EVAL_UI --> CORPUS_API
    CORPUS_API --> CORPUS_SERVICE[Corpus management and evaluation service]
    CORPUS_SERVICE --> CORPUS[(real_incident_corpus)]
    CORPUS_SERVICE --> REPORT_STORE
    CORPUS_SERVICE --> REVIEW_STORE
    RCA_ENGINE --> RAG[RAG retrieval]
    SHARED --> RAG

    INGEST[Log upload and ingestion] --> PG[(PostgreSQL)]
    INGEST --> EMBED[Ollama embeddings]
    EMBED --> CHROMA[(ChromaDB vector index)]
    RAG --> CHROMA
    RAG --> PG
    RCA_ENGINE --> PG
    SHARED --> PG
    REVIEW_STORE --> PG
    REPORT_STORE --> PG
    CORPUS --> PG
```

PostgreSQL is the source of truth for incidents, documents, chunks, reports,
report validation audit, and human review feedback. ChromaDB is the vector
retrieval index. Ollama
provides embeddings and the existing RCA generation model. The graph reuses
these components rather than creating replacements.

## Agent Flow

```mermaid
flowchart TD
    START([Start]) --> SUP[Supervisor]
    SUP --> RET[Retriever: incident-scoped RAG search]
    RET --> SUP
    SUP -->|matched DNS evidence| DNS[DNS Agent]
    SUP -->|matched storage evidence| STORAGE[Storage Agent]
    SUP -->|matched memory evidence| MEMORY[Memory Agent]
    SUP -->|matched Kubernetes evidence| K8S[Kubernetes Agent]
    SUP -->|matched TLS or certificate evidence| SECURITY[Security Agent]
    SUP -->|matched connectivity evidence| NETWORK[Network Agent]
    SUP -->|matched test/build/deploy evidence| CICD[CI/CD Agent]
    SUP -->|no specialist match or all selected agents complete| RCA[RCA Agent: shared structured RCA generation]
    DNS --> SUP
    STORAGE --> SUP
    MEMORY --> SUP
    K8S --> SUP
    SECURITY --> SUP
    NETWORK --> SUP
    CICD --> SUP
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

The Supervisor evaluates retrieved excerpts and existing classifier results,
then sequentially routes to every matched specialist in a stable order.
Specialist findings retain source chunk IDs and do not replace RCA candidates.
Only the RCA generation stage invokes the chat model; “agents” denotes
bounded graph nodes, not independent autonomous LLMs.

## Human Review Flow

```mermaid
flowchart LR
    REPORT[Persisted RCA report] --> UI[Reviewer Actions]
    UI -->|Approve / Reject / Modify + notes| API[POST /api/v1/review-rca]
    API --> SERVICE[RCA Review Service]
    SERVICE --> LOOKUP[Load original report]
    SERVICE --> AUDIT[(incident_review_feedback)]
    AUDIT --> HISTORY[Review history]
    AUDIT --> METRICS[Approval / rejection / modification rates]
    REPORT -. remains immutable .-> REPORT
```

Modify creates a complete amended snapshot in the review record. It does not
replace or revalidate the generated RCA report.

## Real Incident Corpus Flow

```mermaid
flowchart LR
    USER[Corpus curator] --> UI[Incident Corpus page]
    UI -->|Create / update / browse / import| API[Corpus API]
    API --> SERVICE[Corpus service]
    SERVICE --> CORPUS[(real_incident_corpus)]
    CORPUS -->|Optional report_id| REPORT[(Immutable rca_reports)]
    REPORT --> REVIEW[(Latest incident_review_feedback)]
    SERVICE --> METRICS[Ground-truth accuracy and agreement]
    METRICS --> DASHBOARD[Evaluation Dashboard]
```

The corpus is a separate labelled evaluation context, not the operational
incident registry. Generated reports remain immutable. The evaluation read
model compares linked reports and the latest review snapshot with expected
labels; it does not feed those labels back into RCA generation or validation.

## GitHub Actions Incident Flow

```mermaid
sequenceDiagram
    actor GitHub as GitHub Actions
    participant Webhook as Signed webhook endpoint
    participant Integration as GitHub integration service
    participant ActionsAPI as GitHub Actions API
    participant Incident as Existing incident service
    participant Ingestion as Existing document ingestion
    participant Graph as Existing LangGraph investigation
    participant Store as PostgreSQL / ChromaDB

    GitHub->>Webhook: workflow_run or workflow_job (HMAC-SHA256)
    Webhook->>Webhook: Verify signature and normalize failure event
    Webhook->>Integration: Repository, run, job, step, failure metadata
    opt AI_SRE_GITHUB_TOKEN is configured
        Integration->>ActionsAPI: Fetch failed jobs and bounded log archive
        ActionsAPI-->>Integration: Failed step and relevant log excerpt
    end
    Integration->>Incident: Create or retrieve deterministic P3 incident
    Incident-->>Integration: Incident ID
    Integration->>Ingestion: Persist and index sanitized failure evidence
    Ingestion->>Store: PostgreSQL records and ChromaDB vectors
    opt Auto-investigation enabled or manually requested
        Integration->>Graph: Investigate incident with workflow context
        Graph-->>Integration: Validated RCA, agent trace, report ID
    end
    Integration-->>Webhook: Run, incident, and investigation status
```

Each run is idempotently linked to one incident. Automatic investigation is
disabled by default; the Streamlit GitHub Integrations page can trigger it
manually. Review outcomes are joined from the existing human-review records
for integration evaluation.

## Integration Boundary

```mermaid
sequenceDiagram
    actor Reviewer
    participant API as FastAPI agentic route
    participant Graph as LangGraph
    participant RAG as Existing RAG service
    participant Supervisor
    participant Specialist as Selected specialist nodes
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
    Graph->>Supervisor: classify patterns and select specialists
    loop Each selected specialist
        Supervisor->>Specialist: route matching source evidence
        Specialist-->>Supervisor: findings with source chunk IDs
    end
    Graph->>Engine: generate draft using existing RCA path
    Engine-->>Graph: structured RCA draft
    Graph->>Validator: validate against retrieved evidence
    Validator-->>Graph: support or rejection
    Graph->>DB: persist accepted report and existing audit
    Graph-->>API: RCA, trace, validation, routing, findings, participants, summary
    API-->>Reviewer: JSON response
```
