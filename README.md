# AI SRE Copilot

## Enterprise AI-Powered Incident Investigation and Root Cause Analysis Platform

**Release:** `v1.1.0-rc.1` - **Release Candidate**

AI SRE Copilot is a portfolio-grade platform for turning operational logs into searchable, source-grounded incident investigations. It combines conventional backend engineering and persistence with local LLM inference, vector retrieval, explicit validation, and an operator-facing dashboard.

> **Release-candidate notice:** This is a portfolio project and is not production-certified. RCA results are advisory and require human review before operational action. Real-corpus evaluation is pending; do not interpret this release candidate as a production-readiness claim.

## Current Status

| Area | Status |
|---|---|
| Architecture | Validated |
| RCA Engine | Validated |
| Benchmark Harness | Implemented |
| Validation Layer | Implemented |
| Audit Trail | Implemented |
| LangGraph Workflow | Implemented opt-in prototype |
| Release Status | Pre-Release Candidate |
| Production Status | Not Production Ready |
| Real-Corpus Evaluation | Pending |

## What This Project Demonstrates

- **Software Engineering:** typed service boundaries, API design, persistence, and maintainable application structure.
- **FastAPI:** versioned endpoints, request validation, dependency wiring, and health checks.
- **Streamlit:** operator-facing incident investigation and report review.
- **PostgreSQL:** durable incident, document, report, and audit persistence.
- **ChromaDB:** vector indexing for incident-scoped retrieval.
- **RAG Engineering:** chunking, embeddings, retrieval, reranking, and source attribution.
- **LLM Engineering:** structured local model output, bounded retries, and conservative fallback behavior.
- **Knowledge Engineering:** operational pattern classification and canonical evidence mappings.
- **AI Reliability Engineering:** evidence checks, explicit uncertainty, consistency validation, and auditability.
- **Evaluation Harness Engineering:** deterministic scenario regressions and documented evaluation gaps.
- **SRE Domain Modeling:** root cause, symptom, impact, consequence, severity, and incident evidence.
- **LLMOps:** local Ollama model integration and observable model-validation outcomes; production model operations remain future work.

For detailed design and release documentation, see [Architecture](docs/Architecture.md), [RCA Engine](docs/RCA_Engine.md), [RCA Benchmark](docs/RCA_Benchmark.md), [Known Limitations](docs/Known_Limitations.md), [Roadmap](docs/Roadmap.md), and the [v1.2.0 LangGraph design](docs/LangGraph_Investigation_Design.md). Reviewer materials: [walkthrough](docs/Reviewer_Walkthrough.md), [demo dataset](docs/Demo_Dataset.md), [agentic investigation demo](docs/Agentic_Investigation_Demo.md), [architecture diagrams](docs/Architecture_Diagrams.md), [demo script](docs/Demo_Script.md), [capabilities](docs/Capabilities.md), [reviewer summary](docs/Reviewer_Summary.md), [screenshot checklist](docs/Screenshot_Checklist.md), and [submission summary](docs/Submission_Summary.md).

## Why This Project Is Different

| Area | Typical general-purpose chatbot pattern | AI SRE Copilot |
|---|---|---|
| **RAG** | May answer from a conversation or broad knowledge context. | Retrieves evidence scoped to an incident and carries source metadata into the RCA. |
| **Validation** | Often returns generated text without a domain validation pass. | Applies structured-output, citation, evidence, and consistency validation with bounded retries and conservative fallback. |
| **Audit Trail** | Conversation history primarily records messages. | Persists RCA validation attempts, failed rules, rejection reasons, and support details for report review. |
| **Benchmark Harness** | Qualitative examples may be used for demonstrations. | Includes deterministic scenario regressions, while explicitly separating fixture results from unmeasured real-corpus accuracy. |
| **LangGraph** | Conversation turns are the primary interaction model. | An opt-in `StateGraph` coordinates bounded retrieval, analysis, RCA, and validation handoffs and returns a human-readable trace. |

This comparison describes this project's implementation, not every chatbot.
AI SRE Copilot is still a portfolio prototype: validation and retrieval reduce
some risks but do not guarantee correctness or production readiness.

