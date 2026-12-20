## Easy Tier (1–10)

### 1. Unified LLM API Gateway & Fallback Proxy `AI` `Servers`
Design an OpenAI-compatible HTTP proxy sitting between internal apps and multiple model backends (cloud providers + local Ollama/vLLM servers).
* **Scale & SLOs:** 200 RPS steady, 1,000 RPS burst; proxy overhead < 15ms p99; supports both JSON responses and SSE token streaming.
* **Key Requirements:** Model aliasing (`fast-chat` → provider/model), automatic retry/failover on HTTP `429`/`5xx`, per-key spend tracking, and normalized error schemas.
* **Core Focus:** Connection pooling, upstream health checks, distinguishing pre-first-token failures (retryable) from mid-stream failures (non-retryable), and secret storage.
* **Curveball:** Your primary provider starts hanging for 45 seconds instead of returning `503`. How do you stop slow connections from exhausting gateway worker threads?

### 2. Token-Aware Rate Limiter for an AI API Server `AI` `Servers`
Design a rate-limiting middleware that enforces both **requests per minute (RPM)** and **tokens per minute (TPM)** per API key across stateless API servers.
* **Scale & SLOs:** 5,000 RPS across 10 API instances; limiter check < 5ms p99.
* **Key Requirements:** Support burst allowance, reject requests early when quota is exhausted (`429` + `Retry-After`), and accurately account for input + output tokens.
* **Core Focus:** Token bucket vs. sliding-window counters in Redis/Lua, **pre-flight reservation** using estimated `max_tokens`, and **post-stream reconciliation** (refunding unused tokens after completion).
* **Curveball:** A client opens 50 concurrent streaming requests simultaneously with `max_tokens=4096` when they only have 5,000 TPM remaining.

### 3. Isolated Local Code Execution Sandbox (Judge Harness) `Harnesses` `Servers`
Design a single-node execution service that compiles and runs untrusted code (Python, C, Rust, Java) against multiple test cases and returns structured verdicts (`AC`, `WA`, `TLE`, `MLE`, `CE`, `RE`).
* **Scale & SLOs:** 30 concurrent submissions on a 16-core host; compile-once, execute-many; strict 2s CPU timeout and 256MB memory cap per test case.
* **Key Requirements:** Zero network access, read-only root filesystem, protection against fork bombs and disk-fill loops, and deterministic stdout comparison.
* **Core Focus:** Linux namespaces/cgroups v2 (`bwrap` or rootless containers), `RLIMIT_NPROC`/`RLIMIT_FSIZE`, stdout/stderr byte capping, and bounded worker queues.
* **Curveball:** A Java submission allocates 256MB cleanly on the heap, but JVM startup + metaspace overhead triggers false `MLE`/`TLE` kills.

### 4. Prompt & Golden Dataset Registry Server `AI` `Harnesses`
Design a backend service to version, store, and serve prompt templates, model hyperparameters, and evaluation datasets without redeploying application binaries.
* **Scale & SLOs:** 10,000 reads/sec (prompt fetches), 20 writes/sec; p99 read < 10ms.
* **Key Requirements:** Immutable versions, environment aliases (`dev`, `staging`, `prod`), variable schema validation (`{{user_query}}`), audit logs, and instant rollback.
* **Core Focus:** Relational schema for immutable versions vs. mutable pointers, in-memory SDK caching with ETag/polling or pub-sub invalidation, and canary percentage splits.
* **Curveball:** Someone updates a prompt template in `prod` with a missing variable placeholder that breaks JSON parsing downstream—how do you catch it pre-publish and recover in < 10 seconds?

### 5. Live SSE Streaming Server for Tokens & Build Logs `Servers` `AI`
Design a dedicated streaming server that fans out real-time LLM token streams and live container build/job logs to browser clients over Server-Sent Events (SSE).
* **Scale & SLOs:** 5,000 concurrent open connections; multiple browser tabs watching the same job ID; reconnect recovery within 500ms.
* **Key Requirements:** `Last-Event-ID` replay on dropped Wi-Fi, keepalive heartbeats, backpressure handling for slow clients, and clean stream termination.
* **Core Focus:** Non-blocking async I/O event loop, bounded per-job ring buffer (Redis Streams or in-memory deque), event ID sequencing, and proxy buffering gotchas (`X-Accel-Buffering: no`).
* **Curveball:** A client stalls on a 3G connection and stops reading from its TCP socket while a build outputs 50MB of logs.

