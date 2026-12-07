# AI SRE Copilot — Key Engineering Decisions

This document records the major choices that shape the project. It is
portfolio documentation, not a claim that each choice is universally optimal.
The system remains a prototype and should revisit decisions when real-corpus
measurements or deployment requirements are available.

## Decision Summary

| ID | Decision | Status |
|---|---|---|
| D1 | Keep the existing RCA engine and validator authoritative. | Accepted |
| D2 | Use PostgreSQL as source of truth and ChromaDB as retrieval index. | Accepted |
| D3 | Use structured generation with deterministic support checks. | Accepted |
| D4 | Use deterministic, sequential specialist routing in LangGraph. | Accepted for prototype |
| D5 | Preserve reviewer actions as separate snapshots. | Accepted |
| D6 | Keep evaluation observational rather than self-modifying. | Accepted |
| D7 | Ingest GitHub workflow failures as incident evidence. | Accepted |
| D8 | Make automatic GitHub-triggered investigation opt-in. | Accepted |

## D1 — Preserve the Existing RCA Engine as Authority

**Context:** Dynamic orchestration and external integrations can create
pressure to introduce a parallel generation or validation path.

**Decision:** LangGraph and GitHub Actions reuse the existing RAG, RCA
generation, validator, report persistence, and audit path. The graph is
exposed as an opt-in orchestration flow rather than replacing the standard
incident RCA contract.

**Rationale:** A single source of RCA semantics avoids divergent validation,
fallback, and audit behavior. It also permits orchestration experiments
without changing the accepted report contract.

**Consequences:** The graph has less freedom to redefine the investigation
pipeline. Internal stage reuse must be maintained as the core service evolves.

**Revisit when:** A separately versioned RCA engine is justified by
evaluations and has explicit compatibility and migration plans.

## D2 — Separate Authoritative Records from Vector Search

**Context:** Semantic retrieval benefits from a vector index, while incident
ownership, report history, and audit require durable relational records.

**Decision:** PostgreSQL stores authoritative incidents, documents, chunks,
reports, review records, corpus labels, and GitHub integration data. ChromaDB
stores embeddings and retrieval metadata.

**Rationale:** Vector search is an index function, not the application's
system of record. Resolving vector hits to PostgreSQL chunks preserves source
ownership and provenance.

**Consequences:** Ingestion must keep durable chunks and vectors coordinated.
Stale vector hits are excluded when a source record cannot be resolved.

**Revisit when:** Measured scale or availability requirements justify
partitioning, alternate vector backends, or a more explicit indexing
consistency workflow.

## D3 — Treat Model Output as Untrusted Structured Data

**Context:** Free-form answers can contain unsupported claims, invalid source
references, or inconsistent fields.

**Decision:** Generate a structured RCA, validate its source IDs and evidence
support, check severity and actionability, retry within a bound, and persist
degraded outcomes explicitly.

**Rationale:** Schema and evidence checks make some failure modes observable
and testable. Conservative fallback avoids presenting missing evidence as a
verified cause.

**Consequences:** Validity checks may reject useful paraphrases or allow
errors not covered by the rules. Passing validation is not equivalent to
truth.

**Revisit when:** A curated incident corpus and expert adjudication identify
systematic false accepts, false rejects, or better-calibrated uncertainty
methods.

## D4 — Prefer Deterministic Specialist Routing for the First Graph

**Context:** The platform needed conditional specialist participation while
retaining bounded, reproducible orchestration.

**Decision:** A deterministic Supervisor selects specialist graph nodes from
retrieved evidence and existing classifier results. Selected DNS, Storage,
Memory, Kubernetes, Security, Network, and CI/CD nodes run sequentially in a
stable order.

**Rationale:** Deterministic routing avoids an extra LLM decision call and
makes route selection testable. Findings remain source-linked.

**Consequences:** Pattern coverage is finite and can miss novel signals.
Sequential execution can increase latency as more specialists match.
Specialists are not independent LLM agents, despite the graph's multi-agent
orchestration structure.