---

## 1. Project Overview

Production incidents rarely arrive with a single, complete explanation. Useful signals are scattered across application logs, deployment events, infrastructure metrics, runbooks, and service ownership boundaries. Engineers must correlate that evidence under time pressure while avoiding assumptions that can lead to ineffective or risky remediation.

AI SRE Copilot streamlines the investigation loop:

1. Associate an incident with relevant operational logs.
2. Index the source material for semantic retrieval.
3. Ask an incident-specific question in natural language.
4. Generate a structured RCA grounded in retrieved sources.
5. Validate evidence, citations, consistency, and report quality.
6. Persist the report and its validation audit for review.

The goal is not to replace an experienced responder. It is to reduce repetitive evidence gathering, make cited context easier to inspect, and provide a consistent starting point for investigation.

**Designed for**

- SRE engineers
- DevOps engineers
- Platform and cloud engineers
- Operations and incident-management teams

---

## 2. Architecture Overview

### Component diagram

```mermaid
flowchart LR
    U[User / Responder] --> UI[Streamlit UI]
    UI --> API[FastAPI REST API]
    API --> APP[Application Services]
    APP --> RAG[RAG Retrieval and Reranking]
    RAG --> CH[(ChromaDB Vector Index)]
    RAG --> PG[(PostgreSQL Source of Truth)]
    APP --> CLASS[Root-Cause Pattern Classifier]
    APP --> LLM[Ollama Chat Model<br/>Llama 3.1]
    APP --> VALID[Schema, Evidence, Citation<br/>and Consistency Validation]
    VALID -->|accepted report and audit| PG
    API --> INGEST[Log Ingestion and Chunking]
    INGEST --> PG
    INGEST --> EMBED[Ollama Embeddings<br/>nomic-embed-text]
    EMBED --> CH
```

PostgreSQL and ChromaDB have distinct roles rather than forming a sequential pipeline: PostgreSQL is authoritative for incidents, documents, chunks, and reports; ChromaDB is the vector index used to find relevant chunks.

### Data flow diagram

```mermaid
flowchart TD
    LOG[Log file] --> UPLOAD[Upload to FastAPI]
    UPLOAD --> CHECK[Validate type, size, encoding]
    CHECK --> CHUNK[Normalize and chunk content]
    CHUNK --> STORE[Persist document and chunks<br/>in PostgreSQL]
    CHUNK --> VECTOR[Generate embeddings<br/>with Ollama]
    VECTOR --> INDEX[Index vectors and metadata<br/>in ChromaDB]
    QUESTION[Incident question] --> RETRIEVE[Retrieve candidates]
    INDEX --> RETRIEVE
    RETRIEVE --> VERIFY[Verify source ownership<br/>and rerank evidence]
    STORE --> VERIFY
    VERIFY --> PROMPT[Build source-grounded prompt]
    PROMPT --> MODEL[Generate structured RCA]
    MODEL --> VALIDATE[Validate report]
    VALIDATE --> SAVE[Persist report and audit]
    SAVE --> DISPLAY[Display citations and findings]
```

### RCA workflow diagram

```mermaid
flowchart TD
    START[Incident question] --> SEARCH[Retrieve incident-scoped evidence]
    SEARCH --> HAS{Evidence found?}
    HAS -->|No| NOEVIDENCE[Return explicit low-confidence result]
    HAS -->|Yes| MATCH[Classify known operational patterns]
    MATCH --> BUILD[Build prompt with source catalog<br/>and candidate hypotheses]
    BUILD --> GENERATE[Call Ollama chat model]
    GENERATE --> PARSE[Parse structured response]
    PARSE --> ENRICH[Apply deterministic severity;<br/>use verified classifier guidance if unknown;<br/>generate supported action templates]
    ENRICH --> VALIDATE{Validation passes?}
    VALIDATE -->|Yes| PERSIST[Persist report and audit]
    VALIDATE -->|No, retries remain| CORRECT[Retry with validation feedback]
    CORRECT --> GENERATE
    VALIDATE -->|No, retries exhausted| FALLBACK[Persist explicitly degraded fallback<br/>with retry audit]
    NOEVIDENCE --> PERSIST
```