### 6. Exact & Semantic Response Cache for LLM Calls `AI` `Servers`
Design a caching layer in front of an LLM server that serves identical prompts via exact lookup and paraphrased prompts via vector similarity.
* **Scale & SLOs:** 1,000 RPS; exact hit < 5ms, semantic hit < 40ms; 10M cached entries with 24-hour TTL.
* **Key Requirements:** Per-tenant isolation, cache-key sensitivity to model version / system prompt / temperature, and tunable similarity threshold (e.g., cosine ≥ 0.96).
* **Core Focus:** Two-tier lookup (SHA-256 hash in Redis → ANN vector index), embedding latency budget, bypassing cache for `temperature > 0` or tool-call turns, and cache invalidation on model upgrades.
* **Curveball:** Two users ask *"What is my order status for #1042?"* and *"What is my order status for #1049?"*—their cosine similarity is 0.99. How do you prevent catastrophic cross-user or wrong-entity cache hits?

### 7. Host Telemetry & Container Monitoring Server `Servers`
Design a lightweight monitoring server + collector daemon that tracks CPU, RAM, GPU VRAM/utilization, open listening ports, and running Docker/local processes with live UI updates.
* **Scale & SLOs:** 1-second polling granularity, 30-day historical retention, < 1% host CPU overhead, sub-second live dashboard updates.
* **Key Requirements:** Process/container lifecycle discovery, threshold alerts, time-series downsampling (1s → 1m → 1h rollups), and safe process actions (restart/stop).
* **Core Focus:** Pull vs. push collector loop, SQLite WAL / time-series ring buffers, downsampling jobs, and separating read-only collectors from privileged control endpoints.
* **Curveball:** A hung container makes `docker inspect` block for 30 seconds, freezing the entire 1-second metrics polling loop.

### 8. Deterministic Benchmark & Regression Eval Harness `Harnesses` `AI`
Design an automated evaluation runner that tests a matrix of `(model, prompt_version)` pairs against 500 golden cases and gates CI merges on quality and latency regressions.
* **Scale & SLOs:** 500 cases × 3 runs (`pass@3`) per PR; complete full suite in < 3 minutes using concurrent workers.
* **Key Requirements:** Pluggable graders (exact match, JSON schema, regex, numeric tolerance), resumable runs on crash, side-by-side diff UI against baseline, and reproducible seeds.
* **Core Focus:** Concurrency control respecting upstream rate limits, idempotent per-case result checkpointing in SQLite/Postgres, and separating deterministic failures from flaky timeouts.
* **Curveball:** 480 of 500 cases succeed, then the runner gets SIGKILLed or hits a rate limit—how do you resume without re-paying for the first 480 LLM calls?

### 9. Reliable Webhook & Async Inference Callback Service `Servers`
Design an outbound webhook delivery service notifying customer servers when async AI jobs (batch embeddings, audio transcription, video generation) finish.
* **Scale & SLOs:** 2,000 webhook deliveries/sec; 99.9% delivery within 30s for healthy endpoints; up to 24 hours of retries for degraded endpoints.
* **Key Requirements:** HMAC-SHA256 payload signatures with replay-timestamp headers, exponential backoff with jitter, dead-letter queue (DLQ), and manual replay API.
* **Core Focus:** Delayed-retry queues, per-destination circuit breakers so one dead customer doesn't clog global workers, SSRF protection against private IPs (`169.254.169.254`, `127.0.0.1`), and idempotency keys.
* **Curveball:** A customer's webhook endpoint takes 25 seconds to respond `200 OK` and silently accepts duplicates when retried.

### 10. Incremental Document Chunking & Indexing Pipeline for RAG `AI` `Harnesses`
Design an ingestion pipeline that watches local directories or S3 uploads (PDFs, Markdown, source code) and keeps a hybrid vector + full-text index fresh.
* **Scale & SLOs:** 100,000 files initially, 500 file edits/min ongoing; newly edited files searchable within 15 seconds.
* **Key Requirements:** Content-hash deduplication, format-aware chunking (AST/headings/tables), batched embedding calls, and clean deletion of stale chunks when a file is edited or removed.
* **Core Focus:** File-to-chunk lineage tracking, atomic swap/tombstoning so queries never see half-indexed files, embedding batching queues, and handling corrupted/password-protected PDFs.
* **Curveball:** A user renames a folder containing 5,000 unchanged files—how do you avoid re-embedding 5,000 files unnecessarily?

---

## Medium Tier (11–20)

### 11. Multi-Tenant Agent Tool-Use Harness (MCP Gateway & Sandbox) `AI` `Harnesses`
Design the orchestration and execution gateway that lets AI agents invoke external tools (shell, SQL database, Git repo, browser, REST APIs) safely across multiple users.
* **Scale & SLOs:** 1,000 concurrent agent sessions; tool-dispatch overhead < 25ms; strict isolation between tenants.
* **Key Requirements:** Dynamic tool discovery (MCP-style schemas), per-tool RBAC & argument policy validation, **human-in-the-loop pause/resume** for destructive tools, and full audit/replay logs.
* **Core Focus:** State machine for pending approvals, ephemeral per-session sandboxes, idempotency tokens for non-read-only tools (preventing double email sends/DB writes on LLM retry), and output truncation/artifact spilling when a tool returns 10MB of stdout.
* **Curveball:** An agent calls `send_invoice`, the external API succeeds, but the network drops before the gateway receives `200 OK`—and the agent immediately retries the tool call.

