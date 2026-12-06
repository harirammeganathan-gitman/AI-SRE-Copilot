# Demo Dataset

These four short log files are synthetic examples for local reviewer
demonstrations. They contain no real incidents, customer data, or production
hostnames. They are demonstration inputs, not labeled ground truth and not a
replacement for the fixture-based benchmark or a real-corpus evaluation.

Use one disposable incident per sample. This keeps uploaded evidence and
retrieval scoped to a single scenario.

## Sample Inventory

| File | Scenario and useful evidence | Suggested source type | Example investigation question | Demonstration and screenshot support |
|---|---|---|---|---|
| [dns_failure.log](../datasets/samples/dns_failure.log) | DNS lookup failure, unresolved hostname, failed checkout requests, and timed-out customer requests. | `application` | Why did DNS resolution fail? | Primary input for the [Reviewer Walkthrough](Reviewer_Walkthrough.md) and [Demo Script](Demo_Script.md). It corresponds to the synthetic DNS captures: [Agentic Investigation](screenshots/07-agentic-investigation.png), [Agent Trace](screenshots/08-agent-trace.png), and [Investigation Details](screenshots/09-investigation-details.png). |
| [disk_full.log](../datasets/samples/disk_full.log) | `No space left on device`, failed transaction-log writes, and storage-related request failures. | `application` | Why could the service not write its transaction log? | Supports the Disk Full scenario in [RCA_Benchmark.md](RCA_Benchmark.md) and a Standard RCA/report walkthrough. No disk-specific screenshot is currently available. |
| [docker_image_pull_failure.log](../datasets/samples/docker_image_pull_failure.log) | Image missing from a registry, `ImagePullBackOff`, blocked deployment, and service impact. | `docker` | Why was the replacement deployment blocked? | Supports the Docker Image Pull Failure scenario in [RCA_Benchmark.md](RCA_Benchmark.md) and a Standard RCA/report walkthrough. No image-pull-specific screenshot is currently available. |
| [oom_failure.log](../datasets/samples/oom_failure.log) | `OOMKilled`, memory-limit termination, pod restart, and failed requests during restart. | `kubernetes` | Why did the worker restart and interrupt requests? | Supports the OOM Failure scenario in [RCA_Benchmark.md](RCA_Benchmark.md) and a Standard RCA/report walkthrough. No OOM-specific screenshot is currently available. |

## Using the Samples

1. Follow the [README local setup](../README.md#13-local-setup) and confirm
   PostgreSQL, ChromaDB, Ollama, the API, and Streamlit are ready.
2. In **Upload Logs**, create a disposable incident for the scenario, select
   the corresponding file above, choose its suggested source type, and select
   **Upload and process**.
3. Open **Incident Investigation**, select that incident, enter the example
   question, and choose **Standard RCA** or **Agentic Investigation**.
4. Review the report and its source citations. For the DNS scenario, the
   [captured Agentic Investigation](screenshots/07-agentic-investigation.png),
   [trace](screenshots/08-agent-trace.png), and
   [details](screenshots/09-investigation-details.png) provide reviewer
   references; a live run may vary with retrieval and model output.
5. To inspect persistence and audit details, open **RCA Reports**, select the
   saved report, and download its JSON.

The sample files do not run the benchmark harness automatically and do not
guarantee a particular RCA, severity, validation score, or recommendation.
Benchmark status and evaluation limitations are documented separately in
[RCA_Benchmark.md](RCA_Benchmark.md).