---

## 3. System Architecture

| Layer | Responsibility |
| --- | --- |
| **Frontend** | Streamlit dashboard, log upload, incident investigation, RCA history, and report review. |
| **Backend / API** | FastAPI endpoints, request validation, dependency wiring, health checks, and API response models. |
| **Application** | Use-case orchestration for ingestion, retrieval, RCA generation, retries, and report queries. |
| **Domain** | Incident, evidence, report, status, and repository contracts independent of the web framework. |
| **Persistence** | PostgreSQL repositories for durable records; ChromaDB adapter for vector search and indexing. |
| **AI** | Ollama-powered embeddings and chat generation, deterministic root-cause and severity classifiers, and canonical evidence pattern matching. |
| **Validation** | Schema, source citation, evidence category, verified canonical support, and consistency checks before persistence. |

The backend follows Clean Architecture-inspired boundaries with repository abstractions and dependency injection. LLM output is treated as untrusted input: generated claims are checked against retrieved evidence, and unsupported or invalid responses can be retried or returned as a marked degraded report.

### Architecture Validation

The RCA architecture has focused deterministic regression coverage for
classification, evidence validation, recommendation generation, and fallback
behavior. The focused run completed with **125 passed, 0 failed**. This
validates tested code paths, not production quality. The complete backend test
run completed with **233 passed** and one opt-in live end-to-end test skipped;
that test requires PostgreSQL, ChromaDB, and Ollama. Real-corpus RCA quality,
retrieval accuracy, and latency are not yet certified. See the
[RCA benchmark and release-readiness report](docs/RCA_Benchmark.md).

---

## 4. Implemented Features

| Capability | Status | Notes |
| --- | :---: | --- |
| Incident creation and listing | ✅ | Incident UUIDs scope document ingestion and RCA retrieval; the UI validates create requests against the API schema and shows field-specific errors before sending. |
| Log upload | ✅ | Supports UTF-8 `.log`, `.txt`, and `.md` files with upload limits. |
| Document processing and chunking | ✅ | Normalized content, deterministic chunk IDs, line metadata, and overlap. |
| PostgreSQL persistence | ✅ | Incidents, documents, chunks, reports, and validation audit. |
| Embedding generation | ✅ | Ollama with configurable `nomic-embed-text` default. |
| ChromaDB vector storage | ✅ | Incident-aware vector metadata and idempotent upserts. |
| Semantic search and RAG | ✅ | Candidate retrieval, lightweight reranking, source catalog, and context assembly. |
| Llama 3.1 integration | ✅ | Configurable Ollama chat model; default is `llama3.1`. |
| RCA generation | ✅ | Structured output with bounded retries and a deterministic fallback path. |
| Citation-based evidence | ✅ | Claims cite retrieved source IDs and exact source quotes; verified canonical root-cause, impact, and consequence claims may be phrased differently from their supporting quote. |
| Root-cause pattern library | ✅ | Operational hypotheses include database, storage, memory, network, deployment, Kubernetes, security, and resource-saturation patterns. |
| RCA validation | ✅ | Schema, strict citation, category-specific evidence, verified canonical support, recommendation, severity, preventive-action, and consistency checks. |
| Severity classification | ✅ | Deterministic severity takes precedence; when it is unknown, a verified classifier-backed root-cause candidate may supply severity guidance. |
| Recommendations and preventive actions | ✅ | Generated as advisory actions and grounded in supported patterns. |
| RCA persistence and history | ✅ | Versioned reports with a cursor-paginated history API. |
| LangGraph investigation | ✅ | Selectable from the Streamlit Investigation Mode control; calls `POST /api/v1/investigate-agentic` and displays the returned trace and investigation details. |
| Streamlit dashboard | ✅ | Dependency status, incident investigation, uploads, and report browsing. |
| Validation audit trail | ✅ | Stores retry outputs, failed rules, categories, rejection reasons, and support details including support type, source quote, source ID, and validated claim. |

**Operational guardrail:** The system does not execute remediation actions. Recommendations and preventive actions are suggestions for a responder to assess.