### 12. High-Throughput LLM Inference Router & Scheduler `AI` `Servers`
Design a control-plane router sitting in front of a heterogeneous GPU cluster (e.g., small models on 16GB/24GB GPUs, large models on A100/H100 nodes running vLLM/SGLang).
* **Scale & SLOs:** 2,000 RPS; interactive chat TTFT < 300ms p95; batch summarization jobs utilize idle GPU capacity without starving chat.
* **Key Requirements:** **Prefix / KV-cache-aware routing** (sending multi-turn chats with shared system prompts to the replica holding that KV cache), priority queues, and replica autoscaling.
* **Core Focus:** Consistent hashing on prompt prefixes + load-aware fallback (power-of-two choices), tracking in-flight token/KV-cache pressure rather than raw request count, and handling long-context (128K token) "head-of-line blocking" requests.
* **Curveball:** One hot multi-turn coding agent sends 64K-token prompts every 3 seconds to the same KV-cache replica, pinning that GPU at 100% VRAM while other replicas sit idle.

### 13. Distributed Code-Evaluation Cluster (Contest & CI Harness) `Harnesses` `Servers`
Scale a local code judge into a distributed cluster handling massive synchronous spikes during coding contests or monorepo CI runs.
* **Scale & SLOs:** 10,000 submissions/min burst; p95 verdict latency < 5 seconds; support custom language images and 100MB hidden test-case bundles.
* **Key Requirements:** Fast cold starts (< 100ms), reproducible CPU/memory metering across heterogeneous worker nodes, and isolation against malicious code.
* **Core Focus:** Pre-warmed microVM/container pools (Firecracker / nsjail), content-addressed test-case caching on worker NVMe disks, Kafka/Redis Streams work distribution, and poison-pill detection for submissions that crash worker daemons.
* **Curveball:** A contest launches at 8:00 PM sharp and 4,000 users submit Rust code simultaneously—`rustc` compilation spikes CPU and starves fast Python runs.

### 14. Programmable Layer-7 Reverse Proxy & Load Balancer `Servers`
Design an L7 reverse proxy and load balancer (Envoy/Nginx-style) for microservices and AI streaming backends with dynamic routing and zero-downtime reloads.
* **Scale & SLOs:** 50,000 RPS per node; proxy latency < 3ms p99; supports HTTP/1.1, HTTP/2, WebSockets, and long-lived SSE streams.
* **Key Requirements:** Dynamic service discovery, active + passive (outlier detection) health checks, EWMA latency-weighted load balancing, and graceful draining on config reload.
* **Core Focus:** Event-driven architecture (`epoll`/`io_uring`), connection pool separation for HTTP/1.1 vs. multiplexed HTTP/2, circuit breaking (max pending requests), and hot-reloading routing tables via atomic pointer swaps without dropping active 10-minute SSE streams.
* **Curveball:** One backend instance starts returning `500 Internal Server Error` in 0.5ms—your "least latency" load balancer interprets it as the fastest node and routes 90% of traffic into the black hole.

### 15. LLM-as-a-Judge & Pairwise Evaluation Platform `AI` `Harnesses`
Design an offline + online evaluation harness that grades open-ended model outputs using rubric-based LLM judges and blind pairwise (A vs. B) Elo tournaments.
* **Scale & SLOs:** 100,000 evaluations/day; bounded cost budget per experiment; reproducible aggregate scores.
* **Key Requirements:** Automatic **position-bias mitigation** (swapping A/B order and checking consistency), multi-judge consensus for borderline cases, human spot-check calibration, and judge result caching.
* **Core Focus:** Directed Acyclic Graph (DAG) workflow execution (generate → blind pair → dual-order judge → aggregate Bradley-Terry/Elo ratings), structured JSON output enforcement with retries, and statistical confidence intervals.
* **Curveball:** Your judge model exhibits a strong verbosity bias, consistently preferring 800-word hallucinated answers over crisp 100-word correct answers. How does the harness detect and measure this?

### 16. Stateful Long-Running AI Coding Agent Runtime `AI` `Harnesses`
Design the server runtime powering autonomous coding agents (like OpenCode / Devin-style workers) that execute multi-step plan → edit → test → fix loops lasting 5 to 60 minutes.
* **Scale & SLOs:** 500 concurrent agent runs; survive server restarts without losing progress; hard caps on dollar cost, tokens, and wall-clock time.
* **Key Requirements:** Durable step-by-step execution log, isolated per-task Git worktree/container state, live event streaming to the user UI, mid-run user steering/cancellation, and context-window compaction.
* **Core Focus:** Durable execution / event-sourced state machine (persisting every LLM turn + tool result before advancing), workspace snapshotting (OverlayFS/Btrfs/git commit checkpoints), loop detection (agent repeating the same failing test 5 times), and zombie container cleanup.
* **Curveball:** A worker host crashes mid-run right after the agent edited 4 files and started `cargo test`—how do you resume cleanly on a different host without corrupting the repo?

