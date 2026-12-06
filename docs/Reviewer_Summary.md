# Reviewer Summary

## What Problem Does This Solve?

Incident evidence is distributed across logs and operational knowledge. AI SRE
Copilot provides an incident-scoped workflow to retrieve relevant evidence,
generate a structured root-cause analysis, and present findings with source
references for a responder to review.

## Why Is RAG Used?

Retrieval grounds generation in the incident's uploaded operational evidence
instead of relying only on model pretraining. ChromaDB finds relevant vectors;
PostgreSQL remains authoritative for source records and report persistence.
Retrieved evidence is still checked and may be incomplete.

## Why Is Validation Necessary?

A syntactically valid LLM response can still contain unsupported claims,
incorrect citations, or inconsistent conclusions. The validator checks
structure, source support, categories, canonical candidates, and consistency
before a report is accepted. Failed attempts and their support details are
retained for review.

## Why Use LangGraph?

LangGraph makes agentic workflow stages and handoffs explicit: Supervisor,
Retriever, Analyzer, RCA, and Validator. It supports a bounded retry/fallback
cycle and returns a readable trace. The graph is an orchestration layer over
the existing RCA engine, not a replacement for it.

## How Is Hallucination Reduced?

The system retrieves incident-scoped evidence, constrains model output to a
structured schema, checks citations and claims against sources, validates
canonical support and consistency, retries bounded failures, and makes
uncertainty or degraded fallback visible. These controls reduce some
unsupported output risks; they do not eliminate hallucinations or guarantee
correctness.

## What Makes This Different From a Chatbot?

The project is workflow- and evidence-oriented rather than an open-ended
conversation. It has incident identity and data scope, a RAG pipeline, a
structured RCA contract, deterministic validation, persisted audit records,
scenario-level regression tests, and an optional bounded LangGraph
orchestration path. It does not claim measured real-world accuracy.

## What Was Learned?

- Retrieval quality and source provenance are as important as prompt quality.
- Model output must be treated as untrusted and checked independently.
- Conservative no-evidence and fallback behavior are important system
  behaviors, not afterthoughts.
- A graph can improve workflow visibility without turning each role into an
  autonomous model call.
- Fixture tests establish regression behavior, not real-incident accuracy.
- Human review and explicit limitations are necessary for responsible SRE
  decision support.

## Review Boundary

The release is a portfolio/training prototype. Real-corpus evaluation,
production deployment validation, measured retrieval/RCA quality, and
operational SLAs remain outstanding. See [Known Limitations](Known_Limitations.md).