---

## 5. RCA Engine Architecture

```text
Operational logs
      ↓
Preprocessing and chunking
      ↓
Embedding generation and vector indexing
      ↓
Incident-scoped retrieval and reranking
      ↓
Root-cause pattern classification
      ↓
LLM structured RCA generation
      ↓
RCA validation and bounded retries
      ↓
PostgreSQL report and audit persistence
```

The root-cause and canonical-evidence classifiers supply candidate hypotheses or outcomes with source-grounded matching quotes. These are not proof on their own: canonical support is accepted only when the candidate and source quote are verified against retrieved evidence and the cited source IDs match. Citation validation remains strict.

### RCA terminology

- **Root cause:** The underlying mechanism supported by evidence.
- **Symptom:** An observed signal, such as a timeout or failed image pull.
- **Impact:** The effect on a service, user, or production workload.
- **Consequence:** A downstream outcome, such as failed requests.

### Validation principles

- Require valid structured output and known source IDs.
- Require cited source IDs and exact source quotes for citations. For root causes, impacts, and consequences, accept exact quotes, existing lexical overlap, or verified canonical classifier mappings.
- Distinguish causes from symptoms, impact, and consequences.
- Reject unsupported root-cause summaries and contradictory confidence.
- Keep deterministic severity authoritative; use severity guidance from a verified root-cause candidate only when deterministic severity is unknown.
- Keep symptoms, recommendations, and preventive actions subject to their existing strict evidence checks.
- Record each validated claim's support type (`exact_quote`, `lexical_overlap`, `canonical_root_cause`, `canonical_impact`, or `canonical_consequence`) with its source quote, source ID, and validated claim.
- Retry invalid generations a bounded number of times and preserve failure analysis.
- If no valid report is produced, mark the fallback as degraded and retain its audit.

**Evaluation limitation:** Canonical support handles verified classifier-backed patterns, but benchmark results are deterministic and mocked regressions; real-corpus evaluation is still pending. Citation, source ownership, and unsupported-claim safeguards remain enforced.

---

## 6. RAG Architecture

```mermaid
flowchart LR
    DOC[Document upload] --> PRE[Preprocessing and normalization]
    PRE --> CHUNK[Chunking with source metadata]
    CHUNK --> EMB[Ollama embedding generation]
    EMB --> VDB[(ChromaDB)]
    QUESTION[Incident question] --> QEMB[Query embedding]
    QEMB --> SEARCH[Vector candidate search]
    VDB --> SEARCH
    SEARCH --> RERANK[Lexical and vector reranking]
    PG[(PostgreSQL)] --> VERIFY[Verify incident ownership<br/>and load source text]
    RERANK --> VERIFY
    VERIFY --> CONTEXT[Source catalog and context builder]
    CONTEXT --> LLM[Ollama chat model]
    LLM --> RCA[Structured RCA response]
```

The retrieval path requests a configurable number of vector candidates (default 15), reranks them using vector similarity and lexical overlap, and returns a smaller evidence set (default 5). Source filenames, chunk IDs, and line ranges are carried forward for citation and inspection. PostgreSQL remains authoritative for document ownership and chunk text.

---

## 7. Database Design

### Core tables

| Table | Purpose |
| --- | --- |
| `incidents` | Incident registry, identifying metadata, and status. |
| `documents` | Uploaded source documents, processing state, and incident association. |
| `document_chunks` | Chunk text and source metadata, associated with a parent document. |
| `rca_reports` | Versioned RCA result, evidence, severity, actions, and report-level validation audit. |
| `rca_validation_audit` | Per-attempt original model output, validation category, failed rule, and rejection reason. |

### Entity relationships