### 17. Multi-Tenant Hybrid Search & Retrieval Server (BM25 + Vector + Reranker) `AI` `Servers`
Design a production RAG retrieval service combining lexical search (BM25), dense vector search (HNSW), metadata access-control filtering, and a cross-encoder reranker.
* **Scale & SLOs:** 50M document chunks across 10,000 tenants; 1,500 QPS; p99 < 150ms end-to-end.
* **Key Requirements:** Strict document-level ACL enforcement (a user must never retrieve chunks they lack permission to read), hybrid fusion (Reciprocal Rank Fusion), and real-time permission updates.
* **Core Focus:** Pre-filtering vs. post-filtering in HNSW graphs (why post-filtering breaks recall when a user only has access to 1% of docs), shard partitioning by `tenant_id` (and handling giant enterprise tenants), and parallelizing BM25 + ANN before top-K cross-encoder reranking.
* **Curveball:** An employee is revoked from a confidential folder—permissions must take effect within 1 second even though re-indexing vector shards takes 10 minutes.

### 18. Real-Time Streaming Guardrails & Safety Firewall Proxy `AI` `Servers`
Design an inline security proxy that inspects both incoming prompts (prompt injection, jailbreaks, PII/secret redaction) and outgoing **streamed** tokens (leaked credentials, policy violations, JSON schema adherence).
* **Scale & SLOs:** 3,000 RPS; added TTFT latency < 30ms; must not turn streaming responses back into buffered 10-second waits.
* **Key Requirements:** Deterministic regex/Aho-Corasick scanners + lightweight classifier models, reversible PII tokenization (`john@acme.com` → `[EMAIL_1]` → restored on output), and immediate stream termination on critical violation.
* **Core Focus:** Sliding-window token buffering (holding back only the last *N* tokens so a split API key like `sk-` + `live_9821...` is caught before flushing to the client), parallelizing fast deterministic checks vs. async ML classifiers, and fail-open vs. fail-closed policy modes.
* **Curveball:** A model streams an AWS secret key split across 6 separate SSE chunks—if you flush token-by-token immediately, the secret has already reached the client before the classifier flags it.

### 19. Distributed GPU Batch Job Queue & Worker Orchestrator `Servers` `AI`
Design a task scheduler for heterogeneous GPU workloads (fine-tuning jobs, bulk PDF embedding, image/video generation) running across on-demand and preemptible/spot GPU nodes.
* **Scale & SLOs:** 50,000 queued jobs, 200 GPU workers (varying VRAM: 16GB, 40GB, 80GB); fair scheduling across tenants so one user submitting 20,000 jobs doesn't block everyone else.
* **Key Requirements:** Resource-aware matching (VRAM + model affinity), lease-based heartbeats, graceful spot-preemption checkpointing (2-minute warning), and progress reporting.
* **Core Focus:** Weighted Fair Queuing / Deficit Round Robin across tenants, bin-packing vs. fragmentation on multi-GPU nodes, atomic lease renewal + visibility timeouts to prevent split-brain duplicate execution, and model-weight locality (preferring nodes that already have the 15GB weights on NVMe).
* **Curveball:** A worker loses network contact with the coordinator for 40 seconds while actively training on GPU—its lease expires and the job gets reassigned, then the original worker reconnects and overwrites the latest checkpoint.

### 20. Shadow Traffic & Canary Replay Harness for Server / Model Migrations `Harnesses` `Servers`
Design a live traffic-mirroring and comparison harness to safely migrate a production inference API from Model A (or Server v1) to Model B (or Server v2) with zero user-facing risk.
* **Scale & SLOs:** 10,000 prod RPS with configurable 1%–25% shadow sampling; < 1ms impact on production response path.
* **Key Requirements:** Asynchronous non-blocking mirroring, PII scrubbing before storing replay logs, automated diffing (HTTP status, latency p50/p99, JSON schema validity, semantic similarity), and automated canary rollback triggers.
* **Core Focus:** Fire-and-forget async sidecar/proxy mirroring with strict drop-on-overload backpressure, handling **stateful / non-idempotent** writes safely (why you cannot blindly replay `POST /charge` or mutating tool calls), deterministic session stickiness, and automated anomaly gating.
* **Curveball:** The candidate model is 40% slower under 10% shadow traffic—your shadow queue fills up. How do you guarantee the shadow pipeline sheds load silently without adding a single millisecond to production traffic?

