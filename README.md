# AI SRE Copilot

### Intelligent Incident Response & Root Cause Analysis Platform

**Enterprise-grade AI-powered Incident Response and Root Cause Analysis Platform using FastAPI, Streamlit, PostgreSQL, ChromaDB, Ollama, Llama 3.1, and Retrieval-Augmented Generation (RAG).**

AI SRE Copilot is a portfolio-grade platform for turning operational logs into searchable, source-grounded incident investigations. It combines conventional backend engineering and persistence with local LLM inference, vector retrieval, explicit validation, and an operator-facing dashboard.

> **Important:** This is an actively evolving MVP, not a certified production incident-management service. RCA results are advisory, can be rejected by validation, and require human review before operational action. Production deployment requires security, availability, and operational hardening appropriate to the target environment.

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

LangGraph orchestration, MLflow integration, and Prometheus/Grafana operational metrics are roadmap items, not currently integrated platform capabilities.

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
│   ├── pages/                 # Dashboard and investigation pages
│   ├── src/                   # UI clients and shared frontend code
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

---

## 11. RCA Benchmarking

The benchmark suite is intended to evaluate evidence retrieval and RCA quality—not just whether the model returns valid JSON. Each scenario should record expected cause, source citation quality, validation outcome, confidence, latency, and fallback behavior. Do not treat the table below as a performance claim.

| Scenario | Expected failure class | Current benchmark status | Notes |
| --- | --- | --- | --- |
| Database pool exhaustion | Database failure | Deterministic outcome regression passes; end-to-end benchmark pending | Add retrieved production logs with explicit pool saturation evidence. |
| `CrashLoopBackOff` | Kubernetes/workload failure | Classifier-backed P2, impact, and restart-consequence regressions pass; end-to-end benchmark pending | Also recognizes exit code 1 and missing environment-variable signals; validate against retrieved incidents. |
| `ImagePullBackOff` | Image retrieval/deployment failure | Canonical outcome and classifier-backed P2 fallback regressions pass; end-to-end benchmark pending | Severity fallback is used only when deterministic classification is unknown and the cited root-cause candidate is verified against retrieved source text. |
| Canonical impact/consequence outcomes | Service availability, degradation, and downstream failures | Deterministic mapping tests pass; end-to-end quality benchmark pending | Classifier-derived outcomes record support type, exact signal quote, source ID, and validated claim. |
| OOM / `OOMKilled` | Memory failure | Deterministic outcome regression passes; end-to-end benchmark pending | Validate workload and impact citations against retrieved incidents. |
| DNS failure | Network failure | Deterministic outcome and classifier-backed P2 fallback regressions pass; end-to-end benchmark pending | Include resolver error and affected service evidence. |
| Disk full | Storage failure | Deterministic outcome and classifier-backed P2 fallback regressions pass; end-to-end benchmark pending | Include filesystem and transaction-log write-failure context. |
| Certificate expired | Security failure | Classifier-backed P2, secure-connection impact, and API regressions pass; end-to-end benchmark pending | Only explicit certificate-expiration evidence infers `Expired SSL Certificate`; handshake/validation failures alone do not. |
| CPU saturation | Resource saturation | Classifier-backed P2, degradation, and API regressions pass; end-to-end benchmark pending | CPU usage at 95%+, saturation, or throttling supports the cause; timeout/latency alone does not. |
| Production outage | Service-impact classification | Partial deterministic P1 and canonical business-impact benchmark passes; real-corpus benchmark pending | The classifier intentionally leaves the root cause undetermined without causal evidence. |

**v1.1.0 release recommendation: NO-GO for production release until these scenarios are evaluated against a fixed real-incident corpus, including citation quality, false-positive rates, and end-to-end latency.** Current results are deterministic and mocked regressions, not production quality certification.

### Benchmark result template

| Scenario | Expected root cause | Retrieval hit@k | Citation validity | Validator outcome | Confidence | End-to-end latency |
| --- | --- | ---: | --- | --- | ---: | ---: |
| Example scenario | Expected finding | TBD | TBD | TBD | TBD | TBD |

Use multiple runs and a fixed evidence corpus before publishing aggregate quality or latency claims.

---

## 12. Screenshots

Screenshots are placeholders until reviewed captures are added. Suggested location: `docs/screenshots/`.

| View | Screenshot |
| --- | --- |
| Dashboard | *Placeholder — add `dashboard.png`* |
| Upload Logs | *Placeholder — add `upload-logs.png`* |
| Incident Investigation | *Placeholder — add `incident-investigation.png`* |
| RCA Reports | *Placeholder — add `rca-reports.png`* |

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

## 14. Current Status

| Area | Status |
| --- | --- |
| Showcase milestone | **v1.0.0** |
| MVP | **Complete for the local incident-to-RCA workflow** |
| Architecture | **Validated in local development and integration flows** |
| End-to-end workflow | **Implemented and exercised; RCA quality benchmarking continues** |
| Python package metadata | `0.1.0` in `pyproject.toml` |

The v1.0.0 label is the README showcase milestone; it is not a claim that the Python package has been published as version 1.0.0 or that the platform is production-certified.

---

## 15. Future Roadmap

| Version | Planned work |
| --- | --- |
| **v1.1.x** | RCA quality improvements, validator diagnostics, and extended benchmark suite. |
| **v1.2.0** | LangGraph multi-agent investigation workflows with explicit tool boundaries and human review. |
| **v1.3.0** | Incident classification and routing assistance. |
| **v1.4.0** | Severity prediction models evaluated against deterministic baselines. |
| **v1.5.0** | MLflow integration for experiment tracking and model lifecycle management. |
| **v1.6.0** | Prometheus metrics and Grafana dashboards for service and pipeline observability. |
| **v2.0.0** | Expanded Jenkins, Kubernetes, and production deployment workflows with security and reliability hardening. |

Roadmap entries describe intended work, not current functionality or delivery commitments.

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
- **Agentic AI:** Multi-agent orchestration is planned; current RCA generation is an orchestrated service flow, not an autonomous agent system.

---

## 17. License

This project is distributed under the **MIT License**. See [`LICENSE`](LICENSE) for the full text.