```mermaid
erDiagram
    INCIDENTS ||--o{ DOCUMENTS : owns
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : contains
    INCIDENTS ||--o{ RCA_REPORTS : has
    RCA_REPORTS ||--o{ RCA_VALIDATION_AUDIT : records

    INCIDENTS {
        uuid incident_id PK
        string incident_number UK
        string title
        string severity
        string status
    }
    DOCUMENTS {
        uuid document_id PK
        uuid incident_id FK
        string title
        string status
        string content_hash
    }
    DOCUMENT_CHUNKS {
        uuid chunk_id PK
        uuid document_id FK
        text content
        int start_line
        int end_line
    }
    RCA_REPORTS {
        uuid report_id PK
        uuid incident_id FK
        int version
        text root_cause
        float confidence
        boolean degraded
    }
    RCA_VALIDATION_AUDIT {
        bigint audit_id PK
        uuid report_id FK
        int attempt_number
        string validation_category
        string failed_rule
        text rejection_reason
    }
```

Database migrations are maintained in [`database/postgres/migrations`](database/postgres/migrations). Apply them in numerical order before starting the API; the Windows startup script does not apply migrations automatically.

---

## 8. Technology Stack

| Area | Technologies |
| --- | --- |
| Software engineering | Python 3.11+, Pydantic, pytest, Ruff, mypy |
| API and application | FastAPI, Uvicorn |
| User interface | Streamlit |
| Relational database | PostgreSQL, asyncpg |
| Vector database | ChromaDB |
| LLM runtime | Ollama, Llama 3.1 |
| Embeddings | Ollama `nomic-embed-text` |
| Architecture | Clean Architecture-inspired layers, repository pattern, dependency injection, SOLID principles |
| AI engineering | RAG, structured generation, evidence grounding, retries, validation and auditability |
| DevOps / SRE | Health and readiness checks, local service orchestration, incident-scoped retrieval |

LangGraph orchestration is available as an opt-in v1.2.0 prototype through the Streamlit Investigation Mode selector and the separate API route. MLflow integration and Prometheus/Grafana operational metrics remain future work.

---

## 9. Project Structure

```text
AI_SRE_Copilot/
├── backend/
│   ├── app/
│   │   ├── application/       # Use cases, prompts, services, DTOs
│   │   ├── core/              # Settings, logging, shared runtime setup
│   │   ├── domain/            # Entities, value objects, repository contracts
│   │   ├── infrastructure/    # PostgreSQL, ChromaDB, Ollama adapters
│   │   └── interfaces/        # FastAPI routes and request/response schemas
│   └── tests/                 # Backend unit and integration tests
├── frontend/
│   ├── app.py                 # Streamlit entry point
│   ├── pages/                 # Dashboard, uploads, investigation, reports
│   ├── ui.py                  # Shared Streamlit presentation helpers
│   ├── api_client.py          # FastAPI client
│   └── tests/                 # Frontend tests
├── database/
│   └── postgres/migrations/   # Ordered PostgreSQL schema migrations
├── rag/                       # RAG components and related tests
├── agents/                    # Agent-related scaffolding and experiments
├── docs/                      # Architecture, API, operations, and runbooks
├── config/                    # Environment-specific configuration
├── datasets/                  # Dataset organization and samples
├── ml_models/                 # Model workflow scaffolding and experiments
├── monitoring/                # Monitoring and dashboard configuration
├── docker/                    # Development and production container assets
├── k8s/                       # Kubernetes manifests and overlays
├── jenkins/                   # Jenkins pipeline and shared-library assets
├── scripts/                   # Developer and operational scripts
├── .env.example               # Safe configuration template
├── pyproject.toml             # Python package and tooling configuration
├── start-ai-sre-copilot.bat   # Windows local startup helper
└── README.md
```

The presence of scaffolding directories does not imply that every deployment, MLOps, or agentic workflow is fully integrated.

---

## 10. End-to-End Workflow

```text
Create incident
      ↓
Upload logs
      ↓
Validate, normalize, and store documents
      ↓
Chunk content and create embeddings
      ↓
Index vectors in ChromaDB
      ↓
Ask an incident-specific question
      ↓
Retrieve and rerank source evidence
      ↓
Classify candidate operational patterns
      ↓
Generate an evidence-grounded RCA
      ↓
Validate citations, claims, and consistency
      ↓
Persist report and validation audit
      ↓
Review findings and sources in Streamlit
```