**Revisit when:** A measured routing benchmark shows that an alternative
router improves specialist selection quality enough to justify added
complexity, latency, and cost.

## D5 — Keep Generated Reports Immutable and Store Review Snapshots

**Context:** Human reviewers need to correct reports, while evaluation needs
to compare what the system generated with what a reviewer accepted.

**Decision:** Approvals, rejections, notes, and modified RCA snapshots are
stored in review feedback records linked to the generated report. A
modification does not overwrite the original report.

**Rationale:** Preserves provenance, supports audit and field-level comparison,
and avoids conflating system output with human correction.

**Consequences:** Consumers need explicit logic for choosing generated,
approved, modified, or latest reviewed versions.

**Revisit when:** A formal report-versioning product model is needed for
multi-reviewer workflows, disputes, or long-lived review states.

## D6 — Keep Evaluation Read-Side and Avoid Automatic Feedback Loops

**Context:** Human review and corpus labels can reveal patterns, but blindly
using them to alter model behavior risks turning noisy feedback into
self-reinforcing errors.

**Decision:** Review intelligence, dataset exports, ground-truth comparisons,
and corpus metrics are observational. They do not automatically update
prompts, classifiers, or model weights.

**Rationale:** Separates measurement from intervention and makes evaluation
results reproducible.

**Consequences:** Improvements require a deliberate curation, experiment,
approval, and release process. Existing action rates do not equal
field-accuracy scores.

**Revisit when:** A governed training or prompt-evaluation pipeline has
versioned datasets, data rights, holdout sets, safety checks, and rollback.

## D7 — Make GitHub Failures Incident Evidence, Not a Separate RCA Product

**Context:** Workflow failures are operational signals, but a new integration
could fork report generation and review semantics.

**Decision:** The integration verifies signed events, creates/reuses an
incident, persists run/failure metadata, and sends sanitized evidence through
existing ingestion. The CI/CD specialist routes to shared RCA and validation.

**Rationale:** Reuses the incident lifecycle and creates a single path from
external signal to evidence, report, review, and evaluation.

**Consequences:** GitHub payload normalization and data hygiene become
important. The integration depends on existing storage, ingestion, and
investigation availability.

**Revisit when:** Additional sources such as alert managers or deployment
systems require a generalized event-ingestion contract.

## D8 — Default to Manual Investigation for Imported Workflows

**Context:** Automated imports may be frequent, noisy, or expensive to
investigate, and an external webhook should not silently trigger model work by
default.

**Decision:** `AI_SRE_GITHUB_AUTO_INVESTIGATE` defaults to `false`; an operator
can trigger investigation manually. Explicit configuration can enable
automatic investigation.

**Rationale:** Preserves operator control and avoids surprise inference
workloads during initial adoption.

**Consequences:** There is an extra operator step between import and RCA.
Automatic behavior requires deliberate deployment configuration.

**Revisit when:** Import quality, volume controls, rate limits, queueing,
failure recovery, and operational ownership are established.

## Additional Tradeoffs

### Local model integration

The current Ollama integration supports local development and keeps the model
boundary explicit. It does not provide production-grade model serving,
capacity planning, model governance, or availability guarantees by itself.

### Lightweight reranking

The lexical/semantic score is straightforward to reason about and inexpensive.
Its weights should be treated as defaults to evaluate, not as tuned or
universally optimal values.

### Persisted dashboard metrics

Database-backed aggregates support product evaluation and reviewer insight.
They are not a substitute for service telemetry, tracing, alerting, or
operational SLOs.

## Revisit Triggers

Reconsider these decisions when any of the following becomes available:

- A reviewed, representative, permissioned incident corpus.
- Measured retrieval recall, RCA field accuracy, and validation error rates.
- Live PostgreSQL and GitHub integration test results.
- A production threat model and data retention requirements.
- A defined operational volume, latency target, and availability target.
- Evidence that an LLM router or parallel specialists improve outcomes over
  the deterministic baseline.
