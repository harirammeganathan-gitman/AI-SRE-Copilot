# Project Capabilities

This list describes implemented engineering work, not a claim of production
certification.

## Software Engineering

- Layered application, domain, infrastructure, and API boundaries.
- Typed DTOs, repository/service contracts, dependency injection, and
  configuration validation.
- Automated unit and integration test suites with Ruff and mypy checks.

## Backend Engineering

- FastAPI endpoints for incidents, log ingestion, retrieval, RCA reports, and
  agentic investigation.
- PostgreSQL-backed incident, document, report, and validation-audit
  persistence.
- Request validation, health/readiness endpoints, error mapping, and
  asynchronous service operations.

## RAG Engineering

- Log normalization, chunking, source metadata, embeddings, vector indexing,
  incident-scoped retrieval, and reranking.
- ChromaDB for vector search and PostgreSQL for authoritative source records.
- Source IDs, file names, and line attribution carried into report review.

## Knowledge Engineering

- Deterministic root-cause and canonical evidence classifiers for a finite set
  of operational patterns.
- Candidate root causes, impacts, consequences, and severity guidance are
  checked against retrieved evidence; candidates alone are not proof.
- The knowledge set is not comprehensive and may miss novel or differently
  worded failures.

## AI Reliability Engineering

- Structured LLM output, strict source citation checks, canonical validation,
  bounded retries, conservative no-evidence behavior, and degraded fallback.
- Persisted validation audit with failures and support details.
- Recommendations remain advisory; the system does not execute remediation.

## Evaluation Harness Engineering

- Deterministic benchmark scenarios and focused behavior tests.
- Current backend test run: 233 passed; the opt-in live end-to-end test was
  skipped without local PostgreSQL, ChromaDB, and Ollama.
- No measured real-corpus RCA accuracy, retrieval precision/recall,
  recommendation quality, or latency SLA.

## LangGraph

- Typed in-memory `InvestigationState` and a LangGraph `StateGraph` with
  deterministic conditional routing and bounded retry/fallback.
- Explicit integration at `POST /api/v1/investigate-agentic`; the existing RCA
  endpoint remains unchanged.
- Existing retrieval, classifiers, RCA validator, audit objects, and report
  persistence are reused.

## Agentic AI

- Supervisor, Retriever, Analyzer, RCA, and Validator graph nodes produce an
  ordered human-readable trace.
- These are controlled workflow roles, not five independent LLM agents. Only
  RCA generation invokes the chat model.
- The Streamlit Investigation page can invoke the agentic endpoint and render
  its trace, workflow visualization, and available investigation details.

## SRE Domain Modeling

- Explicit incident IDs, severity, source evidence, root cause, symptoms,
  impact, consequence, recommendations, and preventive actions.
- Human review and traceable evidence are emphasized over autonomous
  remediation.