The graph workflow is an additional opt-in API path:
`POST /api/v1/investigate-agentic` → Supervisor → Retriever → Analyzer → RCA
→ Validator → report finalization. It reuses the same RCA generation and
validation components; see [Architecture Diagrams](docs/Architecture_Diagrams.md).

---

## 11. RCA Benchmarking

### Benchmark Results

The ten-scenario deterministic regression review reports **6 PASS, 4 PARTIAL
PASS, 0 FAIL** on fixtures. No scenario has an end-to-end real-corpus accuracy
result. Root-cause, severity, recommendation, retrieval, and latency metrics
are not measured; see the [scenario matrix and validation report](docs/RCA_Benchmark.md).

The benchmark suite is intended to evaluate retrieval and RCA quality, not just
whether the model returns valid JSON. Record expected cause, citation quality,
validation outcome, confidence, latency, and fallback behavior for each
scenario. The [RCA benchmark report](docs/RCA_Benchmark.md) is the authoritative
scenario matrix and result summary; its regression results are not a production
quality claim.

### Fixture Benchmark Results

| Scenario | Fixture status | Real-corpus evaluation |
| --- | --- | --- |
| Database Pool Exhaustion | PASS | PENDING |
| DNS Failure | PASS | PENDING |
| Docker Image Pull Failure | PASS | PENDING |
| Disk Full | PASS | PENDING |
| OOM Failure | PASS | PENDING |
| Insufficient Evidence | PASS | PENDING |
| CPU Saturation | PARTIAL PASS | PENDING |
| Certificate Expired | PARTIAL PASS | PENDING |
| CrashLoopBackOff | PARTIAL PASS | PENDING |
| Production Outage | PARTIAL PASS | PENDING |

Results reflect fixture-based benchmark scenarios and are not real-world
accuracy measurements. See the [RCA Benchmark report](docs/RCA_Benchmark.md)
for scenario notes and outstanding evaluation gaps.

---

## Demo Dataset

The repository includes four synthetic log samples in [`datasets/samples/`](datasets/samples/).
Use a separate disposable incident for each file so retrieval remains scoped
to one scenario. The [Demo Dataset guide](docs/Demo_Dataset.md) provides
recommended questions and explains which demonstrations and screenshots each
sample supports.

| Scenario | Sample log | Supports |
|---|---|---|
| DNS Failure | [dns_failure.log](datasets/samples/dns_failure.log) | Reviewer walkthrough, demo script, and the available Agentic Investigation, Agent Trace, and Investigation Details screenshots. |
| Disk Full | [disk_full.log](datasets/samples/disk_full.log) | Disk Full benchmark scenario and a Standard RCA demonstration. |
| Docker Image Pull Failure | [docker_image_pull_failure.log](datasets/samples/docker_image_pull_failure.log) | Docker Image Pull Failure benchmark scenario and a Standard RCA demonstration. |
| OOM Failure | [oom_failure.log](datasets/samples/oom_failure.log) | OOM Failure benchmark scenario and a Standard RCA demonstration. |

These are synthetic reviewer inputs, not real incident data or an accuracy
benchmark.

---

## 12. Screenshots

The repository includes the complete 15-image reviewer set. The DNS
investigation uses synthetic data. See the
[screenshot checklist](docs/Screenshot_Checklist.md) for capture guidance and
the [coverage report](docs/Screenshot_Coverage_Report.md) for status and
quality notes.

### Screenshot Inventory

