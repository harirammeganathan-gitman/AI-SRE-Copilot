# v1.1.0-rc.1 Release Notes

**Release type:** GitHub pre-release  
**Project status:** Portfolio-quality AI Engineering project  
**Production status:** Not production ready

## GitHub Release Draft

### Release title

`v1.1.0-rc.1`

### Release description

> **This is a pre-release.** AI SRE Copilot is a portfolio project and is not
> production-certified. RCA findings are advisory and require human review.
> Real-corpus evaluation and quantitative RCA accuracy measurements are
> pending.

### Highlights

- End-to-end incident investigation workflow using FastAPI and Streamlit.
- Incident-scoped log ingestion, chunking, embeddings, and RAG retrieval.
- Local Ollama integration for embeddings and Llama 3.1 structured generation.
- Deterministic root-cause and severity classification with canonical evidence
  guidance for root cause, impact, and consequence.
- Evidence, citation, recommendation, severity, and consistency validation.
- PostgreSQL persistence for incidents, documents, reports, and validation
  audit information; ChromaDB vector indexing for retrieval.
- Deterministic benchmark scenarios and focused regression coverage.

## Implemented Features

- Incident-scoped log ingestion, normalization, chunking, and source metadata.
- Semantic retrieval using embeddings and ChromaDB.
- Versioned RCA report and validation-audit persistence in PostgreSQL.
- Report history and a Streamlit investigation workflow backed by FastAPI.
- An opt-in LangGraph investigation prototype that reuses the existing RCA
  engine and is exposed through `POST /api/v1/investigate-agentic`.

## Implemented LangGraph Investigation Prototype

The current prototype coordinates five bounded workflow roles:

- **Supervisor Agent:** routes the investigation and enforces bounded retries.
- **Retriever Agent:** retrieves incident-scoped evidence through the existing
  RAG service.
- **Analyzer Agent:** invokes the existing root-cause and canonical evidence
  classifiers.
- **RCA Agent:** reuses the existing structured RCA generation and fallback
  logic.
- **Validator Agent:** invokes the existing RCA validator and audit path.

This is a prototype implementation, not a production-ready multi-agent
system. The RCA generation stage is the only stage that calls the chat model;
real-corpus and production validation remain pending.

## Major Capabilities

- Retrieval-grounded structured RCA generation through Ollama and Llama 3.1.
- Deterministic root-cause and severity classification.
- Canonical root-cause, impact, and consequence evidence support.
- Explicit uncertainty and degraded fallback behavior.

## Validation Layer

The validator checks schema, source identifiers, evidence support, claim
consistency, severity, and recommendations. Invalid generations can be retried;
unsupported output is not treated as verified simply because it came from the
LLM.

## Audit Trail

Validation attempts retain failure categories and rules, rejection reasons,
generated output, and support details such as source identifiers and quotes.
Reports and audit information are persisted for later review.

## Benchmark Harness

The scenario review records **6 PASS** and **4 PARTIAL PASS** at the
deterministic fixture/regression level. Real-corpus evaluation is **PENDING**
for all 10 scenarios. These statuses are not measured production accuracy.
The focused RCA regression command previously completed with **125 passed,
0 failed**. See [RCA Benchmark](RCA_Benchmark.md).

## Known Limitations

- No real-corpus evaluation or measured RCA accuracy.
- No retrieval precision/recall metrics or latency SLAs.
- No production deployment validation or production observability validation.
- Finite classifier and canonical evidence coverage.
- Recommendations are advisory, and fallback quality has not been measured on
  real incidents.

See [Known Limitations](Known_Limitations.md) for the full list.

## Future Roadmap

The roadmap includes benchmark expansion and real-corpus metrics before stable
v1.1.0, the implemented LangGraph investigation prototype in v1.2.0, and
incident classification, severity prediction, and feedback loops in v1.3.0.
See [Roadmap](Roadmap.md).

## Architecture

The application separates the Streamlit UI, FastAPI boundary, application
services, retrieval/classification, generation, validation, audit, and
persistence responsibilities. PostgreSQL stores authoritative records and
reports; ChromaDB supports vector search. See [Architecture](Architecture.md)
and [RCA Engine](RCA_Engine.md).
