# v1.2.0 LangGraph Investigation Design

**Status:** Implemented prototype; not production validated

**Agentic API:** `POST /api/v1/investigate-agentic`
**Goal:** Demonstrate controlled multi-agent orchestration while reusing the
existing AI SRE Copilot RCA pipeline and preserving the incident API contract.

## Design Principles

- Treat LangGraph as an orchestration layer, not a replacement for the RCA
  engine.
- Reuse the current `RagService`, `RootCauseClassifier`,
  `RcaCanonicalEvidenceClassifier`, `RcaValidator`, report repository, and
  existing Ollama client.
- Keep the existing `RcaService.generate(GenerateRcaCommand) -> RcaReport`
  contract and API response shape unchanged; expose orchestration through a
  separate opt-in agentic endpoint.
- Make handoffs explicit, bounded, and visible in a human-readable trace.
- Keep the Supervisor deterministic for the MVP; do not add another LLM call
  merely to route work.
- Start without graph checkpointing or new persistence tables. The graph state
  is per investigation and in memory.

## High-Level Architecture Diagram

```mermaid
flowchart LR
    USER[User / SRE responder] --> UI[Existing Streamlit UI]
    UI --> API[Existing FastAPI RCA endpoint]
    USER --> AGENTIC[POST /api/v1/investigate-agentic]
    API --> LEGACY[Existing RCA service flow]
    AGENTIC --> GRAPH[LangGraph StateGraph]

    subgraph GRAPH[LangGraph investigation]
        SUP[Supervisor]
        RET[Evidence Retrieval Agent]
        LOG[Log Analysis Agent]
        RCA[RCA Agent]
        VAL[Validator Agent]
        SUP --> RET --> SUP
        SUP --> LOG --> SUP
        SUP --> RCA --> SUP
        SUP --> VAL --> SUP
    end

    RET --> RAG[Existing RAG service]
    RAG --> CHROMA[(Existing ChromaDB)]
    RAG --> PG[(Existing PostgreSQL source records)]
    LOG --> CLASSIFIERS[Existing root-cause and canonical classifiers]
    RCA --> CORE[Shared existing RCA generation core]
    VAL --> VALIDATOR[Existing RcaValidator]
    CORE --> OLLAMA[Existing Ollama / Llama 3.1 client]
    VAL --> AUDIT[Existing validation audit and report finalization]
    AUDIT --> PG
```

PostgreSQL remains the source of truth for incidents, document metadata,
reports, and validation audit. ChromaDB remains the vector index. The graph
does not introduce a second data store or replace either adapter.

### Shared Pipeline Boundary

`DefaultRcaGenerationService.generate()` and the graph use shared methods for
retrieval, classification, draft generation/parsing, validation, fallback, and
report finalization. The graph calls these stages directly so retrieval occurs
once per run; it does not call the legacy all-in-one `generate()` after doing a
separate retrieval. This internal refactor preserves the legacy endpoint and
RCA behavior.

## LangGraph State Design

Use a typed `InvestigationState` with only the information needed for one
incident investigation. Keep service clients and repositories out of state;
inject them into the graph service.

| Field | Type / purpose |
|---|---|
| `incident_id`, `question` | Incident scope and investigation query. |
| `retrieved_chunks`, `detected_patterns` | Retrieved source references and classifier findings. |
| `evidence`, `root_cause`, `impact`, `consequence`, `severity` | RCA draft content. |
| `recommendations`, `preventive_actions` | Advisory actions from the existing RCA pipeline. |
| `validation_result` | Whether the current draft passed the existing validator. |
| `agent_trace` | Append-reduced list of human-readable orchestration messages. |
| `stage`, `handoff_target`, `attempt` | Internal state for deterministic routing and bounded retries. |
| `retrieval`, `root_cause_candidates`, `canonical_candidates` | Existing RAG result and classifier candidates reused by graph nodes. |
| `draft`, `raw_response`, `validation_error`, `validation_support`, `validation_audit` | Internal generation and validation results. |
| `degraded`, `report` | Fallback status and final existing `RcaReport`. |

The trace is a simple list of readable messages, not a timestamped telemetry
stream or model chain-of-thought. The existing `RcaValidationAttempt` remains
the persisted validation audit. Graph state is held in memory for one run.
If checkpointing is added later, define explicit serialization and redact
sensitive content; do not checkpoint raw log excerpts by default.

## Agent Responsibilities and Handoffs