| # | View | Screenshot | Contents |
| ---: | --- | --- | --- |
| 1 | Dashboard | [01-dashboard.png](docs/screenshots/01-dashboard.png) | Platform health and dependency status. |
| 2 | Incident Creation | [02-incident-creation.png](docs/screenshots/02-incident-creation.png) | Synthetic incident form. |
| 3 | Incident Selector | [03-incident-selector.png](docs/screenshots/03-incident-selector.png) | Selected synthetic incident and upload controls. |
| 4 | Log Upload | [04-log-upload.png](docs/screenshots/04-log-upload.png) | `dns_failure.log` selected in the upload form before submission. |
| 5 | Investigation Page | [05-investigation-page.png](docs/screenshots/05-investigation-page.png) | Question and Standard/Agentic mode selector. |
| 6 | Standard RCA | [06-standard-rca.png](docs/screenshots/06-standard-rca.png) | Assessment, findings, and cited DNS evidence. |
| 7 | Agentic Investigation | [07-agentic-investigation.png](docs/screenshots/07-agentic-investigation.png) | Completed Agentic RCA with assessment and findings. |
| 8 | Agent Trace | [08-agent-trace.png](docs/screenshots/08-agent-trace.png) | Supervisor, Retriever, Analyzer, RCA, and Validator steps. |
| 9 | Investigation Details | [09-investigation-details.png](docs/screenshots/09-investigation-details.png) | Severity, validation, retrieved chunk count, patterns, and supported claims. |
| 10 | RCA Report | [10-rca-report.png](docs/screenshots/10-rca-report.png) | Rendered view from persisted report v1 data: assessment, citations, and recommendations. |
| 11 | Validation Audit | [11-validation-audit.png](docs/screenshots/11-validation-audit.png) | Visual summary from the persisted `validation_audit`; the UI exports audit details as JSON. |
| 12 | Benchmark Results | [12-benchmark-report.png](docs/screenshots/12-benchmark-report.png) | Ten fixture scenarios and the real-corpus evaluation caveat. |
| 13 | Architecture Diagram | [13-architecture-diagram.png](docs/screenshots/13-architecture-diagram.png) | System architecture rendered from the architecture documentation. |
| 14 | LangGraph Workflow | [14-langgraph-workflow.png](docs/screenshots/14-langgraph-workflow.png) | Supervisor-coordinated graph and bounded validation/fallback paths. |
| 15 | Reviewer Demo Flow | [15-reviewer-demo-flow.png](docs/screenshots/15-reviewer-demo-flow.png) | Timed synthetic DNS walkthrough. |
| Legacy | Agentic Investigation | [06-agentic-investigation.png](docs/screenshots/06-agentic-investigation.png) | Older capture, superseded by `07-agentic-investigation.png`. |
| Legacy | Agent Trace | [07-agent-trace.png](docs/screenshots/07-agent-trace.png) | Older capture, superseded by `08-agent-trace.png`. |
| Legacy | Investigation Details | [08-investigation-details.png](docs/screenshots/08-investigation-details.png) | Older capture, superseded by `09-investigation-details.png`. |

Screenshots 10–15 are rendered report or documentation visuals, not live
application UI captures. Screenshot 04 shows the selected log before
submission; the live demo flow separately verifies successful ingestion.

---

## 13. Local Setup

### Prerequisites

- Windows with PowerShell (the quick-start scripts are Windows-specific), or equivalent manually configured services
- Python 3.11 or newer
- PostgreSQL 16
- Ollama
- ChromaDB

### 1. Create the Python environment

```powershell
git clone https://github.com/harirammeganathan-gitman/AI-SRE-Copilot.git
Set-Location AI-SRE-Copilot
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

### 2. Configure PostgreSQL

Provision a PostgreSQL database and dedicated user using your preferred local tooling. Keep connection details in local-only configuration; do not put credentials or configuration assignments in this README.

Apply migrations **001–006 in order**. With `psql` installed, the following commands prompt for the database password when needed:

```powershell
Get-ChildItem database\postgres\migrations\*.sql |
  Sort-Object Name |
  ForEach-Object {
    psql -h localhost -U ai_sre_copilot -d ai_sre_copilot -f $_.FullName
  }
```

The startup helper expects the PostgreSQL container to exist; it can start a stopped container but does not create the database or apply migrations.

### 3. Configure ChromaDB and Ollama

Configure the local database, Ollama, ChromaDB, model selection, retrieval limits, and RCA retry behavior using local-only settings. The repository provides a configuration template; keep its values and any credentials out of README files and source control.

Start the Ollama server in one terminal:

```powershell
ollama serve
```

In another terminal, download the configured models:

```powershell
ollama pull llama3.1
ollama pull nomic-embed-text
```

Start ChromaDB in another terminal if not using the project startup helper:

```powershell
.\.venv\Scripts\chroma.exe run --host 127.0.0.1 --port 8001 --path .\chroma_data
```

### 4. Run the application

For the local Windows setup, the helper starts available services and opens separate windows for logs:

```powershell
.\start-ai-sre-copilot.bat
```

The helper does not apply migrations. To start the API and UI manually in separate terminals:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend\app.py --server.port 8502
```

