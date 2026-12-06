# Roadmap

Completed prototype work is identified explicitly below. Future entries are
intentions, not delivery commitments.

## v1.1.0 - Benchmark and Evaluation Expansion

- Expand the deterministic scenario benchmark.
- Establish a versioned, appropriately curated real-incident corpus.
- Define evaluation protocols and acceptance thresholds before scoring.
- Report root-cause and severity metrics, recommendation review, validation
  false-accept/false-reject behavior, retrieval metrics, and end-to-end latency.
- Use results to review readiness for a stable `v1.1.0` release.

## v1.2.0 - LangGraph Investigation Prototype (Implemented)

An opt-in `StateGraph` workflow is implemented at
`POST /api/v1/investigate-agentic`. It reuses the existing RCA engine and keeps
the original incident RCA route unchanged. See the
[agentic investigation demo](Agentic_Investigation_Demo.md) and
[v1.2.0 LangGraph design](LangGraph_Investigation_Design.md).

Implemented graph roles:

- **Supervisor:** deterministic routing, retry bounds, and finalization.
- **Retriever:** incident-scoped RAG search.
- **Analyzer:** existing root-cause and canonical evidence classifiers.
- **RCA:** existing structured RCA generation and fallback.
- **Validator:** existing validator and audit path.

These are controlled graph nodes, not five autonomous LLM agents. Only RCA
generation invokes the chat model. The Streamlit Investigation Mode selector
invokes the agentic endpoint and displays trace and result details.
Real-corpus and production evaluation remain pending.

## v1.3.0 - Incident Classification and Feedback

- Incident classification to organize and route investigations.
- Severity prediction evaluated against deterministic baselines.
- Responder feedback loops for reviewing findings and measuring changes.

## Release Discipline

Each milestone should preserve human review, explicit uncertainty, evidence
provenance, and documented evaluation limits. Production deployment work
requires separate security, reliability, and operations planning.
