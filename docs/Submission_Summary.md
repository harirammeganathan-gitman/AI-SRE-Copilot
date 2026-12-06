# AI SRE Copilot — Project Submission Summary

- **Project type:** AI Engineering / SRE decision-support prototype
- **Review status:** Training and portfolio demonstration
- **Release context:** `v1.1.0-rc.1` release candidate; v1.2.0 LangGraph prototype

## Problem and Approach

Operational incident evidence is spread across logs and knowledge sources.
AI SRE Copilot helps responders investigate an incident by indexing uploaded
logs, retrieving incident-scoped evidence, generating a structured RCA, and
presenting source references and validation outcomes. It is advisory and does
not execute remediation.

## Architecture

The platform uses a Streamlit reviewer interface and FastAPI backend. Log
ingestion normalizes and chunks source text, persists authoritative incident
and document records in PostgreSQL, generates embeddings through Ollama, and
indexes vectors in ChromaDB. The RAG service retrieves and reranks evidence.
The existing RCA engine combines deterministic classifiers with structured
Llama 3.1 generation, validation, bounded retries, conservative fallback, and
report/audit persistence.

An opt-in LangGraph `StateGraph` coordinates Supervisor, Retriever, Analyzer,
RCA, and Validator nodes through `POST /api/v1/investigate-agentic`. It reuses
the existing RCA engine and returns a human-readable trace. Only RCA generation
calls the chat model; the workflow roles are not independent autonomous LLMs.

## Demonstrated Capabilities

- FastAPI, Streamlit, PostgreSQL, ChromaDB, and local Ollama integration.
- Incident-scoped RAG, source attribution, and structured RCA generation.
- Root-cause and canonical evidence classification, severity inference, and
  explicit validation/audit outcomes.
- Deterministic scenario benchmark and regression tests.
- Bounded LangGraph handoffs with retry, fallback, and trace output.
- Current backend suite: 233 passed; the opt-in live end-to-end test was
  skipped because local external services were not enabled.

## Benchmark and Limitations

The deterministic benchmark reports 6 fixture-level `PASS`, 4
`PARTIAL PASS`, and 0 `FAIL` scenarios. These are behavior regressions, not
accuracy scores. Real-corpus evaluation, measured RCA and recommendation
accuracy, retrieval precision/recall, production deployment validation,
latency SLAs, and production observability remain incomplete. Results require
human review.

## Future Roadmap

1. Curate a versioned real-incident corpus, define evaluation thresholds, and
   measure RCA, severity, retrieval, recommendation, and latency quality.
2. Expand the LangGraph workflow only with measurable reviewer value and
   preserve existing validation and audit controls.
3. Evaluate incident classification, severity prediction, and responder
   feedback loops.

## Submission Recommendation

**Ready for training portal submission and technical review as an AI
Engineering portfolio prototype.** Not ready for production deployment or
claims of measured real-world RCA accuracy.
