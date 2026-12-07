# Agentic Investigation Demo

## What Is Agentic Investigation?

Agentic Investigation is an opt-in workflow that coordinates the existing
incident RCA pipeline through a LangGraph `StateGraph`. It retrieves evidence,
routes matching patterns to one or more focused specialists, and then hands
the evidence and existing classifier candidates to RCA generation and
validation.

This is a prototype, not a set of autonomous LLM agents. The Supervisor and
specialists are deterministic application code. The existing RCA generation
stage is the only stage that calls the configured Ollama chat model. The RCA
engine, validator, audit, retrieval, and persistence remain authoritative.

## How LangGraph Is Used

LangGraph holds a typed `InvestigationState` for one run and transitions it
through bounded nodes. After retrieval, the Supervisor evaluates the existing
classifier results and source excerpts to choose specialists:

| Specialist | Matched evidence |
|---|---|
| DNS Agent | DNS lookup failure, unresolved hostname, NXDOMAIN |
| Storage Agent | No space/ENOSPC, full volumes, disk or volume utilization signals |
| Memory Agent | OOMKilled, OutOfMemoryError, heap or memory exhaustion |
| Kubernetes Agent | CrashLoopBackOff, ImagePullBackOff, pod lifecycle failures |
| Security Agent | Expired certificates, TLS handshake or certificate validation failures |
| Network Agent | Connection refused, connection timeout, connectivity failures |

Selected specialists run sequentially in the stable order shown above. A
specialist returns matched findings with source chunk IDs; it does not assert
the final root cause. When no specialist matches, the Supervisor proceeds
directly to RCA. A validator rejection can return to generation while attempts
remain; after the limit, the existing degraded fallback is used and validated.
Empty evidence follows the existing conservative result path.

The state includes `participating_agents`, `agent_findings`,
`routing_decision`, and `investigation_summary` in addition to incident,
retrieval, RCA, validation, and append-only `agent_trace` fields. State is
in-memory only; the graph adds no checkpoint store or persistence schema.

## Agent Responsibilities

| Agent | Responsibilities | Inputs | Outputs / handoff |
|---|---|---|---|
| **Supervisor Agent** | Select matching specialists and coordinate bounded transitions, retries, fallback, and finalization. | Retrieved excerpts, existing classifier patterns, stage, attempt count. | Routing decision and trace entries. |
| **Retriever Agent** | Search incident-scoped knowledge using existing RAG. | Incident ID and investigation question. | Retrieved chunks and source metadata. |
| **DNS Agent** | Find DNS lookup, hostname resolution, and NXDOMAIN signals. | Retrieved source excerpts. | DNS findings linked to source chunk IDs. |
| **Storage Agent** | Find storage exhaustion and disk/volume utilization signals. | Retrieved source excerpts. | Storage findings linked to source chunk IDs. |
| **Memory Agent** | Find OOM and heap/memory exhaustion signals. | Retrieved source excerpts. | Memory findings linked to source chunk IDs. |
| **Kubernetes Agent** | Find pod lifecycle and image-pull failures. | Retrieved source excerpts. | Kubernetes findings linked to source chunk IDs. |
| **Security Agent** | Find TLS and certificate failures. | Retrieved source excerpts. | Security findings linked to source chunk IDs. |
| **Network Agent** | Find connection and connectivity failures. | Retrieved source excerpts. | Network findings linked to source chunk IDs. |
| **RCA Agent** | Reuse the existing prompt, Ollama client, structured parsing, severity/action enrichment, and conservative fallback. | Question, retrieved evidence, classifier candidates, and optional validation correction. | Structured RCA draft, or the existing no-evidence/degraded result. |
| **Validator Agent** | Call the existing RCA validator and record support or rejection details. | Draft, retrieved sources, and classifier candidates. | Validation support and audit attempt; accepted reports proceed to finalization, rejected drafts return to the Supervisor. |

Finalization is a graph node that saves the report through the existing report
repository. It is not an additional agent.

## Example Agent Trace

Example trace for retrieved DNS and Kubernetes evidence:

```text
Supervisor started
Retriever found 5 chunks
Supervisor selected: DNS Agent, Kubernetes Agent
DNS Agent completed: Matched retrieved evidence: NXDOMAIN [chunk-dns]
Kubernetes Agent completed: Matched retrieved evidence: CrashLoopBackOff [chunk-k8s]
RCA Agent generated a draft
Validator passed
Supervisor finalized the investigation
```

Actual specialist selection and findings depend on retrieved evidence; traces
may also show validation retries, no-evidence results, or degraded fallback.
The example illustrates routing shape and is not a claim of a live captured run.

## API Demonstration

The opt-in endpoint is `POST /api/v1/investigate-agentic`. It accepts
`incident_id` and `question`; the response contains `rca`, `agent_trace`,
`validation_result`, `participating_agents`, `agent_findings`,
`detected_patterns`, `routing_decision`, and `investigation_summary`. In
Streamlit, open **Incident Investigation**, select **Agentic Investigation**,
and run the investigation. The page displays the participants, findings and
source IDs, routing decision, summary, trace, and the existing RCA details.
See the [Reviewer Walkthrough](Reviewer_Walkthrough.md).

## Demonstration Screenshots

These are the captured synthetic DNS run and its reviewer-facing output:

![Completed Agentic Investigation](screenshots/07-agentic-investigation.png)

![Agent Trace](screenshots/08-agent-trace.png)

![Investigation Details](screenshots/09-investigation-details.png)

The [LangGraph workflow diagram](screenshots/14-langgraph-workflow.png)
shows the graph stages and bounded retry/fallback paths.

## Scope and Limitations

- The graph reuses existing RCA generation, retrieval, classifiers, validator,
  audit objects, and persistence; it does not replace them.
- Specialist findings are evidence matches, not new RCA conclusions. Existing
  RCA validation remains responsible for accepting or rejecting report claims.
- The trace is an orchestration aid, not model chain-of-thought and not a
  durable audit record.
- Only the generation stage calls an LLM; this is not multi-model
  collaboration.
- The graph is exercised with deterministic tests. Real-corpus accuracy,
  agentic workflow latency, and production deployment are not certified.
- RCA findings and recommendations remain advisory and require human review.
