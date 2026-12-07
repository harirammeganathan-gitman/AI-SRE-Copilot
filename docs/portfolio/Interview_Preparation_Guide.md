# AI SRE Copilot — Interview Preparation Guide

## 1. Thirty-Second Introduction

> I built AI SRE Copilot, an incident-investigation platform that combines
> incident-scoped RAG, structured RCA generation, deterministic evidence
> validation, human review, and evaluation datasets. I also integrated GitHub
> Actions failures as incidents and added an opt-in LangGraph workflow that
> routes evidence to specialist nodes while reusing the existing RCA engine.
> I focused on traceability and explicit failure behavior rather than
> autonomous remediation. It is a portfolio prototype; real-corpus accuracy
> and production readiness remain to be established.

## 2. Two-Minute Project Walkthrough

1. **Problem:** Incident signals are spread across logs and workflow output;
   an ungrounded model explanation is not operationally safe.
2. **Ingestion:** Logs are attached to incidents, chunked, persisted, embedded,
   and indexed.
3. **Retrieval:** A query retrieves bounded candidates from ChromaDB, resolves
   them against PostgreSQL under incident scope, reranks, and preserves
   source IDs and line ranges.
4. **Generation:** Deterministic classifiers provide candidate patterns;
   Ollama produces structured RCA content.
5. **Validation:** The validator checks structure, evidence support, citation
   IDs, severity, and actionability. Retries are bounded; fallback is marked
   degraded.
6. **Orchestration:** An opt-in LangGraph Supervisor routes evidence to
   deterministic specialist nodes, then hands off to the same generation and
   validation path.
7. **Governance:** Review actions preserve immutable generated reports and
   store any modified report separately.
8. **Evaluation:** Review and labelled incident data power retrospective
   metrics and exports.
9. **Integration:** Signed GitHub workflow events create idempotent incidents
   and use the existing evidence pipeline.

## 3. Architecture Topics to Explain

### Why PostgreSQL and ChromaDB?

PostgreSQL owns durable operational records and relationships. ChromaDB
supports vector similarity search. The retrieval layer resolves vector hits
back to persisted chunks before they become evidence, so vector metadata is
not the authoritative source.

### How does the RAG pipeline work?

The current defaults retrieve up to 15 vector candidates and rerank to 5.
The lexical/semantic reranker uses 70% lexical overlap and 30% vector
similarity. It is intentionally a small, explainable baseline. Whether it is
good enough must be established through retrieval evaluation on a labelled
corpus.

### What does the validator actually do?

It does not prove that the RCA is true. It checks structured output, resolves
citation IDs against retrieved sources, verifies claim support using source
excerpts or verified canonical evidence, checks severity consistency, and
requires actionable recommendations and preventive actions for determined
causes. Failures are recorded and may be retried within a bound.

### What is “multi-agent” about the LangGraph implementation?

The graph has a Supervisor, Retriever, specialist nodes, RCA stage, and
Validator stage. Specialist nodes are deterministic evidence pattern
matchers; they are not independent LLM instances. The graph routes multiple
matching specialists sequentially and records findings with source IDs. Only
the shared RCA generation path invokes the chat model.

### What is the human-review ground truth?

Approval means the generated report is accepted as-is. Modification provides
a reviewer snapshot for comparison. Rejection without a correction indicates
non-acceptance but not the correct field values, so it remains in action-rate
metrics and is excluded from field-accuracy denominators.

### How does GitHub ingestion work?

The webhook endpoint validates HMAC-SHA256 signatures before processing
`workflow_run` and `workflow_job` payloads. A stable repository/run identity
supports idempotency. Failure context is indexed through existing ingestion;
optional log fetching has size and redirect controls. Investigation defaults
to manual.

## 4. Likely Interview Questions and Strong Answer Outlines

### “How do you prevent hallucinations?”

Avoid claiming prevention. Explain the layered risk reduction: incident-scoped
retrieval, source-resolved evidence, structured output, citation and support
validation, bounded retries, uncertainty on missing evidence, degraded
fallback, and human review. Add that these checks do not prove truth and need
real-corpus evaluation.

### “Why not let an LLM choose which agents run?”

The first version prioritizes reproducibility and explainability. Deterministic
routing is easier to unit test, keeps routing grounded in retrieved signals,
and avoids adding another model call and failure mode. An LLM router could be
evaluated later against the current deterministic baseline for routing
precision, recall, latency, and cost.

### “What is your largest current risk?”