| Agent | Responsibility | Reused components | Handoff |
|---|---|---|---|
| **Supervisor** | Deterministically select the next stage, enforce valid transitions, bounded attempts, and terminal outcomes. | Typed state and graph routing rules | Retrieval, analysis, RCA, validation, fallback, or finalize |
| **Evidence Retrieval Agent** | Retrieve incident-scoped evidence for the question and preserve source IDs and metadata. | Existing `RagService.search()` and `RetrievalQuery` | Supervisor; route to conservative fallback when evidence is empty |
| **Log Analysis Agent** | Classify retrieved evidence into known root-cause and canonical outcome candidates; do not assert unsupported findings. | Existing root-cause and canonical evidence classifiers | Supervisor with candidate lists and source IDs |
| **RCA Agent** | Produce a structured RCA draft from question, retrieved context, and classifier candidates. Use existing prompt, action, severity, retry, and fallback logic through the shared pipeline boundary. | Existing Ollama client and RCA generation core | Supervisor, then Validator Agent |
| **Validator Agent** | Validate the draft and support details; return accepted support or a bounded rejection reason for correction. | Existing `RcaValidator` and audit value objects | Supervisor; back to RCA for retry, to fallback on exhausted attempts, or finalize on acceptance |

The agents are graph nodes with narrow responsibilities, not five autonomous
LLM processes. In the MVP only the existing RCA generation invokes the
generation model; retrieval, classification, validation, and supervision are
deterministic application work.

### Handoff Rules

1. A valid `GenerateRcaCommand` starts at the Supervisor.
2. The Supervisor hands off to retrieval, then analysis, then RCA generation.
3. The Validator Agent calls the existing validator. It never substitutes a
   second validation implementation.
4. On a correctable validation failure, the Supervisor sends the safe
   validation feedback to the RCA Agent while `attempt < max_attempts`.
5. Once attempts are exhausted, the Supervisor selects the existing degraded
   fallback path; fallback output is still validated using the existing
   validator.
6. If retrieval returns no sources, use the existing conservative
   no-evidence result and finalize it through the current report path.
7. Unhandled service errors use existing API error handling; the graph must
   not turn dependency failures into success-shaped reports.

## StateGraph Flow

```mermaid
flowchart TD
    START([START]) --> SUP[Supervisor]
    SUP -->|retrieve| RET[Evidence Retrieval Agent]
    RET --> SUP
    SUP -->|analyze evidence| LOG[Log Analysis Agent]
    LOG --> SUP
    SUP -->|generate draft| RCA[RCA Agent]
    RCA -->|evidence available| DRAFT[Structured RCA draft]
    RCA -->|no evidence| CONSERVATIVE[Conservative no-evidence RCA]
    DRAFT --> SUP
    CONSERVATIVE --> SUP
    SUP -->|validate result| VAL[Validator Agent]
    VAL --> SUP
    SUP -->|validation passed| FINAL[Existing report finalization and audit persistence]
    SUP -->|validation rejected; attempts remain| RCA
    SUP -->|validation retries exhausted| FALLBACK[Deterministic degraded fallback RCA]
    FALLBACK --> SUP
    FINAL --> END([END])
```

The no-evidence result and deterministic degraded fallback are distinct
outputs of the existing RCA Agent node. Both proceed through the Validator;
only exhausted validation retries select the degraded fallback.

The Supervisor implements conditional edges using explicit state values. The
graph must cap attempts using the same configured retry limit as the existing
engine, so a failed generation cannot create an unbounded cycle.

## Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant API as FastAPI agentic endpoint
    participant Graph as LangGraph StateGraph
    participant RAG as Existing RAG service
    participant Classifier as Existing classifiers
    participant LLM as Existing Ollama / Llama 3.1
    participant Validator as Existing RcaValidator
    participant PG as Existing PostgreSQL

    User->>API: POST /api/v1/investigate-agentic
    API->>Graph: ainvoke(initial InvestigationState)
    Graph->>Graph: Supervisor routes to retrieval
    Graph->>RAG: Search with incident and document scope
    RAG-->>Graph: Evidence sources and context
    Graph->>Classifier: Classify retrieved evidence
    Classifier-->>Graph: Root-cause and canonical candidates
    alt Evidence available
        Graph->>LLM: Generate structured RCA draft
        LLM-->>Graph: Draft
        Graph->>Validator: Validate draft against retrieved sources
        alt Validation accepted
            Validator-->>Graph: Support details
            Graph->>Graph: Supervisor finalizes report
            Graph->>PG: Persist report and existing validation audit
        else Validation rejected and retries remain
            Validator-->>Graph: Failure category, rule, and correction
            Graph->>LLM: Retry within configured attempt limit
            LLM-->>Graph: Corrected draft
            Graph->>Validator: Revalidate corrected draft
        else Validation retries exhausted
            Validator-->>Graph: Rejection at configured attempt limit
            Graph->>Graph: Build deterministic degraded fallback RCA
            Graph->>Validator: Validate fallback with existing rules
            Validator-->>Graph: Fallback validation result
            Graph->>Graph: Supervisor finalizes report
            Graph->>PG: Persist report and audit
        end
    else No evidence
        Graph->>Graph: Build conservative no-evidence RCA
        Graph->>Validator: Validate conservative result
        Validator-->>Graph: Conservative result passed
        Graph->>Graph: Supervisor finalizes report
        Graph->>PG: Persist report and existing validation audit
    end
    Graph-->>API: RCA, agent_trace, validation_result
    API-->>User: JSON response for reviewer inspection
