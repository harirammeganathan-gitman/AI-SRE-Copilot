# RCA Engine

## Overview

The RCA engine coordinates incident-scoped retrieval, deterministic
classification, structured LLM generation, evidence validation, retry handling,
and report persistence. It is designed to return evidence-grounded findings or
explicit uncertainty rather than inventing a root cause when evidence is weak.

## RCA Pipeline

```mermaid
flowchart TD
    LOGS[Uploaded operational logs] --> INGEST[Validate and normalize]
    INGEST --> CHUNK[Chunk and retain source metadata]
    CHUNK --> EMBED[Generate embeddings]
    EMBED --> INDEX[(ChromaDB)]
    QUESTION[Incident question] --> RETRIEVE[Incident-scoped retrieval and reranking]
    INDEX --> RETRIEVE
    RETRIEVE --> SOURCES[Resolve source records and construct context]
    SOURCES --> CLASSIFY[Classify known operational patterns]
    CLASSIFY --> GENERATE[Generate structured RCA with Llama 3.1]
    GENERATE --> ENRICH[Apply severity and action guidance]
    ENRICH --> VALIDATE{Validate evidence and report}
    VALIDATE -->|Valid| AUDIT[Record validation support and outcome]
    VALIDATE -->|Invalid, retries remain| RETRY[Retry with validation feedback]
    RETRY --> GENERATE
    VALIDATE -->|Retries exhausted| FALLBACK[Build degraded deterministic report]
    SOURCES -->|No relevant evidence| UNCERTAIN[Return conservative no-evidence report]
    FALLBACK --> AUDIT
    UNCERTAIN --> AUDIT
    AUDIT --> PG[(PostgreSQL report and audit persistence)]
```

## Pipeline Stages

### 1. Log Ingestion

The API validates uploaded log file type, size, and text encoding, associates
the file with an incident, and persists the document record. Invalid uploads
are rejected rather than silently indexed.

### 2. Chunking

Normalized documents are split into retrievable chunks. Chunk metadata retains
source identity and location details so findings can refer back to the
originating file and lines.

### 3. Embeddings

Ollama generates vector embeddings for chunks. The project uses a configurable
embedding model (the current documented default is `nomic-embed-text`); model
and deployment configuration should be recorded when comparing benchmark
runs.

### 4. Retrieval

An incident-specific query searches the vector index and applies the existing
retrieval/reranking flow. The application resolves results to authoritative
source records and constructs a source catalog for generation. Retrieval
quality has not yet been measured with a fixed corpus or hit@k benchmark.

### 5. Classification

Deterministic pattern classifiers nominate known root-cause patterns and
severity guidance from retrieved source content. Canonical evidence
classification also supplies candidate impact and consequence mappings. A
candidate is guidance, not an accepted RCA claim by itself.

### 6. Structured Generation

Llama 3.1 through Ollama generates a structured report constrained by the
question, retrieved sources, and candidate guidance. Model output is treated
as untrusted and may be retried if it fails parsing or validation.

### 7. Canonical Validation

The validator checks cited source identifiers and confirms evidence support
through exact quotes, lexical evidence rules, or verified canonical
root-cause/impact/consequence mappings. It checks evidence categories and
claim consistency; canonical phrasing does not waive source validation.

### 8. Severity Inference

Deterministic severity classification is authoritative when the evidence
supports a known severity. If it is unknown, the engine can use severity
guidance from a verified classifier-backed root-cause candidate. Otherwise,
severity remains unknown. These rules are behaviorally tested, but severity
accuracy has not been measured on a labeled incident corpus.

### 9. Recommendations

The action generator creates recommendations and preventive actions from
recognized root-cause patterns and verified candidates. These are advisory
suggestions for an SRE to assess. No remediation is automatically executed.
When the root cause is undetermined, cause-specific actions are withheld.

### 10. Audit Trail

Validation attempts record attempt number, generated output, failed rules,
failure categories, rejection reasons, and support details (category, support
type, source ID, source quote, and validated claim). Reports and audit
information are persisted with PostgreSQL-backed report history.

### 11. Fallback Behavior

- **No relevant evidence:** return an explicit uncertainty result, unknown
  severity, zero confidence, no evidence claims, and no recommendations.
- **Generation or validation retries exhausted:** create a marked degraded
  result from recognized evidence statements, use deterministic severity, and
  include a limitation describing the fallback.
- **Cause remains uncertain:** do not assert a root cause or issue
  cause-specific recommendations.

Fallback behavior reduces unsupported assertions; it does not guarantee that
every extracted statement or classifier result is correct. Fallback rates and
quality remain unevaluated on real incidents.

## Validation and Evaluation Boundary

Focused deterministic regression tests cover evidence support, citation
handling, severity guidance, action generation, retries, and conservative
fallback behavior. They demonstrate behavior on test fixtures, not measured
real-world root-cause accuracy. See [RCA Benchmark](RCA_Benchmark.md) and
[Known Limitations](Known_Limitations.md).