The Streamlit UI must be configured to reach the local API endpoint. Never commit local configuration files or real credentials; use a deployment secret manager outside local development.

### Useful endpoints

| Purpose | Endpoint |
| --- | --- |
| Liveness | `GET /health/live` |
| Readiness | `GET /health/ready` |
| Create/list incidents | `POST /api/v1/incidents`, `GET /api/v1/incidents` |
| Upload logs | `POST /api/v1/log-batches` |
| Search evidence | `POST /api/v1/rag/search` |
| Generate RCA | `POST /api/v1/incidents/{incident_id}/rca` |
| Agentic investigation prototype | `POST /api/v1/investigate-agentic` |
| Browse RCA history | `GET /api/v1/rca-reports` |

Incident creation follows the backend `IncidentCreateRequest` schema. The incident number must match `INC-` followed by uppercase letters or digits in hyphen-separated segments (for example, `INC-TEST-ET-123`) and be at most 50 characters. The title must be 1–300 characters; severity must be P1–P4; optional service and environment names are limited to 200 and 100 characters. If `detected_at` is supplied through the API, it must include a timezone. The Streamlit UI uppercases the incident number and validates the request locally, showing field-specific errors without sending invalid input to the API. The backend remains authoritative for API clients.

### Run tests and quality checks

```powershell
pytest
ruff check .
mypy backend
```

The live end-to-end integration test requires PostgreSQL, ChromaDB, and Ollama. See [`backend/tests/integration`](backend/tests/integration) for its opt-in instructions.

---

## 14. Project Status Notes

`v1.1.0-rc.1` is the public showcase pre-release candidate tag. It is not a
production certification or a claim of measured real-world RCA accuracy. The Python
package metadata remains `0.1.0` in `pyproject.toml`.

See the [v1.1.0-rc.1 release notes](docs/Release_Notes_v1.1.0_rc1.md) for a
GitHub release draft and the [benchmark report](docs/RCA_Benchmark.md) for
scenario-level evidence and pending evaluation work.

---

## 15. Future Roadmap

| Version | Planned work |
| --- | --- |
| **v1.1.0** | Benchmark expansion, a real-incident corpus, and accuracy metrics before stable release. |
| **v1.2.0** | Implemented opt-in LangGraph investigation prototype; broader evaluation and reviewer experience remain future work. |
| **v1.3.0** | Incident classification, severity prediction, and feedback loops. |

See the [detailed roadmap](docs/Roadmap.md). Implemented milestones are labeled;
future entries describe intentions, not delivery commitments.

---

## 16. Key Learnings and Engineering Concepts

- **Software engineering:** Modular design, typed boundaries, testability, linting, and maintainable documentation.
- **Backend engineering:** REST API design, request validation, async service integration, and health/readiness endpoints.
- **Database design:** Relational ownership, migrations, incident-scoped data, versioned reports, and auditable retries.
- **RAG:** Chunking, embeddings, vector retrieval, reranking, context construction, and source attribution.
- **LLM engineering:** Structured output, prompt constraints, bounded retries, and configurable local inference.
- **AI guardrails:** Treating retrieved content and model responses as untrusted; requiring evidence-grounded claims.
- **Validation systems:** Explicit failure categories, deterministic rules, quality scoring, and persisted rejection analysis.
- **DevOps and SRE:** Service orchestration, readiness checks, dependency health, and incident investigation workflows.
- **MLOps:** Evaluation and model lifecycle management are planned; MLflow is not yet integrated.
- **Agentic AI:** An opt-in LangGraph workflow demonstrates bounded handoffs and trace output; its nodes are not independent autonomous LLM agents.

---

## 17. License

This project is distributed under the **MIT License**. See [`LICENSE`](LICENSE) for the full text.