```

## Compatibility and Integration

- Keep the current `POST /incidents/{incident_id}/rca` route and response
  schema unchanged; the graph is opt-in through
  `POST /api/v1/investigate-agentic`.
- Accept `incident_id` and `question` in the agentic request body. Return the
  existing RCA response nested with `agent_trace` and `validation_result`.
- Keep `RcaService.generate()` as the authoritative path for the existing
  endpoint. The graph reuses its `DefaultRcaGenerationService` pipeline stages
  directly so retrieval occurs once and existing validation, fallback, audit,
  and persistence behavior remains in use.
- Return the human-readable graph trace separately from the persisted RCA
  validation audit. The trace contains orchestration events, not raw logs or
  prompts.
- Do not add a new database schema, replace ChromaDB/PostgreSQL, or introduce
  multi-agent model calls in this MVP.

## Proposed Folder Structure

```text
backend/app/application/
  dto/
    investigation.py
  investigation/
    __init__.py
    state.py
  services/
    agentic_investigation.py

backend/app/interfaces/api/v1/
  endpoints/agentic_investigation.py
  schemas/investigation.py

backend/tests/unit/test_agentic_investigation.py
backend/tests/integration/test_agentic_investigation_api.py
```

The shared pipeline methods remain on the existing RCA generation service.
Keep this implementation small; avoid one package or abstraction per agent
until a concrete need appears.

## MVP Implementation Plan

This is the original implementation checklist retained for design context.
Current behavior and reviewer-facing caveats are documented in the
[Agentic Investigation Demo](Agentic_Investigation_Demo.md) and
[Reviewer Walkthrough](Reviewer_Walkthrough.md).

1. **Capture compatibility baseline.** Keep the existing RCA unit and API
   tests; add assertions for the current response shape, fallback semantics,
   audit data, and retry limit.
2. **Add LangGraph as a runtime dependency.** Confirm the selected
   version supports the project's Python floor and async execution. Do not add
   LangChain model abstractions unless a concrete adapter requires them.
3. **Extract the shared pipeline boundary.** Refactor the existing generation
   service so both legacy `generate()` and graph nodes use the same retrieval,
   classifier, generation, validation, fallback, and persistence logic.
   Preserve behavior before switching orchestration.
4. **Define state and trace.** Add typed state, controlled handoff values, and
   an append-only human-readable trace. Keep trace events free of raw logs and
   prompts.
5. **Build the five graph nodes.** Use dependency-injected existing services;
   make the Supervisor deterministic and enforce the existing max-attempts
   limit.
6. **Add an opt-in service adapter.** Keep the current endpoint on its existing
   service contract and response model. The graph is exposed separately through
   `POST /api/v1/investigate-agentic`.
7. **Test handoffs and parity.** Cover normal success, empty evidence,
   classifier candidates, validator rejection and retry, retry exhaustion,
   fallback validation, dependency failures, trace ordering, and unchanged API
   output. Run the existing RCA suite in both orchestration modes.
8. **Demonstrate the graph.** Add a small developer example or test output that
   shows each handoff and evidence ID, while clearly labeling the feature as a
   prototype rather than production multi-agent autonomy.

### MVP Exit Criteria

- Legacy RCA callers and response schema remain compatible.
- Graph path reuses the same validator, classifiers, stores, and generation
  rules; no duplicate retrieval is introduced.
- Handoffs are explicit, bounded, and observable in the trace.
- Existing tests pass, and graph-specific tests cover success, failure, and
  fallback routes.
- The docs and UI do not imply that multiple independent LLM agents have been
  production-validated.