The largest evidence gap is real-world quality measurement. The code has
deterministic regression coverage, but that is not a representative measure of
retrieval recall or RCA accuracy. A curated corpus, annotation protocol, and
predefined thresholds are required before making quality claims.

### “What happens when the vector database and PostgreSQL disagree?”

PostgreSQL is authoritative. Vector hits are resolved back to PostgreSQL
chunks under the incident scope. Missing records are excluded and surfaced in
logs rather than used as unsupported evidence.

### “How do reviewers improve the model?”

Currently, they do not automatically modify it. Review actions produce
comparison records, correction rates, and exportable datasets for future
evaluation or training. Any training or prompt update would require a
separate curated workflow and validation plan.

### “How would you productionize this?”

Start with a threat model and data classification, least-privilege secret
management, request authentication/authorization, rate limits, migration
validation, durable webhook retry/idempotency behavior, operational telemetry,
retention controls, failure recovery, and a reviewed quality corpus. Then
define SLOs and gradually release behind an opt-in flag. Do not start by
increasing model autonomy.

### “How do you evaluate recommendation quality?”

The implemented evaluation compares generated and reviewed recommendation
sets to compute acceptance; corpus evaluation currently focuses on expected
root cause, severity, impact, and consequences. Recommendation evaluation
needs richer annotation guidance, including partial acceptance and safety
review, before claiming operational quality.

## 5. Tradeoffs to Discuss

| Choice | Benefit | Cost / limitation |
|---|---|---|
| Local Ollama inference | Local development and control of model boundary. | Resource requirements and local model behavior; no production inference SLO. |
| PostgreSQL plus ChromaDB | Clear split between source of truth and vector search. | Consistency and operational lifecycle must be managed. |
| Lightweight hybrid reranking | Simple, deterministic, inexpensive baseline. | May miss domain-specific semantic relevance; requires evaluation. |
| Deterministic specialists | Testable routing and findings. | Narrow pattern coverage; not generalized expert reasoning. |
| Sequential graph routing | Stable order and straightforward trace. | Latency grows with selected node count; no parallel specialist execution. |
| Append-only review snapshots | Preserves generated report and auditability. | Read models must choose explicit review/version semantics. |
| Manual-by-default GitHub investigation | Prevents unexpected model execution on imports. | Requires an operator action for each imported failure. |

## 6. STAR Story: Extending the System Safely

**Situation:** The platform already had a validated RCA path, and GitHub
workflow failures were a new source of incident evidence.

**Task:** Integrate those failures without replacing the incident workflow or
changing the RCA authority.

**Action:** Added signed event ingestion, stable run identity, incident and
failure persistence, evidence ingestion through the existing pipeline,
optional bounded log retrieval, manual-by-default investigation, and a CI/CD
specialist that hands off to the shared RCA and validator.

**Result:** The repository contains tested integration paths and dedicated
history/metrics views. The test suite reports 332 passed and one skipped, but
live GitHub API behavior and representative RCA quality remain unverified.

## 7. Honest Evidence and Metrics

Use the following claims precisely:

- **Safe:** “The repository test suite reports 332 passed and one skipped.”
- **Safe:** “The evaluation system computes review and corpus comparisons.”
- **Safe:** “The integration uses signed webhook verification and
  idempotent run identity.”
- **Do not claim:** “The model is highly accurate,” “production-ready,” or
  “reduces MTTR by a measured percentage” without measured, reproducible
  evidence.

The skipped test requires local PostgreSQL, ChromaDB, and Ollama. Unit and
integration test results are not an RCA accuracy score.

## 8. Questions to Ask the Interviewer

- How does your team measure whether AI-assisted operational workflows improve
  responder decisions?
- What data governance and incident privacy constraints shape your
  evaluation environment?
- Where do you draw the boundary between model suggestions and automated
  actions?
- How are human corrections incorporated into evaluation without treating
  every reviewer action as ground truth?
- What failure modes matter most for your current incident response tooling?

## 9. Preparation Checklist

- Be able to draw the ingestion → retrieval → generation → validation →
  review path without slides.
- Explain the difference between PostgreSQL source records and ChromaDB
  vectors.
- Describe what the validator checks and what it cannot prove.
- Explain why the graph specialists are deterministic nodes, not independent
  LLM agents.
- Distinguish approval metrics from field accuracy and corpus accuracy.
- Disclose that real-corpus accuracy and production readiness are pending.
- Use a clearly labelled hypothetical example rather than presenting
  invented RCA outcomes as measured results.
