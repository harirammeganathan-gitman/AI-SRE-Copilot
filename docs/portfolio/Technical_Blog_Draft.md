# Building an Evidence-Grounded SRE Copilot: From RAG to Review

*Draft for a technical engineering blog. Project status and evaluation caveats
are intentionally included; edit for publication voice as needed.*

## The operational problem is not “generate an answer”

When an incident is active, engineers rarely have a clean, self-contained
description of what happened. They have logs, deployment output, metrics, and
partial hypotheses. The challenge is to connect the evidence quickly without
mistaking a plausible explanation for a verified one.

That distinction shaped AI SRE Copilot. The goal was not to put a chat model
behind a textbox and call the result an incident assistant. The goal was to
build a workflow in which evidence retrieval, report generation, validation,
human review, and evaluation each have an explicit role.

AI SRE Copilot is a portfolio prototype, not a production-certified service.
It has deterministic test coverage and review/evaluation features, but
real-corpus quality and production operations still need validation.

## Start with evidence, not the model

Operational logs are uploaded against an incident, normalized, chunked, and
persisted. Each chunk has a stable identifier and source metadata. Ollama
embeddings are indexed in ChromaDB, while PostgreSQL remains the source of
truth for the document and chunk records.

At query time, the system embeds the question, retrieves a bounded set of
candidate vectors, resolves those candidates to PostgreSQL records under the
incident scope, and reranks them using a lightweight lexical/semantic blend.
The configured defaults retrieve 15 candidates and retain 5 after reranking.
The exact score is deliberately simple: 70% lexical overlap and 30% vector
similarity.

Why keep both stores? ChromaDB is useful for similarity search. PostgreSQL is
better suited to authoritative application records, relationships, and
auditable persistence. Treating the vector index as a cacheable retrieval
layer makes source ownership and report history explicit.

## A citation is a claim that must be checked

A prompt can ask a model to cite sources, but the model can still produce
unsupported claims or invalid references. So the generated report is parsed
into a structured schema and sent through an existing RCA validator.

The validator checks that cited sources were retrieved, that evidence is
supported by retrieved excerpts or verified canonical support, that severity
is consistent, and that recommendations and preventive actions are actionable
when the cause is determined. Validation failures can trigger bounded retries.
If retries are exhausted, the system marks and persists a degraded fallback.
If no evidence is available, the report should say that the cause is
undetermined rather than invent one.

This is not a proof of truth. It is a set of explicit checks that catches
classes of inconsistency and preserves what happened for later review.

## Use LangGraph for orchestration, not as a second RCA engine

The project adds an opt-in LangGraph `StateGraph` for dynamic investigation.
The graph retrieves evidence once, then a deterministic Supervisor routes
matching evidence to specialist nodes for DNS, storage, memory, Kubernetes,
security, network, and CI/CD.

The specialists are bounded pattern-matching nodes. They return source-linked
observations; they do not each call a model or vote on the root cause. The
existing RCA service then generates the structured report, and the existing
validator remains responsible for acceptance. This keeps the graph useful for
organizing evidence without creating a competing authority.

The tradeoff is intentional: deterministic routing is less flexible than an
LLM deciding every handoff, but it is easier to reproduce, test, and explain.
It also means the current design should be described as multi-agent
orchestration with specialist graph nodes, not a team of autonomous expert
models.

## Human review is part of the product

Reviewers can approve, reject, or modify a generated RCA and add notes. A
modified RCA is stored as a separate review snapshot. The original report
stays intact, which gives the system a reliable before/after comparison.

Those comparisons power review intelligence and evaluation datasets. For
example, the platform can count how often a reviewer changes severity or
root cause and compare an approved or modified report with a labelled
incident.

There is an important limitation: a rejection without a corrected RCA does
not tell us what the correct answer was. The evaluation service therefore
keeps rejection rates as action metrics but excludes uncorrected rejections
from field-accuracy denominators. This avoids treating “not accepted” as a
known alternative ground truth.

## Evaluation is more than a dashboard

The project includes separate read models for:

- review outcomes and field-level changes;
- a searchable and exportable review dataset;
- ground-truth comparisons for root cause, severity, impact, consequences,
  and recommendation acceptance;
- a curated incident corpus with expected labels;
- LangGraph and GitHub integration activity.

These metrics are computed from persisted reports, review snapshots, corpus
labels, and integration records. They are not fed back into RCA generation or
validation. No claim of production model learning is made.

The current suite reports 332 passed and one skipped test. The skipped
end-to-end test needs local PostgreSQL, ChromaDB, and Ollama. Those results
demonstrate tested software behavior, not RCA accuracy on real incidents. A
reviewed, representative corpus and a documented evaluation protocol are
still needed to make quality claims.

## Turn CI failures into investigation evidence

The v2.0.0 integration accepts signed `workflow_run` and `workflow_job`
events, along with manual imports. A failed run creates an idempotent P3
incident and sends normalized failure context through the existing ingestion
pipeline. Optional log retrieval uses a configured GitHub token and bounded
downloads.

Investigation remains manual by default. If triggered, the CI/CD specialist
looks for test, build, Docker build, and deployment failure signals and then
hands off to the same RCA and validation path. This is a useful example of
extending the platform through an integration boundary instead of
reimplementing its core.

## What I would do next

The main next step is not adding more agents. It is collecting a
representative, permissioned corpus and measuring retrieval and RCA quality
against it. I would define annotation guidance, label ambiguity, split
strategy, and acceptance thresholds before presenting accuracy numbers.

I would also validate migrations and repository SQL against a live PostgreSQL
instance, exercise webhooks and GitHub log downloads against a controlled
repository, and define production requirements for secrets, retention,
telemetry, rate limits, and failure recovery.

The broader lesson is that trustworthy AI engineering is a systems problem.
The model is one component. Retrieval provenance, validation, persistence,
human governance, and honest evaluation determine whether the rest of the
system can be understood and improved.
