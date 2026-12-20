"""Generate and self-verify data/4son_system_design_20.json from System Design 20."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
OUT_PATH = PROJECT_ROOT / "data" / "4son_system_design_20.json"


def _starter_templates(task_title: str, io_hint: str) -> dict[str, dict[str, str]]:
    return {
        "python": {
            "starter_code": (
                f"# {task_title}\n"
                f"# {io_hint}\n"
                "import sys\n\n"
                "def solve() -> None:\n"
                "    data = sys.stdin.read().strip().splitlines()\n"
                "    if not data:\n"
                "        return\n"
                "    # TODO: implement core mechanism\n"
                "    pass\n\n"
                "if __name__ == '__main__':\n"
                "    solve()\n"
            )
        },
        "c": {
            "starter_code": (
                f"// {task_title}\n"
                f"// {io_hint}\n"
                "#include <stdio.h>\n"
                "#include <stdlib.h>\n"
                "#include <string.h>\n\n"
                "int main(void) {\n"
                "    // TODO: read from stdin and print result to stdout\n"
                "    return 0;\n"
                "}\n"
            )
        },
        "rust": {
            "starter_code": (
                f"// {task_title}\n"
                f"// {io_hint}\n"
                "use std::io::{self, Read};\n\n"
                "fn main() {\n"
                "    let mut input = String::new();\n"
                "    io::stdin().read_to_string(&mut input).unwrap();\n"
                "    // TODO: implement core mechanism\n"
                "}\n"
            )
        },
        "java": {
            "starter_code": (
                f"// {task_title}\n"
                f"// {io_hint}\n"
                "import java.io.*;\n"
                "import java.util.*;\n\n"
                "public class Main {\n"
                "    public static void main(String[] args) throws Exception {\n"
                "        BufferedReader br = new BufferedReader(new InputStreamReader(System.in));\n"
                "        // TODO: implement core mechanism\n"
                "    }\n"
                "}\n"
            )
        },
    }


def _starter_doc(title: str, scale_hint: str, curveball: str) -> str:
    return (
        f"# {title}\n\n"
        "## 1. Requirements & Scope\n"
        "- Functional:\n"
        "- Non-Functional:\n\n"
        "## 2. Scale & Capacity Math\n"
        f"- Target: {scale_hint}\n"
        "- Bandwidth / Memory / Storage:\n\n"
        "## 3. API & Data Model\n"
        "- Key endpoints & schemas:\n\n"
        "## 4. High-Level Architecture & Data Flow\n"
        "- Core components & failure isolation:\n\n"
        "## 5. Curveball & Trade-offs\n"
        f"> Curveball: {curveball}\n\n"
        "- Mitigation:\n"
    )


def _node(
    nid: str,
    ntype: str,
    label: str,
    subtitle: str,
    x: int,
    y: int,
    color: str = "violet",
) -> dict[str, Any]:
    return {
        "id": nid,
        "type": ntype,
        "label": label,
        "subtitle": subtitle,
        "x": x,
        "y": y,
        "color": color,
    }


def _edge(
    eid: str,
    src: str,
    dst: str,
    label: str = "",
    style: str = "solid",
    bidirectional: bool = False,
) -> dict[str, Any]:
    return {
        "id": eid,
        "source": src,
        "target": dst,
        "label": label,
        "style": style,
        "bidirectional": bidirectional,
    }


def build_problems() -> list[dict[str, Any]]:
    problems: list[dict[str, Any]] = [
        # ------------------------------------------------------------------ 1
        {
            "number": 1,
            "slug": "unified-llm-api-gateway-fallback-proxy",
            "title": "Unified LLM API Gateway & Fallback Proxy",
            "difficulty": "Easy",
            "domains": ["AI", "Servers"],
            "topics": ["API Gateway", "Failover", "SSE Streaming", "Circuit Breaker"],
            "summary": "Design an OpenAI-compatible HTTP proxy routing internal apps across cloud LLM providers and local Ollama/vLLM backends with streaming and automatic failover.",
            "scale_specs": [
                {"label": "Steady Load", "value": "200 RPS", "detail": "1,000 RPS burst"},
                {"label": "Proxy Overhead", "value": "< 15ms p99", "detail": "added latency"},
                {"label": "Protocols", "value": "JSON + SSE", "detail": "token streaming"},
            ],
            "description_md": (
                "Internal services call many different LLMs (cloud APIs plus self-hosted Ollama/vLLM servers), each with "
                "different schemas, error codes, and outage patterns. Your goal is to design a **single OpenAI-compatible "
                "HTTP proxy** that decouples application code from specific vendors while staying fast under streaming load.\n\n"
                "Every request passes through alias resolution, upstream selection, circuit-breaker checks, spend metering, "
                "and response normalization—without buffering SSE streams in memory."
            ),
            "requirements": {
                "functional": [
                    "Model aliasing (e.g. `fast-chat` -> ordered fallback chain of provider/model targets)",
                    "Automatic retry & failover on pre-first-token HTTP `429` and `5xx` errors",
                    "Per-API-key token/dollar spend tracking and quota attribution",
                    "Normalized OpenAI-compatible response & error JSON schema across heterogeneous backends",
                ],
                "non_functional": [
                    "Proxy overhead strictly `< 15ms` at p99 for both JSON and SSE responses",
                    "Sustain `200 RPS` steady and `1,000 RPS` burst without exhausting worker pools",
                    "Zero credential leakage; encrypted upstream API keys at rest and scrubbed logs",
                ],
            },
            "core_focus": [
                {"title": "Connection Pooling & Timeouts", "detail": "Separate connect timeout, TTFB (first-token) timeout, and inter-chunk idle timeout per upstream pool."},
                {"title": "Pre-First-Token vs. Mid-Stream Failures", "detail": "Pre-first-token 429/5xx is safely retryable on fallback; once SSE bytes reach the client, fail cleanly instead of stitching two models."},
                {"title": "Upstream Health & Circuit Breaking", "detail": "Passive error/timeout sliding window per provider with half-open probe traffic to prevent cascading stalls."},
                {"title": "Secret & Spend Isolation", "detail": "Virtual internal keys mapped to KMS/vault-backed provider secrets; async usage ledger decoupled from request path."},
            ],
            "curveball_md": (
                "Your primary cloud provider starts **hanging for 45 seconds** instead of returning `503`. "
                "How do you stop slow connections from exhausting gateway worker threads and cascading into a total outage?"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    App[\"Internal Apps\"] -->|\"POST /v1/chat\\n(fast-chat)\"| GW[\"LLM Gateway Proxy\"]\n"
                "    GW --> Alias[\"Alias & Policy\\nResolver\"]\n"
                "    Alias --> CB{\"Circuit Breaker\\n& TTFB Guard\"}\n"
                "    CB -->|\"Primary\"| Cloud[\"Cloud LLM API\"]\n"
                "    CB -.->|\"Fallback on 429/5xx\\nor TTFB timeout\"| Local[\"Local vLLM / Ollama\"]\n"
                "    GW -.->|\"Async usage event\"| Ledger[(\"Spend Ledger\")]"
            ),
            "mermaid_reference": (
                "sequenceDiagram\n"
                "    participant C as Client App\n"
                "    participant G as Async Gateway (epoll/tokio)\n"
                "    participant P1 as Primary Provider\n"
                "    participant P2 as Fallback vLLM\n"
                "    C->>G: POST /v1/chat/completions (stream=true)\n"
                "    G->>P1: Forward (connect<=1s, TTFB<=2.5s, cap=100 inflight)\n"
                "    Note over P1: Hangs 45s\n"
                "    G--xP1: Cancel at TTFB=2.5s & trip half-open breaker\n"
                "    G->>P2: Failover before any byte sent to client\n"
                "    P2-->>G: SSE chunk 1..N\n"
                "    G-->>C: Stream SSE tokens (zero buffering)\n"
                "    Note over G: Emit async spend event on stream close"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Non-blocking Async Runtime:** Use an event-driven proxy (`tokio`/`hyper`, Go `net/http`, or async Python `httpx` with bounded pools) so hung sockets consume a few KB instead of OS threads.\n"
                "2. **Three Distinct Timeouts:** `connect_timeout` (~500ms–1s), `ttfb_timeout` (~2–4s for chat), and `stream_idle_timeout` (~10–15s between SSE chunks). Never use one huge global timeout.\n"
                "3. **Per-Provider Bulkheads + Circuit Breakers:** Cap max in-flight requests per upstream (`semaphore`) and trip the circuit breaker on slow TTFB or consecutive 5xx/429s.\n"
                "4. **Retry Boundary:** Buffer zero tokens once the first SSE delta is flushed. Retry/failover is only valid **before** status `200` + first chunk is committed to the caller.\n\n"
                "### Curveball Answer (45s Hang)\n"
                "- Enforce a strict **TTFB timeout (e.g., 3s)** and **per-upstream concurrency bulkhead** (semaphore).\n"
                "- Cancel timed-out upstream sockets immediately, count timeouts as failures toward the provider's circuit breaker, and route subsequent requests straight to the fallback provider while running a single periodic health probe."
            ),
            "hints": [
                "Separate OS thread pools from socket I/O—what happens if 200 RPS hang for 45s (200 * 45 = 9,000 open sockets)?",
                "Think about the exact moment a streaming request stops being idempotent/retryable from the client's perspective.",
                "Use per-provider concurrency caps (bulkheads) + TTFB timeouts + circuit breaker states (Closed / Open / Half-Open).",
            ],
            "rubric": [
                {"id": "r1", "category": "Routing", "text": "Model alias table with ordered fallback chain & normalized response/error adapter"},
                {"id": "r2", "category": "Streaming", "text": "Distinguished pre-first-token retryable errors from mid-stream non-retryable failures"},
                {"id": "r3", "category": "Resilience", "text": "Split timeouts (connect, TTFB, idle) + per-provider concurrency bulkhead against 45s hangs"},
                {"id": "r4", "category": "Health", "text": "Circuit breaker (Closed/Open/Half-Open) with passive failure detection"},
                {"id": "r5", "category": "Metering", "text": "Async per-key spend tracking & secure vault-backed secret resolution"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "client", "Internal Apps", "200–1k RPS", 40, 120, "sky"),
                    _node("n2", "gateway", "LLM API Gateway", "<15ms · SSE", 240, 120, "violet"),
                    _node("n3", "llm", "Cloud Provider", "Primary", 470, 50, "amber"),
                    _node("n4", "llm", "Local vLLM", "Fallback", 470, 185, "emerald"),
                    _node("n5", "database", "Spend Ledger", "Per-key usage", 240, 260, "slate"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "OpenAI API", "solid"),
                    _edge("e2", "n2", "n3", "Primary (TTFB guard)", "solid"),
                    _edge("e3", "n2", "n4", "Failover 429/5xx", "dashed"),
                    _edge("e4", "n2", "n5", "Async metering", "dotted"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Fallback Router & Circuit Breaker\n"
                "Implement the gateway's **upstream routing & circuit-breaker decision engine** in Python, C, Rust, or Java.\n\n"
                "**Input Format (stdin):**\n"
                "- Line 1: `B T C` — number of backends `B`, failure threshold `T` to trip breaker, cooldown seconds `C`.\n"
                "- Next `B` lines: `<backend_name>` in fallback priority order.\n"
                "- Next line: `Q` — number of events.\n"
                "- Next `Q` lines, each one of:\n"
                "  - `REQ <ts> <outcomes...>` — incoming request at integer timestamp `ts`, followed by `B` outcome tokens for each backend if attempted (`OK`, `429`, `503`, `TIMEOUT`, `MID_STREAM`).\n"
                "    - Skip any backend whose breaker is open (`ts < open_until[b]`).\n"
                "    - On `OK`: reset `fails[b]=0` and print `ROUTE <backend_name>`.\n"
                "    - On `429`, `503`, or `TIMEOUT`: increment `fails[b]`; if `fails[b] >= T`, set `open_until[b] = ts + C` and `fails[b] = 0`; then **fail over** to the next eligible backend.\n"
                "    - On `MID_STREAM`: bytes were already flushed — **do NOT fail over**; increment `fails[b]` (tripping breaker if `>= T`) and print `ABORT <backend_name>`.\n"
                "    - If no backend succeeds/aborts, print `FAIL_ALL`.\n\n"
                "**Example Input:**\n"
                "```\n2 2 10\nopenai\nvllm\n4\nREQ 1 TIMEOUT OK\nREQ 2 TIMEOUT OK\nREQ 5 OK OK\nREQ 12 OK OK\n```\n"
                "**Example Output:**\n"
                "```\nROUTE vllm\nROUTE vllm\nROUTE vllm\nROUTE openai\n```"
            ),
            "test_cases": [
                {
                    "case_name": "TTFB timeout trips breaker then recovers",
                    "input_data": "2 2 10\nopenai\nvllm\n4\nREQ 1 TIMEOUT OK\nREQ 2 TIMEOUT OK\nREQ 5 OK OK\nREQ 12 OK OK\n",
                    "expected_output": "ROUTE vllm\nROUTE vllm\nROUTE vllm\nROUTE openai",
                    "is_sample": True,
                },
                {
                    "case_name": "Mid-stream failure must not failover",
                    "input_data": "2 2 10\nopenai\nvllm\n3\nREQ 1 MID_STREAM OK\nREQ 2 429 OK\nREQ 3 OK OK\n",
                    "expected_output": "ABORT openai\nROUTE vllm\nROUTE vllm",
                    "is_sample": True,
                },
                {
                    "case_name": "All backends unavailable",
                    "input_data": "2 1 5\nprimary\nbackup\n3\nREQ 0 503 429\nREQ 2 OK OK\nREQ 5 OK 503\n",
                    "expected_output": "FAIL_ALL\nFAIL_ALL\nROUTE primary",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 2
        {
            "number": 2,
            "slug": "token-aware-rate-limiter-ai-api",
            "title": "Token-Aware Rate Limiter for an AI API Server",
            "difficulty": "Easy",
            "domains": ["AI", "Servers"],
            "topics": ["Rate Limiting", "Redis Lua", "Streaming", "Quota Management"],
            "summary": "Design a distributed RPM + TPM rate-limiting middleware across stateless API servers with pre-flight token reservation and post-stream reconciliation.",
            "scale_specs": [
                {"label": "Throughput", "value": "5,000 RPS", "detail": "10 stateless API nodes"},
                {"label": "Check Latency", "value": "< 5ms p99", "detail": "Redis Lua atomic"},
                {"label": "Dimensions", "value": "RPM + TPM", "detail": "burst + reconciliation"},
            ],
            "description_md": (
                "Standard request-count rate limiters fail for LLM APIs because one request might consume **20 tokens** while "
                "another consumes **16,000 tokens**. You need a shared rate limiter across 10 stateless API instances that enforces "
                "both **Requests Per Minute (RPM)** and **Tokens Per Minute (TPM)** per API key.\n\n"
                "Because output token length is unknown until streaming finishes, the limiter must reserve an estimate up front "
                "and refund unused tokens once generation ends."
            ),
            "requirements": {
                "functional": [
                    "Enforce both RPM and TPM budgets atomically per API key with configurable burst",
                    "Reject exhausted keys immediately with HTTP `429` and accurate `Retry-After` header",
                    "Support pre-flight token reservation (`prompt_tokens + max_tokens`) and post-stream refund",
                    "Cap concurrent in-flight token reservations to stop simultaneous-burst bypasses",
                ],
                "non_functional": [
                    "Limiter decision overhead `< 5ms` p99 at `5,000 RPS` across 10 API instances",
                    "No race conditions under simultaneous parallel requests from the same key",
                    "Graceful degradation if Redis experiences brief spikes (local fallback / fail-open policy)",
                ],
            },
            "core_focus": [
                {"title": "Atomic Redis Lua Scripts", "detail": "Check-and-deduct both RPM and TPM buckets in a single round trip so concurrent requests cannot race past limits."},
                {"title": "Pre-Flight Reservation", "detail": "Count input tokens via fast local tokenizer + reserve `min(max_tokens, cap)` before calling the LLM."},
                {"title": "Post-Stream Reconciliation", "detail": "On completion or client disconnect, refund `reserved - actual_output_tokens` back into the bucket (clamped to capacity)."},
                {"title": "Concurrency & Lease Expiry", "detail": "Track in-flight reservations with TTL so crashed API nodes never permanently leak TPM quota."},
            ],
            "curveball_md": (
                "A client opens **50 concurrent streaming requests simultaneously**, each with `max_tokens=4096`, "
                "when they only have **5,000 TPM** remaining. How do you prevent all 50 from slipping past the check before tokens finish?"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Client[\"API Client\\n(50 concurrent reqs)\"] --> API[\"Stateless API Server\\n(1 of 10)\"]\n"
                "    API -->|\"1. Pre-flight Lua\\n(RPM + est TPM)\"| Redis[(\"Redis Cluster\\nAtomic Buckets\")]\n"
                "    Redis -->|\"Denied\"| R429[\"HTTP 429\\n+ Retry-After\"]\n"
                "    Redis -->|\"Reserved\"| LLM[\"LLM Backend\\n(SSE Stream)\"]\n"
                "    LLM -->|\"2. Stream done\\n(actual tokens)\"| API\n"
                "    API -.->|\"3. Refund unused\\ntokens\"| Redis"
            ),
            "mermaid_reference": (
                "sequenceDiagram\n"
                "    participant C as Client (50 parallel)\n"
                "    participant S as API Server\n"
                "    participant R as Redis Lua (Single-threaded)\n"
                "    participant M as Model Server\n"
                "    C->>S: Req #1..50 (prompt=200, max_tokens=4096)\n"
                "    S->>R: EVAL reserve(key, req=1, est=4296)\n"
                "    Note over R: Req #1 reserves 4296 (rem=704) -> ALLOW\n"
                "    Note over R: Req #2..50 need 4296 > 704 -> 429!\n"
                "    R-->>S: Req #1 ALLOW (lease_id), Req #2..50 DENY\n"
                "    S->>M: Stream Req #1 (actual total=650)\n"
                "    S->>R: EVAL reconcile(key, lease_id, refund=3646)\n"
                "    Note over R: Bucket refilled safely (clamped to max TPM)"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Dual Token Bucket in Redis Lua:** Store `rpm_tokens`, `tpm_tokens`, and `last_refill_ms` in a single Redis hash per API key. A single `EVALSHA` script refills both buckets linearly and checks `rpm >= 1 && tpm >= est_tokens` atomically.\n"
                "2. **Pre-Flight Reservation + Lease ID:** Deduct `prompt_tokens + max_tokens` *before* dispatching upstream. Store a short-TTL reservation record so crashes auto-expire.\n"
                "3. **Post-Stream Reconciliation:** When the SSE stream ends (or aborts), compute `refund = max(0, reserved - actual_used)` and credit back `min(tpm_capacity, tpm_tokens + refund)` in Lua.\n"
                "4. **Retry-After Computation:** Return `ceil(max(deficit_rpm / rpm_rate, deficit_tpm / tpm_rate))` so well-behaved SDKs back off accurately.\n\n"
                "### Curveball Answer (50 Concurrent Requests)\n"
                "- Because Redis executes Lua scripts **atomically and single-threaded**, Request #1 immediately reserves `prompt + 4096` tokens from the 5,000 TPM budget.\n"
                "- Requests #2–#50 see only `~700` remaining TPM and are **instantly rejected with `429`**—zero race window and zero over-billing. Optionally enforce a per-key `max_concurrent_streams` semaphore too."
            ),
            "hints": [
                "Why does post-request accounting fail completely against 50 parallel streaming requests?",
                "How do you avoid losing TPM quota permanently if an API server crashes mid-stream before reconciling?",
                "Remember to clamp refunded tokens to the bucket's max capacity so refunds never mint infinite burst!",
            ],
            "rubric": [
                {"id": "r1", "category": "Atomicity", "text": "Atomic Redis Lua check-and-deduct covering both RPM and TPM in one round trip"},
                {"id": "r2", "category": "Reservation", "text": "Pre-flight token reservation (prompt + max_tokens) blocking the 50-concurrent burst"},
                {"id": "r3", "category": "Reconciliation", "text": "Post-stream refund of unused tokens clamped to bucket capacity"},
                {"id": "r4", "category": "HTTP UX", "text": "Early 429 rejection with computed Retry-After header"},
                {"id": "r5", "category": "Fault Safety", "text": "Reservation TTL / max-concurrent-streams guard against leaked quota on crash"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "client", "API Clients", "5,000 RPS", 40, 120, "sky"),
                    _node("n2", "ratelimiter", "Rate Limit MW", "10 API Nodes", 240, 120, "violet"),
                    _node("n3", "cache", "Redis Lua", "RPM + TPM <5ms", 240, 260, "rose"),
                    _node("n4", "llm", "Inference Cluster", "SSE Stream", 470, 120, "emerald"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "HTTP / SSE", "solid"),
                    _edge("e2", "n2", "n3", "Reserve / Refund", "solid", True),
                    _edge("e3", "n2", "n4", "Allowed reqs", "solid"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Pre-Flight Token Reservation & Reconciliation\n"
                "Simulate an atomic per-key **RPM + TPM** sliding-window limiter with pre-flight reservation and post-stream token refund.\n\n"
                "**Rules:**\n"
                "- Window size is strictly `60` seconds (`[ts - 59, ts]` inclusive).\n"
                "- Track each accepted request `id` with `(ts, reserved_tokens)`.\n"
                "- `RESERVE <ts> <req_id> <est_tokens>`: first drop any request whose timestamp `<= ts - 60`. Let `used_rpm` = count of active requests in window, `used_tpm` = sum of their current token counts.\n"
                "  - If `used_rpm + 1 <= max_rpm` AND `used_tpm + est_tokens <= max_tpm`, accept, store `(ts, est_tokens)`, and print `ALLOW <rem_rpm> <rem_tpm>`.\n"
                "  - Otherwise reject and print `DENY 429`.\n"
                "- `FINISH <ts> <req_id> <actual_tokens>`: if `req_id` is still in the active window (within 60s of `ts`), update its recorded tokens to `actual_tokens` (refunding unused tokens) and print `RECONCILED <req_id> <refund>` where `refund = reserved - actual_tokens`.\n\n"
                "**Input Format:**\n"
                "- Line 1: `max_rpm max_tpm`\n"
                "- Line 2: `Q`\n"
                "- Next `Q` lines: `RESERVE ...` or `FINISH ...`"
            ),
            "test_cases": [
                {
                    "case_name": "Concurrent burst blocked then unblocked by refund",
                    "input_data": "5 5000\n6\nRESERVE 10 r1 4096\nRESERVE 10 r2 4096\nFINISH 12 r1 600\nRESERVE 13 r2 4096\nRESERVE 70 r3 4500\nRESERVE 73 r3 4500\n",
                    "expected_output": "ALLOW 4 904\nDENY 429\nRECONCILED r1 3496\nALLOW 3 304\nDENY 429\nALLOW 4 500",
                    "is_sample": True,
                },
                {
                    "case_name": "RPM cap reached before TPM cap",
                    "input_data": "2 10000\n4\nRESERVE 0 a 100\nRESERVE 1 b 100\nRESERVE 2 c 100\nRESERVE 60 c 100\n",
                    "expected_output": "ALLOW 1 9900\nALLOW 0 9800\nDENY 429\nALLOW 0 9800",
                    "is_sample": True,
                },
                {
                    "case_name": "Window expiry frees both RPM and TPM",
                    "input_data": "2 1000\n4\nRESERVE 1 x 900\nRESERVE 5 y 200\nRESERVE 61 y 200\nFINISH 62 y 150\n",
                    "expected_output": "ALLOW 1 100\nDENY 429\nALLOW 1 800\nRECONCILED y 50",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 3
        {
            "number": 3,
            "slug": "isolated-local-code-execution-sandbox",
            "title": "Isolated Local Code Execution Sandbox (Judge Harness)",
            "difficulty": "Easy",
            "domains": ["Harnesses", "Servers"],
            "topics": ["Sandboxing", "Linux cgroups", "Multi-Language", "Security"],
            "summary": "Design a single-node execution service compiling and running untrusted Python, C, Rust, and Java code safely with strict CPU/RAM caps and structured verdicts.",
            "scale_specs": [
                {"label": "Concurrency", "value": "30 workers", "detail": "16-core host"},
                {"label": "CPU / Memory", "value": "2s / 256MB", "detail": "per test case"},
                {"label": "Languages", "value": "Py · C · Rs · Jv", "detail": "compile-once, run-many"},
            ],
            "description_md": (
                "Running untrusted user code locally is one of the sharpest isolation challenges in systems engineering. "
                "Your service must accept submissions in **Python, C, Rust, and Java**, compile compiled languages once, "
                "execute against dozens of test cases in isolation, and emit deterministic verdicts (`AC`, `WA`, `TLE`, `MLE`, `CE`, `RE`).\n\n"
                "It must survive adversarial submissions—fork bombs, infinite stdout floods, disk-fill loops, and network exfiltration attempts."
            ),
            "requirements": {
                "functional": [
                    "Compile-once, execute-many pipeline for C (`gcc`), Rust (`rustc`), Java (`javac`), plus direct run for Python",
                    "Structured verdicts (`AC`, `WA`, `TLE`, `MLE`, `CE`, `RE`) with per-case runtime & first-failure diff",
                    "Deterministic whitespace-normalized stdout comparison with capped stderr/stdout capture",
                ],
                "non_functional": [
                    "Zero network access (`CLONE_NEWNET`), read-only rootfs, private ephemeral `/tmp`",
                    "Strict `2s` CPU time and `256MB` memory enforcement without host instability",
                    "30 concurrent submissions on a 16-core host via bounded worker pools (preventing CPU thrash)",
                ],
            },
            "core_focus": [
                {"title": "Linux Isolation Primitives", "detail": "Namespaces (`net`, `pid`, `mnt`, `ipc`), `bwrap` / rootless containers, seccomp-bpf syscall filter, and read-only bind mounts."},
                {"title": "cgroups v2 + rlimits", "detail": "Enforce `memory.max`, `pids.max` (anti-fork-bomb), `cpu.max`, and `RLIMIT_FSIZE` (anti-disk-fill)."},
                {"title": "Output Capping & Process Group Cleanup", "detail": "Stream-cap stdout/stderr at 64KB and `killpg(SIGKILL)` the whole process group on timeout."},
                {"title": "Runtime-Aware Language Budgets", "detail": "Account for JVM startup overhead, `-Xmx` heap vs metaspace/RSS, and separate compile vs execute queues."},
            ],
            "curveball_md": (
                "A completely valid **Java** submission allocates `256MB` cleanly on the heap, but **JVM startup + metaspace + JIT code cache** "
                "pushes total process RSS over 256MB and adds 400ms startup latency—causing false `MLE`/`TLE` kills."
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Sub[\"Submission\\n(Py/C/Rs/Jv)\"] --> Q[\"Bounded Worker\\nQueue\"]\n"
                "    Q --> Comp[\"Compile Stage\\n(Cached Artifact)\"]\n"
                "    Comp -->|\"CE\"| Out[\"Structured Verdict\"]\n"
                "    Comp -->|\"Binary / .class\"| Box[\"Isolated Sandbox\\n(ns + cgroup v2 + seccomp)\"]\n"
                "    Box -->|\"Case 1..N\"| Diff[\"Stdout Diff &\\nResource Meter\"]\n"
                "    Diff --> Out"
            ),
            "mermaid_reference": (
                "flowchart TB\n"
                "    subgraph Host[\"16-Core Judge Host\"]\n"
                "        API[\"Submit API\"] --> CQ[\"Compile Pool (4 workers)\"]\n"
                "        API --> RQ[\"Run Pool (12 pinned cores)\"]\n"
                "        CQ -->|\"LRU Artifact Cache\"| RQ\n"
                "        subgraph SB[\"Per-Case Sandbox (bwrap / cgroup v2)\"]\n"
                "            NS[\"CLONE_NEWNET + PID + RO RootFS\"]\n"
                "            CG[\"pids.max=32 | memory.max | cpu.max\"]\n"
                "            PIPE[\"Capped 64KB stdout/stderr pipe\"]\n"
                "        end\n"
                "        RQ --> SB\n"
                "    end"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Two-Stage Pipeline:** Compile in an isolated temp dir with a generous compile timeout (15–20s), cache artifacts by `(lang, sha256(code))`, then execute test cases with tight per-case limits.\n"
                "2. **Defense-in-Depth Sandbox:** Combine `bwrap`/unshare namespaces (`--unshare-net --unshare-pid --ro-bind / /`), seccomp-bpf, `pids.max` (e.g., 32 for C/Py/Rust, higher for JVM threads), and `RLIMIT_FSIZE`.\n"
                "3. **Bounded Core Pinning:** Never run 30 CPU-bound processes simultaneously on 16 cores; queue excess runs and pin active sandboxes to dedicated cores for stable TLE timing.\n\n"
                "### Curveball Answer (Java RSS & Startup)\n"
                "- Distinguish **user heap cap** (`-Xmx256m`) from **cgroup container RSS cap** (`256MB + JVM overhead allowance`, e.g., +128MB for metaspace/GC/JIT) and pass `-XX:ReservedCodeCacheSize=32m -XX:+UseSerialGC` to minimize JVM thread & RSS bloat.\n"
                "- Add a **language-specific grace multiplier/offset** (e.g., `+500ms` startup grace or measure CPU time via `cgroup cpu.stat` / warm runner) and set `pids.max >= 64` for JVM GC/compiler threads."
            ),
            "hints": [
                "Why is `RLIMIT_AS` (virtual memory) notorious for breaking Java and Rust binaries?",
                "How do you kill orphan child processes spawned right before a TLE?",
                "Compare wall-clock time vs. cgroup `cpu.stat` user+system time under 30 concurrent submissions.",
            ],
            "rubric": [
                {"id": "r1", "category": "Isolation", "text": "Network-disabled namespaces, read-only rootfs, and ephemeral per-run scratch dir"},
                {"id": "r2", "category": "Abuse Guards", "text": "Fork-bomb protection (pids.max), disk cap (RLIMIT_FSIZE), and 64KB stdout truncation"},
                {"id": "r3", "category": "Pipeline", "text": "Compile-once execute-many with artifact caching and bounded worker concurrency"},
                {"id": "r4", "category": "JVM Curveball", "text": "Language-specific RSS/metaspace & startup grace flags (-Xmx, SerialGC, pids headroom)"},
                {"id": "r5", "category": "Cleanup", "text": "Process-group SIGKILL / cgroup.kill ensuring zero zombie processes"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "gateway", "Judge API", "30 concurrent", 40, 120, "violet"),
                    _node("n2", "worker", "Compile Pool", "gcc/rustc/javac", 240, 50, "amber"),
                    _node("n3", "sandbox", "Sandbox Pool", "cgroup v2 + ns", 240, 190, "rose"),
                    _node("n4", "storage", "Artifact Cache", "Compile-once", 460, 120, "emerald"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Build", "solid"),
                    _edge("e2", "n2", "n4", "Store binary", "dashed"),
                    _edge("e3", "n4", "n3", "Run cases 1..N", "solid"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Runtime-Aware Verdict Aggregator\n"
                "Implement the judge's **verdict classifier** with language-specific JVM headroom and first-failure priority.\n\n"
                "**Rules:**\n"
                "- Base limits: `time_limit_ms` and `mem_limit_mb`.\n"
                "- For `java`: add `+500` ms startup grace to `time_limit_ms` and `+128` MB metaspace headroom to `mem_limit_mb`.\n"
                "- For each case `(exit_code, runtime_ms, peak_mb, matched)` in order:\n"
                "  1. If `runtime_ms > eff_time_limit`: case verdict = `TLE`\n"
                "  2. Else if `peak_mb > eff_mem_limit`: case verdict = `MLE`\n"
                "  3. Else if `exit_code != 0`: case verdict = `RE`\n"
                "  4. Else if `matched == 0`: case verdict = `WA`\n"
                "  5. Else: case verdict = `AC`\n"
                "- Stop at the **first non-AC** case (recording how many passed before it). If all pass, overall verdict is `AC` with max `runtime_ms`.\n\n"
                "**Input Format:**\n"
                "- Line 1: `<lang> <time_limit_ms> <mem_limit_mb> <compile_ok>` (`compile_ok` is `1` or `0`)\n"
                "- Line 2: `N` (number of cases; if `compile_ok == 0`, output `CE 0/N 0`)\n"
                "- Next `N` lines: `exit_code runtime_ms peak_mb matched`\n\n"
                "**Output Format:** `<VERDICT> <passed>/<N> <max_runtime_ms>`"
            ),
            "test_cases": [
                {
                    "case_name": "Java succeeds with JVM startup & metaspace grace",
                    "input_data": "java 2000 256 1\n3\n0 2300 340 1\n0 1900 310 1\n0 2450 380 1\n",
                    "expected_output": "AC 3/3 2450",
                    "is_sample": True,
                },
                {
                    "case_name": "Same metrics fail MLE on C",
                    "input_data": "c 2000 256 1\n3\n0 120 180 1\n0 150 290 1\n0 100 100 1\n",
                    "expected_output": "MLE 1/3 150",
                    "is_sample": True,
                },
                {
                    "case_name": "Compile error short-circuits",
                    "input_data": "rust 2000 256 0\n4\n0 0 0 0\n0 0 0 0\n0 0 0 0\n0 0 0 0\n",
                    "expected_output": "CE 0/4 0",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 4
        {
            "number": 4,
            "slug": "prompt-golden-dataset-registry-server",
            "title": "Prompt & Golden Dataset Registry Server",
            "difficulty": "Easy",
            "domains": ["AI", "Harnesses"],
            "topics": ["Config Registry", "Versioning", "Caching", "Rollbacks"],
            "summary": "Design a read-heavy backend service to version, validate, and serve immutable prompt templates and golden eval datasets with environment aliases and instant rollbacks.",
            "scale_specs": [
                {"label": "Read / Write", "value": "10k / 20 RPS", "detail": "500:1 read-heavy"},
                {"label": "Read Latency", "value": "< 10ms p99", "detail": "SDK + edge cache"},
                {"label": "Recovery", "value": "< 10 sec", "detail": "instant alias rollback"},
            ],
            "description_md": (
                "Hardcoding prompts inside application binaries forces slow CI/CD redeploys for every wording tweak. "
                "Design a **Prompt & Golden Dataset Registry** that treats prompt revisions as immutable artifacts while letting "
                "teams safely promote aliases (`dev`, `staging`, `prod`) and run canary percentage splits."
            ),
            "requirements": {
                "functional": [
                    "Immutable prompt versions (`v1`, `v2`, ...) storing template text, model params, and variable schema",
                    "Mutable environment aliases (`dev`, `staging`, `prod`) with canary traffic splits (e.g., 90% v4 / 10% v5)",
                    "Pre-publish validation verifying all `{{placeholders}}` match the declared variable schema",
                    "Full audit log of alias mutations and single-click atomic rollback to any prior version",
                ],
                "non_functional": [
                    "Serve `10,000 reads/sec` at `< 10ms p99` even if the control-plane DB has a brief blip",
                    "Propagation of rollbacks across all app SDKs in `< 10 seconds`",
                    "Deterministic pinning so golden eval datasets reference exact immutable prompt hashes",
                ],
            },
            "core_focus": [
                {"title": "Immutable Versions vs. Mutable Aliases", "detail": "Never UPDATE a version row; promote by atomically updating `(prompt_id, env) -> version_id` inside a transaction with an audit entry."},
                {"title": "Multi-Layer Read Caching", "detail": "In-process SDK cache (ETag / 5s poll or SSE/Redis PubSub invalidation) backed by Redis so DB sees near-zero read load."},
                {"title": "Publish-Time Schema & Contract Gates", "detail": "Parse AST of `{{variables}}`, run dry-run render against golden test fixtures, and validate JSON output contract before moving `prod`."},
                {"title": "Canary Deterministic Hashing", "detail": "Hash `(request_id or user_id, prompt_id) % 100` to assign canary cohorts reproducibly without sticky sessions."},
            ],
            "curveball_md": (
                "Someone updates a prompt template in `prod` with a **missing variable placeholder** that silently breaks downstream JSON parsing. "
                "How do you catch it pre-publish and recover in **< 10 seconds** if a bad prompt still slips through?"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Eng[\"Prompt Editor / CI\"] -->|\"Write (20 RPS)\\nValidate schema\"| Reg[\"Registry Control Plane\"]\n"
                "    Reg --> DB[(\"Postgres\\nversions + aliases + audit\")]\n"
                "    Reg -.->|\"Publish / Rollback\\nPubSub event\"| Bus[\"Invalidation Bus\\n(Redis / SSE)\"]\n"
                "    Bus -.-> SDK[\"App SDK Local Cache\\n(ETag + 5s poll)\"]\n"
                "    Apps[\"App Services\\n(10k RPS reads)\"] -->|\"<1ms local read\"| SDK"
            ),
            "mermaid_reference": (
                "erDiagram\n"
                "    PROMPTS ||--o{ PROMPT_VERSIONS : has_immutable\n"
                "    PROMPTS ||--o{ PROMPT_ALIASES : points_via\n"
                "    PROMPT_VERSIONS ||--o{ ALIAS_AUDIT_LOG : referenced_by\n"
                "    PROMPT_VERSIONS {\n"
                "        uuid id PK\n"
                "        int version_num\n"
                "        text template_md\n"
                "        json required_vars\n"
                "        json model_params\n"
                "        text content_sha256\n"
                "    }\n"
                "    PROMPT_ALIASES {\n"
                "        uuid prompt_id PK\n"
                "        text env PK\n"
                "        int active_version\n"
                "        int canary_version\n"
                "        int canary_pct\n"
                "    }"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Relational Separation:** Keep `prompt_versions` strictly append-only (immutable, content-hashed) and `prompt_aliases` tiny & mutable with an `alias_audit_log`.\n"
                "2. **SDK In-Memory Cache + Push Invalidation:** SDKs serve reads from local RAM (`< 0.1ms`), backed by Redis pub-sub/SSE push invalidation plus a 5s `If-None-Match` ETag fallback poll.\n"
                "3. **Pre-Publish Gate:** Parse every `{{var}}` token from the template, diff against the declared schema (reject missing/unknown vars), and run a lightweight smoke eval against golden fixtures before allowing `prod` alias updates.\n\n"
                "### Curveball Answer (< 10s Recovery)\n"
                "- **Prevent:** Reject alias promotion if template placeholders don't exactly cover the consumer contract's required variables or if structured JSON smoke checks fail.\n"
                "- **Recover in < 10s:** Rollback simply flips `prompt_aliases(env='prod')` back to `v(N-1)` in one SQL `UPDATE`, publishes an invalidation event over SSE/PubSub, and all SDK caches switch within 1–3 seconds (worst-case 5s ETag poll)."
            ),
            "hints": [
                "Why must prompt versions be immutable while environment labels (`prod`) are mutable pointers?",
                "How does 10,000 RPS of reads hit `< 10ms` without scaling Postgres massively?",
                "What if push invalidation drops a message? Pair push with short-interval ETag polling.",
            ],
            "rubric": [
                {"id": "r1", "category": "Data Model", "text": "Append-only immutable versions separated from mutable environment aliases + audit log"},
                {"id": "r2", "category": "Read Scale", "text": "SDK local cache + ETag/PubSub invalidation meeting 10k RPS and <10ms p99"},
                {"id": "r3", "category": "Validation", "text": "Pre-publish {{variable}} schema validation & golden smoke gate"},
                {"id": "r4", "category": "Rollback", "text": "Atomic pointer flip + push invalidation recovering prod in <10 seconds"},
                {"id": "r5", "category": "Canary", "text": "Deterministic percentage traffic split for safe prompt rollouts"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "client", "App SDKs", "10k RPS reads", 40, 120, "sky"),
                    _node("n2", "cache", "SDK / Redis Cache", "ETag + <10ms", 240, 120, "amber"),
                    _node("n3", "registry", "Prompt Registry", "Validate + Alias", 450, 120, "violet"),
                    _node("n4", "database", "Postgres", "Versions + Audit", 450, 260, "emerald"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Read alias", "solid"),
                    _edge("e2", "n3", "n2", "Invalidate on promote", "dashed"),
                    _edge("e3", "n3", "n4", "TXN update", "solid"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Immutable Prompt Registry & Alias Validator\n"
                "Implement the registry's **version publish, variable schema check, alias promotion, and rollback engine**.\n\n"
                "**Commands (stdin):**\n"
                "- Line 1: `Q`\n"
                "- Commands:\n"
                "  - `DEFINE <name> <k> <var1> ... <vark>` — register required variables for prompt `name`.\n"
                "  - `PUBLISH <name> <m> <used1> ... <usedm>` — validate that every required var of `name` is present in `used` (and no undeclared var is used). If valid, create immutable version `v1`, `v2`, ... and print `PUBLISHED <name> v<num>`; else print `INVALID_SCHEMA <name>`.\n"
                "  - `PROMOTE <name> <env> <ver>` — point alias `(name, env)` to existing version `ver` (pushing previous target onto rollback stack) and print `PROMOTED <name> <env> v<ver>`.\n"
                "  - `ROLLBACK <name> <env>` — restore previous version for `(name, env)` and print `ROLLED_BACK <name> <env> v<ver>`, or `NO_PREVIOUS` if none.\n"
                "  - `RESOLVE <name> <env>` — print `RESOLVED <name> <env> v<ver>` or `NOT_FOUND`."
            ),
            "test_cases": [
                {
                    "case_name": "Reject bad schema, promote valid, rollback",
                    "input_data": "7\nDEFINE chat 2 user_query context\nPUBLISH chat 2 user_query context\nPUBLISH chat 1 user_query\nPUBLISH chat 2 context user_query\nPROMOTE chat prod 1\nPROMOTE chat prod 2\nROLLBACK chat prod\n",
                    "expected_output": "PUBLISHED chat v1\nINVALID_SCHEMA chat\nPUBLISHED chat v2\nPROMOTED chat prod v1\nPROMOTED chat prod v2\nROLLED_BACK chat prod v1",
                    "is_sample": True,
                },
                {
                    "case_name": "Resolve unknown env and rollback empty stack",
                    "input_data": "5\nDEFINE sum 1 doc\nPUBLISH sum 1 doc\nRESOLVE sum prod\nPROMOTE sum prod 1\nROLLBACK sum prod\n",
                    "expected_output": "PUBLISHED sum v1\nNOT_FOUND\nPROMOTED sum prod v1\nNO_PREVIOUS",
                    "is_sample": True,
                },
                {
                    "case_name": "Extra undeclared variable rejected",
                    "input_data": "4\nDEFINE qa 1 q\nPUBLISH qa 2 q leaked_var\nPUBLISH qa 1 q\nRESOLVE qa dev\n",
                    "expected_output": "INVALID_SCHEMA qa\nPUBLISHED qa v1\nNOT_FOUND",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 5
        {
            "number": 5,
            "slug": "live-sse-streaming-server-tokens-logs",
            "title": "Live SSE Streaming Server for Tokens & Build Logs",
            "difficulty": "Easy",
            "domains": ["Servers", "AI"],
            "topics": ["SSE Streaming", "Backpressure", "Ring Buffers", "Async I/O"],
            "summary": "Design a dedicated Server-Sent Events hub fanning out real-time LLM tokens and live build logs to thousands of clients with Last-Event-ID replay and slow-client isolation.",
            "scale_specs": [
                {"label": "Open Streams", "value": "5,000 conns", "detail": "multi-tab fan-out"},
                {"label": "Reconnect", "value": "< 500ms", "detail": "Last-Event-ID replay"},
                {"label": "Backpressure", "value": "Bounded RAM", "detail": "slow-client safe"},
            ],
            "description_md": (
                "Both LLM token streams and CI container build logs require low-latency unidirectional streaming from servers "
                "to browsers—including multiple open tabs watching the same job. Unlike WebSockets, **Server-Sent Events (SSE)** "
                "works cleanly over standard HTTP/2, auto-reconnects, and carries a built-in `Last-Event-ID` header.\n\n"
                "Your streaming hub must decouple producers from slow consumers while guaranteeing zero missed events on brief Wi-Fi drops."
            ),
            "requirements": {
                "functional": [
                    "Fan out live token/log events for a `job_id` to multiple concurrent browser subscribers",
                    "Replay missed events on reconnect via HTTP `Last-Event-ID` header",
                    "Periodic `: keepalive` heartbeat comments to keep NATs/load balancers from closing idle streams",
                    "Explicit terminal event (`event: done`) so browsers stop auto-reconnecting cleanly",
                ],
                "non_functional": [
                    "5,000 concurrent open SSE connections per server with low memory footprint",
                    "Reconnect + replay completes in `< 500ms`",
                    "One stalled 3G client must never slow down producers or cause unbounded RAM growth",
                ],
            },
            "core_focus": [
                {"title": "Bounded Ring Buffer / Redis Streams", "detail": "Assign monotonic per-job sequence IDs and retain the last N events (or Redis Stream `MAXLEN ~`) for instant replay."},
                {"title": "Per-Subscriber Bounded Queue", "detail": "Give each subscriber a small fixed queue (e.g., 64KB); if full, disconnect slow client with `resync` rather than blocking the publisher."},
                {"title": "Async Event Loop & HTTP/2", "detail": "Use non-blocking I/O (`epoll`/`kqueue`) and HTTP/2 multiplexing so Chrome's 6-connection-per-domain HTTP/1.1 limit never blocks multi-tab streams."},
                {"title": "Proxy Buffering Pitfalls", "detail": "Emit `Cache-Control: no-cache`, `X-Accel-Buffering: no`, and disable gzip compression on SSE routes so Nginx/Cloudflare flush chunks immediately."},
            ],
            "curveball_md": (
                "A client stalls on a **3G connection** and stops reading from its TCP socket while a container build outputs **50MB of logs**. "
                "How do you prevent that single slow socket from exhausting server RAM or stalling other viewers?"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Prod[\"LLM / Build Worker\"] -->|\"Publish (seq_id)\"| Hub[\"SSE Stream Hub\"]\n"
                "    Hub --> Ring[(\"Per-Job Ring Buffer\\n/ Redis Stream\")]\n"
                "    Hub -->|\"Bounded Q (64KB)\"| Fast[\"Fast Browser Tabs\"]\n"
                "    Hub -.->|\"Queue Full ->\\nDrop & Resync\"| Slow[\"Stalled 3G Client\"]\n"
                "    Slow -.->|\"Reconnect\\nLast-Event-ID\"| Ring"
            ),
            "mermaid_reference": (
                "sequenceDiagram\n"
                "    participant P as Producer (Build/LLM)\n"
                "    participant R as Ring Buffer (cap=1000)\n"
                "    participant H as SSE Hub (Async)\n"
                "    participant C as Browser Client\n"
                "    P->>R: Append (id=101, data=chunk)\n"
                "    R->>H: Fan-out non-blocking\n"
                "    H->>C: id=101, data=chunk\n"
                "    Note over C: Wi-Fi drops at id=101 while producer reaches id=108\n"
                "    C->>H: GET /stream/job1 (Last-Event-ID: 101)\n"
                "    H->>R: Fetch events (102..108)\n"
                "    H-->>C: Replay 102..108 then attach to live tail"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Decoupled Fan-Out:** Producers write sequenced events (`id = 1, 2, ...`) into a bounded ring buffer / Redis Stream (`XADD job:{id} MAXLEN ~ 5000`). Subscribers never block producers.\n"
                "2. **Replay + Live Handoff:** On reconnect with `Last-Event-ID: k`, subscribe to the live channel first, snapshot `k+1..tail` from the ring buffer, deduplicate by `id`, then stream live.\n"
                "3. **Proxy & Browser Hygiene:** Set `Content-Type: text/event-stream`, `X-Accel-Buffering: no`, `Cache-Control: no-cache`, send `: ping\\n\\n` every 15s, and serve over HTTP/2.\n\n"
                "### Curveball Answer (Stalled 3G Client + 50MB Logs)\n"
                "- Give every subscriber a **strictly bounded write queue** (e.g., 256 events or 128KB) and short TCP write timeout (`SO_SNDTIMEO`).\n"
                "- When the queue fills because the client's TCP receive window is zero, **evict/close that slow subscriber** immediately (freeing RAM). When its network recovers, it reconnects with `Last-Event-ID` (or downloads cold log archive from S3/disk if its offset was evicted from the ring)."
            ),
            "hints": [
                "Why does HTTP/1.1 break when a user opens 7 tabs watching SSE streams on the same origin?",
                "What happens if you disable buffering on the app server but forget Nginx's `proxy_buffering`?",
                "How do you prevent an unbounded in-memory queue when a TCP socket stops draining?",
            ],
            "rubric": [
                {"id": "r1", "category": "Replay", "text": "Monotonic event IDs + bounded ring buffer / Redis Stream handling Last-Event-ID"},
                {"id": "r2", "category": "Backpressure", "text": "Per-client bounded queue & slow-consumer eviction protecting RAM on 50MB stalls"},
                {"id": "r3", "category": "Protocol", "text": "SSE headers (X-Accel-Buffering: no), heartbeats, terminal done event, HTTP/2"},
                {"id": "r4", "category": "Race Safety", "text": "Gapless replay-to-live handoff without duplicate or dropped event IDs"},
                {"id": "r5", "category": "Cold Fallback", "text": "Graceful RESYNC / object-store fallback when Last-Event-ID is older than ring retention"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "worker", "LLM / Build Job", "Event producer", 40, 120, "amber"),
                    _node("n2", "stream", "SSE Stream Hub", "5k conns · Async", 250, 120, "violet"),
                    _node("n3", "queue", "Ring Buffer", "Last-Event-ID", 250, 260, "emerald"),
                    _node("n4", "client", "Browser Tabs", "HTTP/2 SSE", 480, 120, "sky"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Publish seq_id", "solid"),
                    _edge("e2", "n2", "n3", "Append / Replay", "solid", True),
                    _edge("e3", "n2", "n4", "Bounded send Q", "solid"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Bounded SSE Ring Buffer & Slow-Client Eviction\n"
                "Implement a per-job **bounded ring buffer** of capacity `K` plus per-client send-queue capacity `M`.\n\n"
                "**Commands (stdin):**\n"
                "- Line 1: `K M Q` — ring capacity `K`, per-client queue cap `M`, number of commands `Q`.\n"
                "- Commands:\n"
                "  - `PUB <payload>` — assign next sequential event ID `1, 2, ...`, append to ring (evicting oldest if size > `K`), and enqueue to every connected client. If a client's pending queue exceeds `M`, disconnect it immediately and print `EVICT <client_id> <event_id>` (in sorted `client_id` order if multiple).\n"
                "  - `SUB <client_id> <last_id>` — subscribe `client_id`:\n"
                "    - If `last_id == 0` and ring has events, or if `last_id` is older than `(oldest_in_ring - 1)` when events were evicted, print `RESYNC <client_id>` if `last_id > 0` and `last_id + 1 < oldest_in_ring`; otherwise replay all ring events with `id > last_id` as `REPLAY <client_id> <count>`.\n"
                "  - `ACK <client_id> <n>` — client drains up to `n` queued events from its pending queue."
            ),
            "test_cases": [
                {
                    "case_name": "Replay on reconnect and evict stalled client",
                    "input_data": "3 2 10\nSUB fast 0\nSUB slow3g 0\nPUB tok1\nPUB tok2\nACK fast 2\nPUB tok3\nPUB tok4\nPUB tok5\nSUB late 3\nSUB veryold 1\n",
                    "expected_output": "REPLAY fast 0\nREPLAY slow3g 0\nEVICT slow3g 3\nEVICT fast 5\nREPLAY late 2\nRESYNC veryold",
                    "is_sample": True,
                },
                {
                    "case_name": "Exact boundary Last-Event-ID replays cleanly",
                    "input_data": "2 5 5\nPUB a\nPUB b\nPUB c\nSUB c1 1\nSUB c2 2\n",
                    "expected_output": "REPLAY c1 2\nREPLAY c2 1",
                    "is_sample": True,
                },
                {
                    "case_name": "Multiple slow clients evicted in alphabetical order",
                    "input_data": "4 1 4\nSUB z_tab 0\nSUB a_tab 0\nPUB m1\nPUB m2\n",
                    "expected_output": "REPLAY z_tab 0\nREPLAY a_tab 0\nEVICT a_tab 2\nEVICT z_tab 2",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 6
        {
            "number": 6,
            "slug": "exact-semantic-response-cache-llm",
            "title": "Exact & Semantic Response Cache for LLM Calls",
            "difficulty": "Easy",
            "domains": ["AI", "Servers"],
            "topics": ["Caching", "Vector Search", "Multi-Tenancy", "Safety"],
            "summary": "Design a two-tier exact (SHA-256) + semantic (ANN vector) LLM cache with strict tenant isolation and entity-mismatch safeguards.",
            "scale_specs": [
                {"label": "Throughput", "value": "1,000 RPS", "detail": "10M cached entries"},
                {"label": "Hit Latency", "value": "<5ms / <40ms", "detail": "exact / semantic"},
                {"label": "Retention", "value": "24h TTL", "detail": "cosine >= 0.96"},
            ],
            "description_md": (
                "LLM inference is expensive and slow, yet production traffic often repeats identical or lightly paraphrased queries. "
                "Design a **two-tier LLM response cache**: Tier 1 serves exact matches in `< 5ms` via Redis hash lookup; "
                "Tier 2 embeds the prompt and runs an approximate nearest neighbor (ANN) search in `< 40ms`.\n\n"
                "The hardest part isn't vector search—it's knowing **when NOT to serve a cache hit** so you never leak private data or wrong entities."
            ),
            "requirements": {
                "functional": [
                    "Tier-1 exact match keyed by `SHA256(tenant_id + model_version + system_prompt + temperature + prompt)`",
                    "Tier-2 semantic lookup returning cached completion only if `cosine >= threshold` (e.g., 0.96)",
                    "Bypass cache automatically when `temperature > 0`, tool calls/functions are active, or `Cache-Control: no-store`",
                    "24-hour TTL eviction and instant namespace invalidation on model or system-prompt upgrades",
                ],
                "non_functional": [
                    "Exact hit `< 5ms` p99; semantic hit `< 40ms` p99 (embedding + ANN + verification)",
                    "Hard per-tenant isolation; zero cross-tenant or wrong-entity response leakage",
                    "Support 10M entries (~15–30GB RAM for 384d quantized vectors + responses)",
                ],
            },
            "core_focus": [
                {"title": "Two-Tier Lookup Pipeline", "detail": "Run SHA-256 Redis GET first (zero embedding cost on exact hits); only call lightweight local embedder (e.g., BGE-small ONNX, ~8ms) on exact miss."},
                {"title": "Entity & Parameter Guardrails", "detail": "Extract structured entities (numbers, order IDs, emails, dates, proper nouns) and require exact entity-signature match before accepting a semantic hit."},
                {"title": "Versioned Cache Namespaces", "detail": "Include `model_id + system_prompt_hash` in both the Redis key prefix and vector metadata filter so upgrades invalidate cleanly with zero scan."},
                {"title": "Bypass & Freshness Rules", "detail": "Skip semantic caching for personalized/stateful turns, tool-calling chains, and high-temperature creative prompts."},
            ],
            "curveball_md": (
                "Two users ask *\"What is my order status for #1042?\"* and *\"What is my order status for #1049?\"*—"
                "their embedding cosine similarity is **0.99**. How do you prevent catastrophic cross-user or wrong-entity cache hits?"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Req[\"Prompt + Tenant\\n+ Model\"] --> Bypass{\"Cacheable?\\ntemp==0 & no tools\"}\n"
                "    Bypass -->|\"No\"| LLM[\"LLM Origin\"]\n"
                "    Bypass -->|\"Yes\"| T1[\"Tier 1: SHA-256\\nRedis (<5ms)\"]\n"
                "    T1 -->|\"Hit\"| Ret[\"Return Cached\"]\n"
                "    T1 -->|\"Miss\"| Emb[\"Fast Embedder\\n+ Entity Extract\"]\n"
                "    Emb --> T2[\"Tier 2: Vector ANN\\n(Tenant Filter)\"]\n"
                "    T2 --> Guard{\"Cosine >= 0.96\\nAND Entities Match?\"}\n"
                "    Guard -->|\"Yes\"| Ret\n"
                "    Guard -->|\"No\"| LLM"
            ),
            "mermaid_reference": (
                "flowchart TB\n"
                "    Q[\"Query: Order status #1049 (Tenant A)\"] --> E[\"Extract Entities: ['#1049']\\nNamespace: tenantA:gpt4:sysHash\"]\n"
                "    E --> H[\"Tier 1 Redis Key = SHA256(ns + raw_text)\"]\n"
                "    H -->|\"MISS\"| V[\"ONNX 384d Embedder (8ms) -> HNSW (Tenant A)\"]\n"
                "    V --> Cand[\"Top-1 Candidate: '#1042' (cos=0.99)\"]\n"
                "    Cand --> Check{\"Entity Signature Match?\\n['#1049'] == ['#1042']\"}\n"
                "    Check -->|\"FALSE -> Reject!\"| Origin[\"Call LLM Origin & Store\"]\n"
                "    Check -->|\"TRUE\"| Hit[\"Safe Semantic Cache Hit\"]"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Tier 1 (Exact):** Redis cluster storing `sha256(tenant_id, model_ver, sys_hash, prompt)` with 24h TTL. Instant `< 5ms` return without spending embedding compute.\n"
                "2. **Tier 2 (Semantic):** Co-located fast local embedding model (e.g., 384-dim quantized ONNX, 5–10ms) + HNSW index partitioned/filtered by `tenant_id` and `model_ver + sys_hash`.\n"
                "3. **Strict Cacheability Filter:** Never semantically cache prompts with `temperature > 0`, session history referencing private user context, or tool-use turns.\n\n"
                "### Curveball Answer (Order #1042 vs #1049)\n"
                "- **Hard Tenant/User Scoping:** Personal queries (`my order`) must be scoped to `user_id` or marked `cache_scope=none` (never shared across users).\n"
                "- **Entity-Signature Verification Gate:** Run a fast regex/NER extractor (IDs, digits, dates, emails, URLs, quoted literals) at write & read time. Even if cosine is `0.99`, **reject the semantic hit** whenever the extracted entity set differs (`{'#1049'} != {'#1042'}`)."
            ),
            "hints": [
                "Why are embedding models notoriously blind to single-digit differences like `#1042` vs `#1049`?",
                "How does putting `model_version` and `system_prompt_hash` in the key prefix solve bulk cache invalidation in O(1)?",
                "Think of the 40ms latency budget: how much goes to embedding vs. ANN search vs. network hops?",
            ],
            "rubric": [
                {"id": "r1", "category": "Two-Tier", "text": "Exact SHA-256 Redis check before invoking embedder + ANN vector search"},
                {"id": "r2", "category": "Isolation", "text": "Strict tenant + model_version + system_prompt_hash scoping"},
                {"id": "r3", "category": "Curveball Guard", "text": "Entity/number signature verification (and user-scoped/bypass rules) blocking #1042 vs #1049"},
                {"id": "r4", "category": "Policy", "text": "Cache bypass for temperature > 0, tool-call turns, and non-deterministic requests"},
                {"id": "r5", "category": "Latency & TTL", "text": "Sub-40ms embedding+ANN budget with 24h TTL & O(1) namespace invalidation"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "gateway", "Cache Proxy", "1,000 RPS", 40, 120, "violet"),
                    _node("n2", "cache", "Redis Exact", "SHA-256 <5ms", 250, 50, "amber"),
                    _node("n3", "vectordb", "Vector ANN", "Tenant + Entity Gate", 250, 195, "sky"),
                    _node("n4", "llm", "LLM Origin", "On miss/bypass", 480, 120, "emerald"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "1. Exact lookup", "solid"),
                    _edge("e2", "n1", "n3", "2. Semantic <40ms", "dashed"),
                    _edge("e3", "n1", "n4", "3. Miss / Bypass", "dotted"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Tenant & Entity-Safe Two-Tier Cache Lookup\n"
                "Implement the **two-tier lookup gate** (Exact -> Semantic with cosine threshold + entity-signature verification).\n\n"
                "**Rules:**\n"
                "- Each cache entry has: `id`, `tenant`, `model`, `prompt_hash`, `entity_sig` (e.g. `1042` or `NONE`), and a `D`-dim float vector.\n"
                "- For each query `(tenant, model, temp_x10, prompt_hash, entity_sig, vec)`:\n"
                "  1. If `temp_x10 > 0`: print `BYPASS`.\n"
                "  2. Else if any entry matches `(tenant, model, prompt_hash)` exactly: print `EXACT <id>`.\n"
                "  3. Else find the entry matching `(tenant, model, entity_sig)` with highest cosine similarity `>= threshold` (break ties by smallest `id`). If found, print `SEMANTIC <id>`; else print `MISS`.\n\n"
                "**Input Format:**\n"
                "- Line 1: `N D threshold` (e.g. `3 2 0.96`)\n"
                "- Next `N` lines: `<id> <tenant> <model> <prompt_hash> <entity_sig> <v1> ... <vD>`\n"
                "- Next line: `Q`\n"
                "- Next `Q` lines: `<tenant> <model> <temp_x10> <prompt_hash> <entity_sig> <v1> ... <vD>`"
            ),
            "test_cases": [
                {
                    "case_name": "Blocks wrong-entity 0.99 hit, allows safe paraphrase",
                    "input_data": "2 2 0.96\n1 t1 gpt4 h1 1042 1.0 0.0\n2 t1 gpt4 h2 NONE 0.0 1.0\n4\nt1 gpt4 0 h1 1042 1.0 0.0\nt1 gpt4 0 h9 1049 0.999 0.01\nt1 gpt4 0 h8 NONE 0.05 0.998\nt1 gpt4 7 h1 1042 1.0 0.0\n",
                    "expected_output": "EXACT 1\nMISS\nSEMANTIC 2\nBYPASS",
                    "is_sample": True,
                },
                {
                    "case_name": "Tenant and model isolation enforced",
                    "input_data": "1 2 0.90\n10 acme llama3 hx NONE 1.0 1.0\n3\nother acme 0 hx NONE 1.0 1.0\nacme gpt4 0 hx NONE 1.0 1.0\nacme llama3 0 hy NONE 0.95 1.0\n",
                    "expected_output": "MISS\nMISS\nSEMANTIC 10",
                    "is_sample": True,
                },
                {
                    "case_name": "Below similarity threshold misses",
                    "input_data": "1 2 0.96\n5 t1 m1 h1 NONE 1.0 0.0\n2\nt1 m1 0 h2 NONE 0.8 0.6\nt1 m1 0 h2 NONE 0.99 0.1\n",
                    "expected_output": "MISS\nSEMANTIC 5",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 7
        {
            "number": 7,
            "slug": "host-telemetry-container-monitoring-server",
            "title": "Host Telemetry & Container Monitoring Server",
            "difficulty": "Easy",
            "domains": ["Servers"],
            "topics": ["Observability", "Time-Series", "SQLite WAL", "Fault Isolation"],
            "summary": "Design a lightweight local host & container monitoring daemon tracking CPU, RAM, GPU VRAM, ports, and Docker containers with 1s live updates and 30-day rollups.",
            "scale_specs": [
                {"label": "Granularity", "value": "1 sec", "detail": "sub-second UI push"},
                {"label": "Retention", "value": "30 days", "detail": "1s -> 1m -> 1h rollups"},
                {"label": "Overhead", "value": "< 1% CPU", "detail": "isolated collectors"},
            ],
            "description_md": (
                "Developer workstations and GPU servers need a low-overhead telemetry daemon tracking CPU, RAM, GPU VRAM/utilization "
                "(NVML), open listening ports, and running Docker/local processes—with live UI updates and safe process controls.\n\n"
                "The collector must stay under **1% host CPU** while keeping 30 days of queryable history without filling the disk."
            ),
            "requirements": {
                "functional": [
                    "Collect host CPU, memory, GPU VRAM/util, listening sockets, and container/process lifecycle",
                    "Push sub-second live updates to connected dashboard UIs (SSE or WebSocket)",
                    "Automatic time-series downsampling (`1s` raw -> `1m` rollups -> `1h` rollups) over 30 days",
                    "Threshold alerting and audited safe process actions (restart/stop)",
                ],
                "non_functional": [
                    "< 1% host CPU overhead at 1-second polling cadence",
                    "Slow/hung subsystem probes (e.g., Docker daemon hang) must never block host/GPU sampling",
                    "Strict separation between read-only metric collectors and privileged control endpoints",
                ],
            },
            "core_focus": [
                {"title": "Decoupled Collector Tasks", "detail": "Run `/proc`, NVML, sockets, and Docker inspect in independent async/worker loops with strict per-probe timeouts."},
                {"title": "Tiered Time-Series Storage", "detail": "Keep recent 1s samples in an in-memory ring buffer + SQLite WAL raw table (24h), rolling up to 1m (7d) and 1h (30d) summaries."},
                {"title": "Privilege Separation", "detail": "Read-only collector agent vs. separate authenticated/allowlisted control plane for stop/restart actions."},
                {"title": "Push Fan-Out", "detail": "Broadcast latest aggregated snapshot once per second over SSE/WS so opening 10 tabs doesn't multiply `/proc` reads."},
            ],
            "curveball_md": (
                "A hung container causes `docker inspect` to **block for 30 seconds**, freezing the entire 1-second metrics polling loop "
                "and causing GPU/CPU dashboards to go dark."
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    subgraph Collectors[\"Independent Probes (Per-Probe Timeout)\"]\n"
                "        P1[\"/proc CPU & RAM (1s)\"]\n"
                "        P2[\"NVML GPU VRAM (1s)\"]\n"
                "        P3[\"Docker Inspect (2s timeout)\"]\n"
                "    end\n"
                "    Collectors --> Agg[\"Snapshot Aggregator\\n& Ring Buffer\"]\n"
                "    Agg -->|\"1s SSE Push\"| UI[\"Live Dashboard UI\"]\n"
                "    Agg -->|\"Batch WAL write\"| DB[(\"SQLite WAL\\n1s -> 1m -> 1h\")]\n"
                "    UI -.->|\"Auth Control API\"| Ctrl[\"Privileged Action\\nGuard\"]"
            ),
            "mermaid_reference": (
                "flowchart TB\n"
                "    subgraph Loops[\"Isolated Collector Loops\"]\n"
                "        L1[\"Host Loop (1s)\"] --> Bus[\"In-Memory Latest State\\n(per-subsystem staleness flag)\"]\n"
                "        L2[\"GPU Loop (1s)\"] --> Bus\n"
                "        L3[\"Docker Loop (2s deadline,\\nsingle-flight)\"] --> Bus\n"
                "    end\n"
                "    Bus --> SSE[\"1Hz Broadcaster -> UI\"]\n"
                "    Bus --> Writer[\"Batch Flush (every 5s) -> SQLite WAL\"]\n"
                "    Writer --> Cron[\"Rollup Job: 1s(24h) -> 1m(7d) -> 1h(30d)\"]"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Subsystem Isolation:** Never poll `/proc`, NVML, and Docker sequentially in one loop. Run each collector in its own task/thread writing to a lock-free/atomic per-subsystem snapshot with `collected_at` and `status` (`ok` / `stale`).\n"
                "2. **Storage Math & SQLite WAL:** 1s raw rows batched every 5s in SQLite WAL (keep 24h = 86,400 rows), downsampled via scheduled SQL rollups to 1m (7d = 10,080 rows) and 1h (30d = 720 rows)—total DB stays well under 50MB.\n"
                "3. **Privileged Action Boundary:** Keep telemetry endpoints strictly read-only; route `restart`/`stop` through a separate allowlisted endpoint requiring explicit confirmation + audit logging.\n\n"
                "### Curveball Answer (30s Hung `docker inspect`)\n"
                "- Run Docker inspection in an **isolated non-blocking task with a strict 1.5–2s deadline** and **single-flight guard** (don't pile up 30 overlapping inspect processes).\n"
                "- Host CPU/RAM/GPU loops continue ticking at 1Hz unaffected; the UI shows containers with a `docker_probe: degraded (stale 4s)` badge instead of freezing."
            ),
            "hints": [
                "Calculate how many rows 1-second metrics produce in 30 days (2.59M) vs. tiered 1s/1m/1h rollups.",
                "What happens if you spawn a new `docker inspect` subprocess every second while previous ones hang for 30s?",
                "How does batching SQLite WAL writes every 5s reduce disk fsyncs and CPU usage?",
            ],
            "rubric": [
                {"id": "r1", "category": "Isolation", "text": "Decoupled per-subsystem collector loops with strict timeouts & single-flight guard"},
                {"id": "r2", "category": "Storage", "text": "In-memory ring buffer + SQLite WAL batch writes + 1s/1m/1h downsampling"},
                {"id": "r3", "category": "Live UI", "text": "Shared 1Hz SSE/WS fan-out avoiding per-client polling overhead"},
                {"id": "r4", "category": "Security", "text": "Read-only collector separated from authenticated/audited process control API"},
                {"id": "r5", "category": "Degradation", "text": "Staleness metadata per subsystem so hung Docker never blacks out CPU/GPU charts"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "worker", "Host / GPU Probes", "1s non-blocking", 40, 55, "emerald"),
                    _node("n2", "sandbox", "Docker Probe", "2s timeout · single-flight", 40, 185, "amber"),
                    _node("n3", "service", "Telemetry Daemon", "Ring + 1Hz SSE", 270, 120, "violet"),
                    _node("n4", "timeseries", "SQLite WAL", "1s -> 1m -> 1h", 480, 55, "sky"),
                    _node("n5", "client", "Live UI", "Alerts & Controls", 480, 185, "slate"),
                ],
                "edges": [
                    _edge("e1", "n1", "n3", "1Hz snapshot", "solid"),
                    _edge("e2", "n2", "n3", "Async + stale flag", "dashed"),
                    _edge("e3", "n3", "n4", "5s batch flush", "solid"),
                    _edge("e4", "n3", "n5", "SSE push", "solid"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Downsampling Rollup & Stale-Probe Aggregator\n"
                "Aggregate 1-second telemetry samples into fixed `W`-second rollup buckets while tracking timed-out probes separately.\n\n"
                "**Rules:**\n"
                "- Bucket index for timestamp `ts` is `bucket = ts // W` (integer floor division).\n"
                "- Each sample is `(ts, status, cpu_pct)` where `status` is `OK` or `TIMEOUT`.\n"
                "- For every bucket that has at least one sample (in ascending bucket order):\n"
                "  - Compute `ok_count`, `timeout_count`, and over `OK` samples only: `min_cpu`, `max_cpu`, and integer-truncated `avg_cpu = sum(ok_cpu) // ok_count` (or `-1 -1 -1` if `ok_count == 0`).\n"
                "  - Print: `B<bucket> ok=<ok_count> to=<timeout_count> min=<min> avg=<avg> max=<max>`\n\n"
                "**Input Format:**\n"
                "- Line 1: `W N`\n"
                "- Next `N` lines: `<ts> <OK|TIMEOUT> <cpu_pct>`"
            ),
            "test_cases": [
                {
                    "case_name": "Two 60s rollup buckets with partial timeouts",
                    "input_data": "60 6\n10 OK 20\n20 OK 40\n30 TIMEOUT 0\n59 OK 60\n60 TIMEOUT 0\n75 TIMEOUT 0\n",
                    "expected_output": "B0 ok=3 to=1 min=20 avg=40 max=60\nB1 ok=0 to=2 min=-1 avg=-1 max=-1",
                    "is_sample": True,
                },
                {
                    "case_name": "Out-of-order timestamps grouped cleanly",
                    "input_data": "10 4\n25 OK 50\n5 OK 10\n9 OK 15\n21 OK 30\n",
                    "expected_output": "B0 ok=2 to=0 min=10 avg=12 max=15\nB2 ok=2 to=0 min=30 avg=40 max=50",
                    "is_sample": True,
                },
                {
                    "case_name": "Single sample bucket",
                    "input_data": "60 1\n125 OK 88\n",
                    "expected_output": "B2 ok=1 to=0 min=88 avg=88 max=88",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 8
        {
            "number": 8,
            "slug": "deterministic-benchmark-regression-eval-harness",
            "title": "Deterministic Benchmark & Regression Eval Harness",
            "difficulty": "Easy",
            "domains": ["Harnesses", "AI"],
            "topics": ["Evaluation", "Checkpointing", "Concurrency", "CI Gating"],
            "summary": "Design a resumable CI evaluation runner that executes (model, prompt) matrices across 500 golden cases x pass@3 in under 3 minutes and gates regressions.",
            "scale_specs": [
                {"label": "Matrix Size", "value": "500 × 3 runs", "detail": "1,500 evals / PR"},
                {"label": "Wall Time", "value": "< 3 min", "detail": "rate-limited workers"},
                {"label": "Resumability", "value": "Zero Re-Pay", "detail": "per-case checkpoints"},
            ],
            "description_md": (
                "Prompt and model changes routinely cause silent regressions on edge cases. Design an automated **Eval Harness** "
                "that evaluates `(model, prompt_version)` pairs across 500 golden cases × 3 trials (`pass@3`), applies pluggable "
                "graders, compares against a baseline, and blocks CI merges when quality or latency degrades."
            ),
            "requirements": {
                "functional": [
                    "Pluggable deterministic graders: exact match, JSON schema, regex, numeric tolerance",
                    "Per-case checkpointing so crashed or rate-limited runs resume cleanly without re-paying completed calls",
                    "Side-by-side regression diff UI comparing candidate vs. baseline pass rates & p95 latency",
                    "Reproducible seeds (`seed`, `temperature=0`, pinned prompt/dataset hashes)",
                ],
                "non_functional": [
                    "Finish 1,500 LLM calls in `< 3 minutes` (~8.3 calls/sec average) while respecting upstream RPM/TPM limits",
                    "Distinguish deterministic model/prompt failures from transient network/429 flakes",
                    "Idempotent writes so parallel workers or retries never duplicate scored rows",
                ],
            },
            "core_focus": [
                {"title": "Content-Addressed Checkpoint Key", "detail": "Key every unit of work by `(run_id, case_id, trial_idx, prompt_sha, model_id)` with `INSERT OR IGNORE` / upsert in SQLite/Postgres."},
                {"title": "Adaptive Concurrency Controller", "detail": "Bounded worker pool + AIMD (Additive Increase / Multiplicative Decrease) limiter reacting to HTTP `429 Retry-After` headers."},
                {"title": "Separation of Transport vs. Eval Failures", "detail": "Retry transient 429/503/timeouts separately; only mark `FAIL` when the model actually returns an output that fails the grader."},
                {"title": "CI Regression Gate Policy", "detail": "Block merge on accuracy drop > delta, newly broken critical cases, or p95 latency regression."},
            ],
            "curveball_md": (
                "**480 of 500 cases succeed**, and then the eval runner receives `SIGKILL` (CI runner preemption) or exhausts its API rate limit. "
                "How do you resume cleanly **without re-paying for the first 480 LLM calls**?"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    CI[\"PR / CI Trigger\"] --> Plan[\"Build 1,500 Work Units\\n(case_id, trial_idx)\"]\n"
                "    Plan --> Skip{\"In Checkpoint DB?\"}\n"
                "    Skip -->|\"Yes (480 done)\"| Agg[\"Diff & CI Gate\"]\n"
                "    Skip -->|\"No (20 left)\"| Pool[\"AIMD Worker Pool\\n(Rate-Aware)\"]\n"
                "    Pool --> Grade[\"Pluggable Graders\\n(JSON/Regex/Exact)\"]\n"
                "    Grade -->|\"Atomic Upsert\"| DB[(\"Checkpoint SQLite/PG\")]\n"
                "    DB --> Agg"
            ),
            "mermaid_reference": (
                "sequenceDiagram\n"
                "    participant R as Eval Runner (Run #42)\n"
                "    participant DB as Checkpoint Store\n"
                "    participant W as Rate-Limited Workers\n"
                "    participant LLM as Model API\n"
                "    R->>DB: SELECT completed (case_id, trial_idx) WHERE run_id=42\n"
                "    Note over R: Skip 480*3 completed units!\n"
                "    loop Remaining 20 cases\n"
                "        W->>LLM: Call with deterministic seed\n"
                "        LLM-->>W: Output + latency_ms\n"
                "        W->>DB: INSERT OR REPLACE (run_id, case_id, trial, verdict, raw_out)\n"
                "    end\n"
                "    R->>DB: Aggregate pass@3 vs Baseline -> PASS/BLOCK PR"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Deterministic Run Fingerprinting:** Derive `run_key = sha256(dataset_sha, prompt_sha, model_id, params)` so re-running CI with the same inputs automatically hits existing checkpoints.\n"
                "2. **Streaming Checkpoints:** Persist each `(run_key, case_id, trial_idx)` immediately upon completion (with raw response, grader output, latency, cost) into SQLite WAL or Postgres—never hold all 1,500 results in memory until the end.\n"
                "3. **AIMD Concurrency Control:** Start at ~25 workers; back off multiplicatively on `429` honoring `Retry-After`, and ramp smoothly back up on clean responses to clear 1,500 calls in ~90–150s.\n\n"
                "### Curveball Answer (SIGKILL at 480/500)\n"
                "- On restart with the same `run_key` (or `--resume run_id`), query `SELECT case_id, trial_idx FROM eval_results WHERE run_key = ? AND status != 'INFRA_ERROR'`.\n"
                "- Subtract completed units from the job queue and execute **only the remaining 20 cases**—zero duplicate LLM spend."
            ),
            "hints": [
                "Why shouldn't checkpoints be written only at the end of the run?",
                "How do you ensure a transient `503` timeout isn't permanently cached as a model quality failure?",
                "What makes a rerun idempotent even if CI retries on a fresh ephemeral container?",
            ],
            "rubric": [
                {"id": "r1", "category": "Checkpointing", "text": "Per-(case, trial) atomic checkpoint persistence enabling zero-repay resume after SIGKILL"},
                {"id": "r2", "category": "Rate Control", "text": "Bounded concurrent workers with 429 backoff clearing 1,500 calls in <3 min"},
                {"id": "r3", "category": "Graders", "text": "Pluggable deterministic graders (JSON schema, regex, exact, tolerance)"},
                {"id": "r4", "category": "Flake Isolation", "text": "Distinguish infra/timeout errors (retryable) from genuine model failures"},
                {"id": "r5", "category": "Regression Gate", "text": "Baseline comparison checking pass@k drop and latency regression"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "client", "CI Pipeline", "PR Trigger", 40, 120, "sky"),
                    _node("n2", "worker", "Eval Scheduler", "Resume + AIMD", 230, 120, "violet"),
                    _node("n3", "llm", "Model Under Test", "500 × 3 runs", 460, 50, "amber"),
                    _node("n4", "database", "Checkpoint DB", "Per-case upsert", 460, 195, "emerald"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Matrix config", "solid"),
                    _edge("e2", "n2", "n4", "Skip done / Save", "solid", True),
                    _edge("e3", "n2", "n3", "Rate-limited calls", "solid"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Resumable Checkpoint & CI Regression Gate\n"
                "Simulate an eval runner resuming from existing checkpoints and deciding `GATE_PASS` or `GATE_FAIL`.\n\n"
                "**Rules:**\n"
                "- Total golden cases: `C` (`1..C`), each requires `K` trials (`1..K`).\n"
                "- Existing checkpoint rows have `(case_id, trial_idx, status)` where status is `PASS`, `FAIL`, or `INFRA_ERR`.\n"
                "  - Only `PASS` and `FAIL` are final (skip them on resume). `INFRA_ERR` must be re-executed!\n"
                "- New execution rows supply `(case_id, trial_idx, status)` (`PASS` or `FAIL`) for any unit executed on resume.\n"
                "- Count `skipped_calls` (final checkpointed units) and `executed_calls` (new units needed to fill non-final slots).\n"
                "- A case passes `pass@K` if **at least 1** of its `K` trials is `PASS`.\n"
                "- Compute `pass_pct = (passed_cases * 100) // C` (integer floor).\n"
                "- Output:\n"
                "  - Line 1: `SKIPPED <skipped_calls> EXECUTED <executed_calls>`\n"
                "  - Line 2: `PASS_AT_K <passed_cases>/<C> (<pass_pct>%) <GATE_PASS|GATE_FAIL>` (`GATE_PASS` iff `pass_pct >= min_pass_pct`).\n\n"
                "**Input Format:**\n"
                "- Line 1: `C K min_pass_pct`\n"
                "- Line 2: `E` (existing checkpoint rows), followed by `E` lines: `case_id trial_idx status`\n"
                "- Next line: `R` (resumed execution rows), followed by `R` lines: `case_id trial_idx status`"
            ),
            "test_cases": [
                {
                    "case_name": "Resume skips completed trials and retries INFRA_ERR",
                    "input_data": "3 2 66\n4\n1 1 PASS\n1 2 FAIL\n2 1 INFRA_ERR\n2 2 FAIL\n3\n2 1 PASS\n3 1 FAIL\n3 2 FAIL\n",
                    "expected_output": "SKIPPED 3 EXECUTED 3\nPASS_AT_K 2/3 (66%) GATE_PASS",
                    "is_sample": True,
                },
                {
                    "case_name": "Regression blocks CI merge",
                    "input_data": "4 1 75\n2\n1 1 PASS\n2 1 FAIL\n2\n3 1 PASS\n4 1 FAIL\n",
                    "expected_output": "SKIPPED 2 EXECUTED 2\nPASS_AT_K 2/4 (50%) GATE_FAIL",
                    "is_sample": True,
                },
                {
                    "case_name": "All cases already checkpointed (zero new LLM spend)",
                    "input_data": "2 2 100\n4\n1 1 FAIL\n1 2 PASS\n2 1 PASS\n2 2 PASS\n0\n",
                    "expected_output": "SKIPPED 4 EXECUTED 0\nPASS_AT_K 2/2 (100%) GATE_PASS",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 9
        {
            "number": 9,
            "slug": "reliable-webhook-async-callback-service",
            "title": "Reliable Webhook & Async Inference Callback Service",
            "difficulty": "Easy",
            "domains": ["Servers"],
            "topics": ["Webhooks", "Queues & DLQ", "Security / SSRF", "Idempotency"],
            "summary": "Design an outbound webhook delivery service for async AI jobs with HMAC signatures, exponential backoff, per-host circuit breakers, and SSRF defenses.",
            "scale_specs": [
                {"label": "Delivery Rate", "value": "2,000 / sec", "detail": "99.9% within 30s"},
                {"label": "Retry Window", "value": "24 hours", "detail": "exp backoff + jitter"},
                {"label": "Security", "value": "HMAC + SSRF", "detail": "DNS-rebinding safe"},
            ],
            "description_md": (
                "Long-running AI workloads (batch embeddings, Whisper transcription, video generation) notify customer servers "
                "asynchronously via outbound webhooks. Delivering webhooks reliably at `2,000/sec` to untrusted customer URLs "
                "combines **queueing, backpressure isolation, idempotency, and SSRF security**."
            ),
            "requirements": {
                "functional": [
                    "Sign every payload with `HMAC-SHA256(secret, timestamp + '.' + body)` + replay-window header",
                    "Include stable `Idempotency-Key` / `Event-ID` across retries for safe customer deduplication",
                    "Exponential backoff with jitter up to 24h, then route to Dead-Letter Queue (DLQ) with manual replay API",
                    "Strict SSRF protection blocking private/link-local/metadata IPs (`169.254.169.254`, `127.0.0.1`, RFC1918)",
                ],
                "non_functional": [
                    "2,000 outbound deliveries/sec; 99.9% delivered `< 30s` for healthy customer endpoints",
                    "One dead or slow customer endpoint must never starve workers serving healthy customers",
                    "Protect against DNS rebinding (validate resolved IP right at dial time)",
                ],
            },
            "core_focus": [
                {"title": "Per-Endpoint Isolation & Circuit Breakers", "detail": "Limit in-flight deliveries per destination domain and trip a per-endpoint breaker (demoting retries to a slow lane) when a customer goes down."},
                {"title": "Delayed Retry Scheduling", "detail": "Use timing wheels / Redis ZSET / Postgres `next_attempt_at` + `SKIP LOCKED` rather than sleeping worker threads."},
                {"title": "Dial-Time SSRF Defense", "detail": "Validate IP ranges inside a custom HTTP dialer after DNS resolution (blocking redirects & DNS rebinding) and route egress through a dedicated sandbox proxy."},
                {"title": "Short Delivery Timeout + Idempotency", "detail": "Enforce strict ~5–10s response timeout, instruct receivers to ack fast & process async, and send unchanging `Event-ID` on retries."},
            ],
            "curveball_md": (
                "A customer's webhook endpoint takes **25 seconds** to return `200 OK` (doing heavy synchronous DB work) "
                "and **silently accepts duplicate events** when your service times out and retries."
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Job[\"Async AI Job Done\"] --> Outbox[(\"Event Outbox\\n+ Event-ID\")]\n"
                "    Outbox --> FastQ[\"Fast Delivery Queue\"]\n"
                "    FastQ --> Worker[\"Egress Workers\\n(HMAC + Dial-time SSRF)\"]\n"
                "    Worker -->|\"2xx (<5s)\"| Done[\"Delivered\"]\n"
                "    Worker -.->|\"Timeout / 5xx\"| RetryQ[\"Delayed Retry /\\nPer-Host Slow Lane\"]\n"
                "    RetryQ -.->|\"After 24h\"| DLQ[(\"DLQ + Replay API\")]"
            ),
            "mermaid_reference": (
                "flowchart TB\n"
                "    Q[\"Main Queue\"] --> D[\"Dispatcher (Per-Endpoint Concurrency Cap)\"]\n"
                "    D -->|\"Healthy host\"| Egress[\"Hardened Egress Proxy\\n(Blocks RFC1918/169.254, no redirects)\"]\n"
                "    D -->|\"Slow/failing host\"| Slow[\"Slow-Lane Queue\\n(Concurrency=1, Breaker)\"]\n"
                "    Egress -->|\"HMAC-SHA256 + X-Event-Id\"| Cust[\"Customer Webhook\"]\n"
                "    Egress -->|\"Failure\"| Sched[\"ZSET / DB Delayed Retry\\n(min(1h, base*2^n) + jitter)\"]\n"
                "    Sched -->|\"Exhausted 24h\"| DLQ[\"Dead-Letter Queue\"]"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Transactional Outbox + Fast/Slow Lanes:** Persist webhook events atomically with job completion. Dispatch healthy endpoints via high-concurrency fast workers; demote slow/failing endpoints to a strictly throttled slow lane.\n"
                "2. **Security (HMAC + SSRF):** Compute `X-Signature: t=<ts>,v1=HMAC(secret, t + '.' + raw_body)`. Resolve DNS in a custom dialer, block loopback/link-local/RFC1918/IPv6-ULA, disable automatic 3xx redirects, and isolate workers in a zero-internal-route egress VPC.\n"
                "3. **Delayed Retries + DLQ:** Schedule retries via Redis ZSET or DB `next_attempt_at` (never block threads). After 24h move to DLQ and expose a Replay API.\n\n"
                "### Curveball Answer (25s Slow Endpoint + Silent Duplicates)\n"
                "- **Do NOT raise global timeouts to 30s** (that causes thread starvation across all customers). Keep default timeout tight (e.g., 5–10s) and per-endpoint concurrency capped (e.g., 1–2 slots for slow endpoints) so they can't clog global workers.\n"
                "- Always send a **deterministic `X-Webhook-Event-Id`** on every retry so the customer can deduplicate with `UNIQUE(event_id)`, surface a dashboard warning (*\"Endpoint avg latency 25s — return 202 immediately and process async\"*), and optionally allow an opt-in slow-lane timeout tier for that specific endpoint."
            ),
            "hints": [
                "Why is validating the URL string before `http.post()` vulnerable to DNS rebinding and HTTP 302 redirects?",
                "What happens to healthy customers if 1,000 workers are blocked waiting 25 seconds on one slow customer?",
                "Why must the HMAC signature include the timestamp alongside the payload body?",
            ],
            "rubric": [
                {"id": "r1", "category": "Security", "text": "HMAC-SHA256 with timestamp anti-replay + dial-time SSRF & redirect blocking"},
                {"id": "r2", "category": "Isolation", "text": "Per-destination concurrency cap / slow lane & circuit breaker"},
                {"id": "r3", "category": "Retries", "text": "Non-blocking delayed retry queue with capped exponential backoff + jitter -> DLQ"},
                {"id": "r4", "category": "Idempotency", "text": "Stable Event-ID header across retries + mitigation for 25s slow duplicate-prone endpoints"},
                {"id": "r5", "category": "Operations", "text": "Manual DLQ inspection & replay API + delivery audit logs"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "queue", "Delivery Queue", "2,000/sec", 40, 120, "sky"),
                    _node("n2", "worker", "Webhook Workers", "Per-host cap + HMAC", 250, 120, "violet"),
                    _node("n3", "firewall", "Egress SSRF Guard", "Dial-time IP filter", 470, 50, "rose"),
                    _node("n4", "webhook", "Retry ZSET / DLQ", "24h backoff + Replay", 470, 195, "amber"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Dequeue", "solid"),
                    _edge("e2", "n2", "n3", "Signed POST", "solid"),
                    _edge("e3", "n2", "n4", "Retry / DLQ", "dashed"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: SSRF Validator, Backoff & Circuit Breaker\n"
                "Implement the webhook dispatcher's **SSRF IPv4 filter and capped exponential backoff + DLQ scheduler**.\n\n"
                "**Rules:**\n"
                "- Block IPv4 addresses in any private/reserved range:\n"
                "  - `127.0.0.0/8` (loopback), `10.0.0.0/8`, `172.16.0.0/12` (`172.16..31.*`), `192.168.0.0/16`, `169.254.0.0/16` (cloud metadata), `0.0.0.0/8`.\n"
                "- For each delivery attempt `(ip, attempt_num, http_status)` (1-indexed `attempt_num`, max retries = `MAX_ATTEMPTS`, base delay `B`, max delay `CAP`):\n"
                "  1. If `ip` is blocked: print `BLOCKED_SSRF`.\n"
                "  2. Else if `200 <= http_status < 300`: print `DELIVERED`.\n"
                "  3. Else if `attempt_num >= MAX_ATTEMPTS`: print `DLQ`.\n"
                "  4. Else compute delay = `min(CAP, B * (2 ** (attempt_num - 1)))` and print `RETRY <delay>`.\n\n"
                "**Input Format:**\n"
                "- Line 1: `MAX_ATTEMPTS B CAP Q`\n"
                "- Next `Q` lines: `<ip> <attempt_num> <http_status>`"
            ),
            "test_cases": [
                {
                    "case_name": "SSRF blocks metadata/loopback, valid host retries to DLQ",
                    "input_data": "4 5 30 6\n169.254.169.254 1 200\n127.0.0.1 1 200\n93.184.216.34 1 503\n93.184.216.34 3 504\n93.184.216.34 4 500\n93.184.216.34 2 202\n",
                    "expected_output": "BLOCKED_SSRF\nBLOCKED_SSRF\nRETRY 5\nRETRY 20\nDLQ\nDELIVERED",
                    "is_sample": True,
                },
                {
                    "case_name": "RFC1918 boundary checks (172.16-31 vs 172.32)",
                    "input_data": "3 10 15 4\n172.16.0.5 1 200\n172.31.255.1 1 200\n172.32.0.1 2 500\n192.168.1.10 1 200\n",
                    "expected_output": "BLOCKED_SSRF\nBLOCKED_SSRF\nRETRY 15\nBLOCKED_SSRF",
                    "is_sample": True,
                },
                {
                    "case_name": "10.x and 0.x blocked, public succeeds",
                    "input_data": "2 5 60 3\n10.0.0.1 1 200\n0.0.0.0 1 200\n8.8.8.8 1 200\n",
                    "expected_output": "BLOCKED_SSRF\nBLOCKED_SSRF\nDELIVERED",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 10
        {
            "number": 10,
            "slug": "incremental-document-chunking-rag-pipeline",
            "title": "Incremental Document Chunking & Indexing Pipeline for RAG",
            "difficulty": "Easy",
            "domains": ["AI", "Harnesses"],
            "topics": ["RAG", "Indexing", "Deduplication", "Pipelines"],
            "summary": "Design an incremental document ingestion pipeline keeping a hybrid vector + full-text index fresh within 15s while avoiding wasted re-embeddings on folder renames.",
            "scale_specs": [
                {"label": "Corpus Size", "value": "100k files", "detail": "500 edits/min ongoing"},
                {"label": "Freshness", "value": "< 15 sec", "detail": "edit-to-searchable"},
                {"label": "Dedup", "value": "Content-Hash", "detail": "zero wasted embeds"},
            ],
            "description_md": (
                "RAG quality collapses when indexes go stale or duplicate chunks from edited/deleted files pollute retrieval. "
                "Design an **incremental ingestion pipeline** watching local repos or S3 buckets (PDFs, Markdown, source code) "
                "that chunks cleanly by document structure, batches embeddings, and swaps chunks atomically."
            ),
            "requirements": {
                "functional": [
                    "Content-hash (`SHA-256`) deduplication at both file and chunk level",
                    "Format-aware chunking (AST functions for code, headings for Markdown, tables for PDF)",
                    "Batched embedding queue + atomic swap/tombstoning so queries never see half-indexed files",
                    "Dead-letter quarantine for corrupted or password-protected PDFs without stalling the pipeline",
                ],
                "non_functional": [
                    "Initial backfill of `100,000 files`, steady `500 edits/min`",
                    "Newly edited files become searchable in both vector + BM25 indexes within `15 seconds`",
                    "Zero orphaned chunks left behind after edits, moves, or deletions",
                ],
            },
            "core_focus": [
                {"title": "Content-Addressed Chunk Lineage", "detail": "Separate `file_path -> content_hash` metadata from `content_hash -> chunk_embeddings` so unchanged bytes never re-embed."},
                {"title": "Atomic Generation Swap", "detail": "Tag chunks with `doc_generation_id`, write new chunks first, flip active pointer, then asynchronously tombstone/delete old generation."},
                {"title": "Format-Specific Parsers & Isolation", "detail": "Isolate flaky PDF parsers in timeout-bounded workers; route encrypted/malformed files to a quarantine table."},
                {"title": "Micro-Batched Embedding", "detail": "Accumulate chunks for ~200ms or 64 chunks before calling embedding API/GPU for 10x higher throughput."},
            ],
            "curveball_md": (
                "A user **renames a folder containing 5,000 unchanged files** (`docs/` -> `handbook/`). "
                "How do you update search metadata in seconds **without re-embedding 5,000 files**?"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Watch[\"FS / S3 Watcher\\n(500 edits/min)\"] --> Hash[\"SHA-256 Hash\\n& Lineage Check\"]\n"
                "    Hash -->|\"Same hash, new path\\n(Rename!)\"| Meta[(\"Metadata-Only\\nPath Update\")]\n"
                "    Hash -->|\"New content\"| Chunk[\"Format-Aware Chunker\\n(AST / MD / PDF)\"]\n"
                "    Chunk --> Batch[\"Micro-Batch Embedder\"]\n"
                "    Batch -->|\"Atomic Gen Swap\"| Idx[(\"Hybrid Index\\nVector + BM25\")]"
            ),
            "mermaid_reference": (
                "erDiagram\n"
                "    FILES ||--|| CONTENT_BLOBS : points_to\n"
                "    CONTENT_BLOBS ||--o{ CHUNKS : split_into\n"
                "    FILES {\n"
                "        text path PK\n"
                "        text content_sha256 FK\n"
                "        int active_gen\n"
                "        datetime updated_at\n"
                "    }\n"
                "    CHUNKS {\n"
                "        text chunk_sha256 PK\n"
                "        text content_sha256 FK\n"
                "        vector embedding\n"
                "        text chunk_text\n"
                "    }"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Content-Addressed Storage Model:** Key chunks and embeddings by `content_sha256` (and `chunk_sha256`), NOT by file path. Keep `path -> content_sha256` as a lightweight relational mapping.\n"
                "2. **Atomic Publish:** On edit, embed only chunks whose `chunk_sha256` isn't already cached, insert with `gen = old_gen + 1`, flip `active_gen`, then garbage-collect unreferenced chunks via refcount/sweep.\n"
                "3. **Quarantine & Micro-Batching:** Run PDF extraction in isolated workers with timeouts; micro-batch chunk embeddings (64 chunks / 250ms window) to stay well under the 15s freshness SLO.\n\n"
                "### Curveball Answer (5,000-File Folder Rename)\n"
                "- Because embeddings are keyed by **`content_sha256`** and decoupled from `file_path`, hashing the 5,000 renamed files (or checking S3 ETag/inode) finds all 5,000 hashes already indexed.\n"
                "- Perform a **metadata-only bulk path update** in SQL/index payload—**0 embedding calls**, completing in < 2 seconds."
            ),
            "hints": [
                "What happens if you key vector DB records directly by `file_path#chunk_0` when a folder is renamed?",
                "How do you prevent queries from returning empty or duplicate results while a file is halfway through re-indexing?",
                "Think about chunk-level dedup too: editing 1 paragraph in a 200-page file shouldn't re-embed the other 199 pages!",
            ],
            "rubric": [
                {"id": "r1", "category": "Dedup / Rename", "text": "Content-hash lineage decoupling file_path from embeddings (0 re-embeds on folder rename)"},
                {"id": "r2", "category": "Chunking", "text": "Format-aware chunking (AST/headings/tables) + chunk-level reuse on partial edits"},
                {"id": "r3", "category": "Atomicity", "text": "Generation-tagged atomic swap & stale chunk tombstoning/GC"},
                {"id": "r4", "category": "Throughput", "text": "Micro-batched embedding pipeline meeting <15s freshness at 500 edits/min"},
                {"id": "r5", "category": "Poison Files", "text": "Timeout-isolated parser workers & quarantine DLQ for broken/encrypted PDFs"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "storage", "FS / S3 Watcher", "500 edits/min", 40, 120, "sky"),
                    _node("n2", "service", "Hash & Lineage", "Rename dedup", 230, 120, "violet"),
                    _node("n3", "worker", "Chunk + Embed", "AST/PDF · Batch", 440, 50, "amber"),
                    _node("n4", "vectordb", "Vector + BM25", "Atomic gen swap", 440, 195, "emerald"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Change event", "solid"),
                    _edge("e2", "n2", "n3", "New hash only", "solid"),
                    _edge("e3", "n2", "n4", "Metadata rename", "dashed"),
                    _edge("e4", "n3", "n4", "Swap chunks", "solid"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Rename-Aware Incremental Index Diff\n"
                "Given the previous indexed snapshot (`path -> hash`) and current directory snapshot (`path -> hash`), "
                "classify operations so renamed unchanged files require **zero re-embeddings**.\n\n"
                "**Rules:**\n"
                "- `UNCHANGED`: same `path` and same `hash`.\n"
                "- `METADATA_MOVE`: a new path whose `hash` already exists in the previous snapshot (no new embedding needed!).\n"
                "- `EMBED`: a path (new or modified) whose `hash` was NOT in the previous snapshot. Note: count distinct new `hash` values to embed (`unique_embeds`) AND total paths needing embed (`paths_embedded`).\n"
                "- `DELETE_STALE_HASHES`: count of distinct previous hashes that no longer appear anywhere in the current snapshot.\n\n"
                "**Input Format:**\n"
                "- Line 1: `P` (previous file count), followed by `P` lines: `<path> <hash>`\n"
                "- Next line: `C` (current file count), followed by `C` lines: `<path> <hash>`\n\n"
                "**Output Format:**\n"
                "`UNCHANGED=<u1> MOVED=<m> NEW_EMBEDS=<unique_new_hashes> DELETED_HASHES=<d>`"
            ),
            "test_cases": [
                {
                    "case_name": "Folder rename produces zero new embeddings",
                    "input_data": "3\ndocs/a.md h1\ndocs/b.md h2\ndocs/c.md h3\n3\nhandbook/a.md h1\nhandbook/b.md h2\nhandbook/c.md h3\n",
                    "expected_output": "UNCHANGED=0 MOVED=3 NEW_EMBEDS=0 DELETED_HASHES=0",
                    "is_sample": True,
                },
                {
                    "case_name": "Mix of unchanged, edited, duplicated, and deleted",
                    "input_data": "3\na.py h1\nb.py h2\nc.py h3\n4\na.py h1\nb.py h2_new\nd.py h2_new\ne.py h3\n",
                    "expected_output": "UNCHANGED=1 MOVED=1 NEW_EMBEDS=1 DELETED_HASHES=1",
                    "is_sample": True,
                },
                {
                    "case_name": "Full delete clears all stale hashes",
                    "input_data": "2\nx.pdf hx\ny.pdf hy\n0\n",
                    "expected_output": "UNCHANGED=0 MOVED=0 NEW_EMBEDS=0 DELETED_HASHES=2",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 11
        {
            "number": 11,
            "slug": "multi-tenant-agent-tool-use-harness-mcp",
            "title": "Multi-Tenant Agent Tool-Use Harness (MCP Gateway & Sandbox)",
            "difficulty": "Medium",
            "domains": ["AI", "Harnesses"],
            "topics": ["MCP / Agents", "RBAC & Approvals", "Idempotency", "Sandboxing"],
            "summary": "Design the orchestration and security gateway letting AI agents invoke external tools (shell, SQL, Git, APIs) safely across tenants with HITL approval and idempotency.",
            "scale_specs": [
                {"label": "Sessions", "value": "1,000 active", "detail": "multi-tenant isolated"},
                {"label": "Dispatch Overhead", "value": "< 25ms", "detail": "policy + schema check"},
                {"label": "Safety", "value": "RBAC + HITL", "detail": "idempotent mutations"},
            ],
            "description_md": (
                "AI agents become genuinely useful—and genuinely dangerous—once they can run shell commands, query SQL, "
                "push Git commits, and call payment/email APIs. Design an **MCP-style Tool-Use Gateway** that discovers tool "
                "schemas dynamically, enforces per-tenant RBAC & argument policies, pauses for human approval on destructive "
                "calls, and guarantees safe retries."
            ),
            "requirements": {
                "functional": [
                    "Dynamic tool discovery (MCP schemas) with strict JSON-schema & argument policy validation",
                    "Per-tenant RBAC + **human-in-the-loop (HITL) pause/resume** state machine for destructive tools",
                    "Idempotency tokens for mutating tools (`send_invoice`, `delete_rows`) preventing double execution on retry",
                    "Output truncation & artifact spilling (store 10MB stdout in object store, return 4KB summary + handle to LLM)",
                ],
                "non_functional": [
                    "1,000 concurrent agent sessions; `< 25ms` gateway dispatch overhead",
                    "Strict tenant isolation (ephemeral per-session sandboxes, scoped short-lived credentials)",
                    "Immutable audit & replay log of every tool call, arguments, approver, and output",
                ],
            },
            "core_focus": [
                {"title": "Approval State Machine", "detail": "Persist `PENDING_APPROVAL` checkpoint with TTL, release worker resources while waiting on human click, and resume cleanly via event/webhook."},
                {"title": "End-to-End Idempotency Ledger", "detail": "Generate deterministic `idempotency_key = hash(session_id, step_id, tool_call_id)` and forward it to downstream APIs + cache outcome in gateway ledger."},
                {"title": "Artifact Spilling", "detail": "Cap inline tool output returned to the LLM context (e.g., 16KB) and write large stdout/CSV payloads to S3/local blob with a read-slice tool."},
                {"title": "Tenant Sandbox & Scoped Creds", "detail": "Inject short-lived per-tenant OAuth/STS tokens only inside the tool executor—never expose raw secrets to the LLM prompt."},
            ],
            "curveball_md": (
                "An agent invokes `send_invoice`. The external billing API **succeeds**, but the network drops before the gateway receives `200 OK`—"
                "and the agent immediately **retries the tool call**. How do you prevent double-billing the customer?"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Agent[\"Agent Turn\\n(tool_call_id)\"] --> GW[\"MCP Tool Gateway\\n(<25ms)\"]\n"
                "    GW --> Pol{\"RBAC & Policy\\nCheck\"}\n"
                "    Pol -->|\"Destructive\"| HITL[\"Pause: HITL\\nApproval UI\"]\n"
                "    HITL -->|\"Approved\"| Idem[\"Idempotency\\nLedger\"]\n"
                "    Pol -->|\"Safe\"| Idem\n"
                "    Idem -->|\"Exec + Idem-Key\"| Box[\"Tenant Sandbox /\\nExternal API\"]\n"
                "    Box -->|\"Truncate >16KB\\nSpill to Blob\"| Agent"
            ),
            "mermaid_reference": (
                "sequenceDiagram\n"
                "    participant A as Agent Runtime\n"
                "    participant G as MCP Gateway\n"
                "    participant L as Idempotency Ledger\n"
                "    participant B as Billing API\n"
                "    A->>G: call send_invoice (idem_key=K1)\n"
                "    G->>L: Acquire IN_FLIGHT lock for K1\n"
                "    G->>B: POST /invoices (Idempotency-Key: K1)\n"
                "    Note over B: Succeeds! Network drops before 200 OK\n"
                "    G->>L: Mark K1 = UNKNOWN_OUTCOME (not failed!)\n"
                "    A->>G: Retry send_invoice (same K1)\n"
                "    G->>B: Safe retry with SAME Idempotency-Key: K1 (or GET status)\n"
                "    B-->>G: Original invoice #901 (no duplicate!)\n"
                "    G->>L: Commit K1 = COMPLETED(#901)\n"
                "    G-->>A: Return #901"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Policy & Approval Engine:** Classify tools as `READ`, `MUTATE_SAFE`, or `DESTRUCTIVE`. Destructive calls transition the turn to `PENDING_APPROVAL` in Postgres, freeing compute until approved/denied.\n"
                "2. **Two-Level Idempotency:** Maintain a gateway ledger `(tenant_id, idempotency_key -> state, result_blob)` AND propagate `Idempotency-Key` to downstream APIs. Never blindly re-execute a non-idempotent downstream call without checking state.\n"
                "3. **Artifact Spiller:** Stream tool stdout through a bounded buffer; if `> 16KB`, spill full output to S3/disk and return head/tail preview + artifact URI.\n\n"
                "### Curveball Answer (Lost 200 OK on `send_invoice`)\n"
                "- Mark the ledger entry **`AMBIGUOUS / IN_FLIGHT`** (not `FAILED`) when a timeout occurs after sending bytes.\n"
                "- On retry with the **same `idempotency_key`**: if the external API supports `Idempotency-Key`, re-send with that exact key; if not, call a **reconciliation lookup** (`GET /invoices?client_ref=K1`) first, or escalate to HITL rather than risking a duplicate charge."
            ),
            "hints": [
                "Why is an agent's LLM-generated retry dangerous if the gateway generates a fresh UUID per HTTP attempt?",
                "How do you avoid holding open HTTP connections/threads while waiting 10 minutes for a human to click Approve?",
                "What happens to the LLM context window (and cost) if `grep` returns 10MB of stdout?",
            ],
            "rubric": [
                {"id": "r1", "category": "Policy", "text": "Dynamic schema validation + per-tenant RBAC & argument policy enforcement"},
                {"id": "r2", "category": "HITL", "text": "Durable pause/resume approval state machine without pinning worker threads"},
                {"id": "r3", "category": "Idempotency", "text": "End-to-end idempotency key + AMBIGUOUS state / reconciliation preventing double invoice"},
                {"id": "r4", "category": "Output Control", "text": "Stdout truncation & artifact spilling to blob store with handle"},
                {"id": "r5", "category": "Isolation", "text": "Ephemeral tenant sandboxes, short-lived scoped tokens, and full audit log"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "agent", "Agent Sessions", "1,000 concurrent", 35, 120, "sky"),
                    _node("n2", "gateway", "MCP Gateway", "RBAC + <25ms", 230, 120, "violet"),
                    _node("n3", "database", "Idem + Approval DB", "HITL State", 230, 265, "amber"),
                    _node("n4", "sandbox", "Tenant Sandbox", "Shell/SQL/API", 460, 60, "emerald"),
                    _node("n5", "storage", "Artifact Store", "Spill >16KB", 460, 195, "slate"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Tool call + key", "solid"),
                    _edge("e2", "n2", "n3", "Check policy/idem", "solid", True),
                    _edge("e3", "n2", "n4", "Scoped exec", "solid"),
                    _edge("e4", "n4", "n5", "Spill large out", "dashed"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: MCP Policy, HITL Approval & Idempotency Engine\n"
                "Implement the tool gateway's **RBAC + approval + idempotency state machine**.\n\n"
                "**Commands (stdin):**\n"
                "- Line 1: `T` (tool definitions), next `T` lines: `<tool_name> <READ|MUTATE|DESTRUCTIVE>`\n"
                "- Next line: `Q` (events), next `Q` lines:\n"
                "  - `CALL <key> <role> <tool_name>` (`role` is `viewer` or `operator`; `viewer` may only invoke `READ` tools):\n"
                "    - If role forbidden: print `DENY_RBAC <key>`.\n"
                "    - Else if `key` is already `COMPLETED`: print `CACHED <key>`.\n"
                "    - Else if `key` is `AMBIGUOUS`: print `RECONCILE <key>` (never blindly re-run!).\n"
                "    - Else if `key` is `PENDING`: print `STILL_PENDING <key>`.\n"
                "    - Else if tool is `DESTRUCTIVE`: set state `PENDING` and print `AWAIT_APPROVAL <key>`.\n"
                "    - Else: set state `IN_FLIGHT` and print `EXEC <key>`.\n"
                "  - `APPROVE <key>` — if `PENDING`, set `IN_FLIGHT` and print `EXEC <key>`; else `IGNORED`.\n"
                "  - `COMPLETE <key>` — set `COMPLETED` and print `OK <key>`.\n"
                "  - `NET_DROP <key>` — set `AMBIGUOUS` and print `MARKED_AMBIGUOUS <key>`."
            ),
            "test_cases": [
                {
                    "case_name": "Destructive approval + network drop triggers reconcile not re-exec",
                    "input_data": "2\nsend_invoice DESTRUCTIVE\nread_db READ\n7\nCALL k1 viewer send_invoice\nCALL k2 operator send_invoice\nAPPROVE k2\nNET_DROP k2\nCALL k2 operator send_invoice\nCOMPLETE k2\nCALL k2 operator send_invoice\n",
                    "expected_output": "DENY_RBAC k1\nAWAIT_APPROVAL k2\nEXEC k2\nMARKED_AMBIGUOUS k2\nRECONCILE k2\nOK k2\nCACHED k2",
                    "is_sample": True,
                },
                {
                    "case_name": "Viewer can run READ tool and gets cached result on retry",
                    "input_data": "1\nsearch READ\n3\nCALL s1 viewer search\nCOMPLETE s1\nCALL s1 viewer search\n",
                    "expected_output": "EXEC s1\nOK s1\nCACHED s1",
                    "is_sample": True,
                },
                {
                    "case_name": "Duplicate call while awaiting approval stays pending",
                    "input_data": "1\ndrop_table DESTRUCTIVE\n3\nCALL d1 operator drop_table\nCALL d1 operator drop_table\nAPPROVE d1\n",
                    "expected_output": "AWAIT_APPROVAL d1\nSTILL_PENDING d1\nEXEC d1",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 12
        {
            "number": 12,
            "slug": "high-throughput-llm-inference-router-scheduler",
            "title": "High-Throughput LLM Inference Router & Scheduler",
            "difficulty": "Medium",
            "domains": ["AI", "Servers"],
            "topics": ["GPU Routing", "KV-Cache Affinity", "Scheduling", "Autoscaling"],
            "summary": "Design a control-plane LLM router for heterogeneous GPU replicas featuring prefix/KV-cache-aware routing, priority queues, and hot-replica spillover protection.",
            "scale_specs": [
                {"label": "Throughput", "value": "2,000 RPS", "detail": "heterogeneous GPUs"},
                {"label": "Chat TTFT", "value": "< 300ms p95", "detail": "interactive priority"},
                {"label": "Routing", "value": "Prefix + KV", "detail": "bounded-load fallback"},
            ],
            "description_md": (
                "Standard round-robin load balancers destroy LLM throughput because every replica has to recompute gigabytes of "
                "shared **KV cache** (system prompts + multi-turn conversation prefixes) from scratch, and a single 128K-token "
                "prefill can stall interactive chat for seconds.\n\n"
                "Design an inference router that maximizes KV-cache hit rate while guaranteeing `< 300ms` TTFT for interactive chat "
                "and harvesting idle GPU cycles for batch jobs."
            ),
            "requirements": {
                "functional": [
                    "Prefix / KV-cache-aware routing sending multi-turn prompts with shared prefixes to warm replicas",
                    "Strict priority lanes separating interactive chat (`TTFT < 300ms`) from background batch summarization",
                    "Model-tier routing across heterogeneous GPUs (16GB/24GB for small models, A100/H100 for large models)",
                    "Metrics-driven autoscaling based on KV-cache pressure & prefill queue depth (not raw CPU)",
                ],
                "non_functional": [
                    "2,000 RPS control-plane routing with sub-millisecond dispatch overhead",
                    "Graceful spillover when one KV-affinity replica gets saturated by a hot agent",
                    "Prevent 128K-token long-context prefills from head-of-line blocking short chats",
                ],
            },
            "core_focus": [
                {"title": "Prefix Hashing with Bounded Load", "detail": "Hash first N prompt-token blocks onto a consistent ring (or radix-tree index), but spill over via Power-of-Two Choices when KV utilization exceeds 80%."},
                {"title": "Token & KV-Cache Pressure Metrics", "detail": "Route by `(in_flight_prefill_tokens, kv_cache_util_pct)` pushed every ~100ms from vLLM/SGLang workers—not raw request counts."},
                {"title": "Prefill / Decode Disaggregation & Chunked Prefill", "detail": "Use chunked prefill or dedicated prefill workers so 128K-token prompts don't freeze decode latency for short interactive turns."},
                {"title": "Priority Preemption / Admission", "detail": "Dispatch batch jobs only when interactive queue is empty and replica KV utilization < 60%."},
            ],
            "curveball_md": (
                "One hot multi-turn coding agent sends **64K-token prompts every 3 seconds** to the exact same KV-cache replica, "
                "pinning that GPU at **100% VRAM** while other replicas sit idle."
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Chat[\"Interactive Chat\\n(High Priority)\"] --> Router[\"Inference Router\\n(Prefix + KV Telemetry)\"]\n"
                "    Batch[\"Batch Jobs\\n(Low Priority)\"] --> Router\n"
                "    Router -->|\"KV < 80%\\nPrefix Hit\"| G1[\"GPU Replica A\\n(Warm KV)\"]\n"
                "    Router -.->|\"Spillover if\\nKV >= 80%\"| G2[\"GPU Replica B\\n(Least KV Load)\"]\n"
                "    G1 -.->|\"100ms KV% &\\nQueue depth\"| Router\n"
                "    G2 -.-> Router"
            ),
            "mermaid_reference": (
                "flowchart TB\n"
                "    Req[\"Incoming Prompt (prefix_hash, est_kv_tokens, priority)\"] --> Gate{\"KV Util on\\nPrefix Owner < 80%?\"}\n"
                "    Gate -->|\"Yes (Warm Hit!)\"| Owner[\"Route to Prefix Owner Replica\"]\n"
                "    Gate -->|\"No (Hot Replica!)\"| Po2[\"Power-of-Two Least KV-Util Replica\"]\n"
                "    Po2 --> Replicate[\"Warm Secondary Replica\\n(Split hot prefix across 2 nodes)\"]\n"
                "    Note[\"Chunked Prefill / Dedicated Prefill Pool prevents 128K HoL blocking\"]"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Bounded-Load Prefix Routing:** Maintain a lightweight prefix-to-replica map (or consistent hash ring on leading token blocks). Score candidates by `score = kv_util + prefill_queue_cost - cache_hit_bonus`.\n"
                "2. **Real-Time GPU Telemetry:** Workers emit `{kv_cache_pct, waiting_prefill_tokens, running_reqs}` every 100ms so the router sees true memory pressure.\n"
                "3. **Interactive vs. Batch Isolation:** Gate batch admission whenever interactive TTFT rises or replica KV exceeds 60%. Enable chunked prefill (or prefill/decode disaggregation) to stop 128K-token Head-of-Line blocking.\n\n"
                "### Curveball Answer (Hot 64K Agent Pinning One GPU)\n"
                "- **Bounded-Load Spillover:** Once the primary prefix replica crosses a hard KV watermark (e.g., `80%` VRAM or high prefill queue), **stop pinning** and spill overflow turns to the least-loaded replica (Power-of-Two Choices).\n"
                "- **Hot-Prefix Replication:** Dynamically allow a hot prefix to live on `2..K` warm replicas (splitting load across them) so both stay warm without OOMing one GPU."
            ),
            "hints": [
                "Why is raw `active_connections` a terrible load metric for LLM inference?",
                "How does consistent hashing with bounded load solve the hot-prefix problem?",
                "Why do 128K-token prompts ruin TTFT for 200-token chat requests sharing the same batch?",
            ],
            "rubric": [
                {"id": "r1", "category": "Affinity", "text": "Prefix/KV-cache-aware routing improving TTFT on shared system prompts & multi-turn chats"},
                {"id": "r2", "category": "Hot-Key Spillover", "text": "Bounded-load KV watermark & spillover preventing 100% VRAM pinning on one GPU"},
                {"id": "r3", "category": "Metrics", "text": "Token/KV-cache telemetry instead of naive request-count load balancing"},
                {"id": "r4", "category": "Priority", "text": "Interactive vs. batch queue isolation + chunked/disaggregated prefill against 128K HoL"},
                {"id": "r5", "category": "Autoscaling", "text": "KV-pressure & TTFT-driven replica scaling across heterogeneous GPU tiers"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "client", "Chat + Batch", "2,000 RPS", 35, 120, "sky"),
                    _node("n2", "router", "LLM Router", "Prefix + KV Cap", 230, 120, "violet"),
                    _node("n3", "llm", "GPU Replica A", "Warm KV (A100)", 470, 50, "amber"),
                    _node("n4", "llm", "GPU Replica B", "Spillover (A100)", 470, 195, "emerald"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Priority queues", "solid"),
                    _edge("e2", "n2", "n3", "Prefix hit (<80% KV)", "solid"),
                    _edge("e3", "n2", "n4", "Spillover (>=80% KV)", "dashed"),
                    _edge("e4", "n3", "n2", "100ms KV telemetry", "dotted"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Bounded-Load KV-Cache Prefix Router\n"
                "Implement the **prefix-affinity + bounded-load KV router** handling hot-replica spillover.\n\n"
                "**Rules:**\n"
                "- There are `R` GPU replicas (`0..R-1`), each with `kv_cap` token capacity and initial `kv_used = 0`.\n"
                "- Spillover threshold is `max_pct` (integer `0..100`): a replica is eligible for prefix affinity iff `(kv_used + req_tokens) * 100 <= kv_cap * max_pct`.\n"
                "- Commands:\n"
                "  - `ROUTE <req_id> <prefix> <tokens>`: \n"
                "    1. If `<prefix>` already has a primary owner replica `p` AND `p` is within `max_pct` threshold, assign to `p` (`HIT`).\n"
                "    2. Else pick the replica with the **lowest `kv_used`** (ties -> lowest replica index) that fits `kv_used + tokens <= kv_cap`. If none fits, print `QUEUE <req_id>`; else assign to it (`SPILL` if prefix already existed on another replica, else `COLD`), update `kv_used += tokens`, and record `<prefix>`'s owner as this replica if it didn't have one.\n"
                "    3. Print `ASSIGN <req_id> R<idx> <HIT|SPILL|COLD>`.\n"
                "  - `DONE <req_id>` — release `<req_id>`'s tokens from its assigned replica.\n\n"
                "**Input Format:**\n"
                "- Line 1: `R kv_cap max_pct Q`\n"
                "- Next `Q` lines: `ROUTE ...` or `DONE ...`"
            ),
            "test_cases": [
                {
                    "case_name": "Hot 64K agent hits warm GPU then spills cleanly before OOM",
                    "input_data": "3 100 80 5\nROUTE q1 agentA 40\nROUTE q2 agentA 35\nROUTE q3 agentA 40\nDONE q1\nROUTE q4 agentA 30\n",
                    "expected_output": "ASSIGN q1 R0 COLD\nASSIGN q2 R0 HIT\nASSIGN q3 R1 SPILL\nASSIGN q4 R0 HIT",
                    "is_sample": True,
                },
                {
                    "case_name": "Queues request when all replicas are full",
                    "input_data": "2 50 80 4\nROUTE a p1 45\nROUTE b p2 45\nROUTE c p1 20\nDONE a\n",
                    "expected_output": "ASSIGN a R0 COLD\nASSIGN b R1 COLD\nQUEUE c",
                    "is_sample": True,
                },
                {
                    "case_name": "Distinct prefixes spread across least-loaded replicas",
                    "input_data": "3 100 80 3\nROUTE r1 p1 30\nROUTE r2 p2 20\nROUTE r3 p3 10\n",
                    "expected_output": "ASSIGN r1 R0 COLD\nASSIGN r2 R1 COLD\nASSIGN r3 R2 COLD",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 13
        {
            "number": 13,
            "slug": "distributed-code-evaluation-cluster",
            "title": "Distributed Code-Evaluation Cluster (Contest & CI Harness)",
            "difficulty": "Medium",
            "domains": ["Harnesses", "Servers"],
            "topics": ["Distributed Queues", "MicroVMs", "NVMe Caching", "Fair Scheduling"],
            "summary": "Scale a local code judge into a distributed cluster surviving 10,000 submissions/min contest bursts with pre-warmed microVMs, NVMe test caching, and anti-starvation scheduling.",
            "scale_specs": [
                {"label": "Burst Load", "value": "10k subs/min", "detail": "~167 subs/sec"},
                {"label": "Verdict Latency", "value": "< 5s p95", "detail": "<100ms cold start"},
                {"label": "Test Bundles", "value": "100MB / prob", "detail": "NVMe content-cached"},
            ],
            "description_md": (
                "Running a single-node judge is easy until a live contest kicks off at 8:00 PM and **10,000 submissions/min** "
                "hit simultaneously—with 100MB hidden test-case bundles and mixed languages where heavy compilers (`rustc`) "
                "compete against fast scripts (`python3`)."
            ),
            "requirements": {
                "functional": [
                    "Distribute compilation & test-case execution across stateless worker fleets",
                    "Content-addressed caching of 100MB test bundles on worker local NVMe disks",
                    "Reproducible CPU/memory metering across heterogeneous worker hardware",
                    "Poison-pill detection quarantining submissions that crash worker daemons",
                ],
                "non_functional": [
                    "Sustain `10,000 submissions/min` burst with `p95 verdict < 5s`",
                    "Sandbox cold starts `< 100ms` via pre-warmed Firecracker/nsjail pools",
                    "Isolate compile-heavy bursts (Rust/C++) so fast interpreted jobs (Python) are never starved",
                ],
            },
            "core_focus": [
                {"title": "Pre-Warmed MicroVM / nsjail Pools", "detail": "Maintain a warm pool of booted Firecracker snapshots / nsjail namespaces per language image to keep cold starts < 50ms."},
                {"title": "Split Compile & Run Lanes (Language Isolation)", "detail": "Use separate queues & worker reservations (or weighted fair queuing) for heavy compilers (`rustc`) vs. fast runs (`python`)."},
                {"title": "Content-Addressed NVMe Test Cache", "detail": "Fetch problem test tarballs by `sha256` from S3/CDN once per worker NVMe with sticky problem-affinity routing + LRU eviction."},
                {"title": "Poison-Pill & Reproducible Metering", "detail": "Track `delivery_attempts` per job; after 2 worker crashes, mark `SYSTEM_ERROR` and quarantine. Pin homogeneous judge node classes for fair TLEs."},
            ],
            "curveball_md": (
                "A contest launches at **8:00 PM sharp** and **4,000 users submit Rust code simultaneously**—"
                "`rustc` compilation spikes CPU to 100% across the cluster and completely starves fast Python submissions."
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Users[\"Contest Burst\\n(10k/min)\"] --> Ingest[\"Submit Gateway\"]\n"
                "    Ingest --> QPy[\"Fast / Python Queue\"]\n"
                "    Ingest --> QRs[\"Heavy Compile Queue\\n(Rust / C / Java)\"]\n"
                "    QPy --> WPool[\"Pre-Warmed Worker Fleet\\n(Dedicated Slots + Fair Cap)\"]\n"
                "    QRs --> WPool\n"
                "    WPool <--> NVMe[(\"Local NVMe Cache\\n100MB Test Bundles\")]\n"
                "    WPool --> Res[(\"Verdicts DB + SSE\")]"
            ),
            "mermaid_reference": (
                "flowchart TB\n"
                "    In[\"Submissions\"] --> Router[\"Language & Problem-Affinity Router\"]\n"
                "    Router --> CPool[\"Compile Fleet (Isolated CPU Quota\\nrustc capped at 60% cluster)\"]\n"
                "    Router --> RPool[\"Run Fleet (Pre-warmed Firecracker/nsjail\\n40% reserved for fast runs)\"]\n"
                "    CPool -->|\"Binary in S3/Redis\"| RPool\n"
                "    RPool -->|\"SHA-256 miss\"| S3[(\"Object Store: Test Bundles\")]\n"
                "    RPool -->|\"Crash >2x\"| Poison[\"Poison-Pill Quarantine\"]"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Dedicated Compile vs. Run Pools + Per-Language Caps:** Decouple compilation from execution and enforce weighted fair queues (`python`, `c`, `rust`, `java`) with minimum guaranteed worker slots per lane.\n"
                "2. **Pre-Warmed Sandbox Pool:** Keep pre-booted Firecracker microVM snapshots or `nsjail` mounts ready per runtime image (< 50ms startup).\n"
                "3. **Content-Addressed Test Cache:** Workers pull 100MB test bundles by `problem_sha` into local NVMe (never over NFS on every case) and route submissions with soft problem affinity so cache hit rates stay > 95%.\n\n"
                "### Curveball Answer (4,000 Simultaneous Rust Compiles)\n"
                "- **Bulkhead Isolation:** Cap `rustc` compile concurrency (e.g., max 50–60% of cluster cores or a dedicated compile pool) so fast Python/run-stage workers always retain guaranteed capacity.\n"
                "- **Compile Dedup:** During contests, many users submit identical starter/sample code—hash `(lang, code_sha)` to serve cached compile artifacts instantly."
            ),
            "hints": [
                "Why does a single FIFO queue collapse under mixed 3-second `rustc` compiles and 40ms Python runs?",
                "How do you avoid downloading 100MB of hidden test cases from S3 on every single submission?",
                "How do you prevent a kernel-crashing submission from endlessly redelivering and killing every worker?",
            ],
            "rubric": [
                {"id": "r1", "category": "Anti-Starvation", "text": "Separated compile/run pools or weighted per-language concurrency caps stopping Rust starvation"},
                {"id": "r2", "category": "Cold Start", "text": "Pre-warmed Firecracker microVM / nsjail pool meeting <100ms startup"},
                {"id": "r3", "category": "Test Caching", "text": "Content-addressed 100MB bundle caching on worker NVMe + problem-affinity routing"},
                {"id": "r4", "category": "Fair Metering", "text": "Homogeneous worker pools + dedicated core pinning for reproducible CPU/RAM limits"},
                {"id": "r5", "category": "Poison Pills", "text": "Max-attempt crash guard & quarantine preventing infinite worker reboot loops"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "gateway", "Contest Gateway", "10k subs/min", 35, 120, "violet"),
                    _node("n2", "queue", "Per-Lang Queues", "Anti-starvation", 230, 120, "amber"),
                    _node("n3", "sandbox", "Compile Fleet", "Capped rustc", 450, 50, "rose"),
                    _node("n4", "sandbox", "Run Fleet", "Firecracker + NVMe", 450, 195, "emerald"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Partition by lang", "solid"),
                    _edge("e2", "n2", "n3", "Heavy compile cap", "solid"),
                    _edge("e3", "n2", "n4", "Fast run lane", "solid"),
                    _edge("e4", "n3", "n4", "Compiled binary", "dashed"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Anti-Starvation Multi-Language Dispatcher\n"
                "Given a cluster with `W` total worker slots and a per-language max concurrency cap `C_lang`, "
                "dispatch queued jobs in round-robin order across languages (`python`, `c`, `rust`, `java`) so a huge Rust burst cannot starve Python.\n\n"
                "**Rules:**\n"
                "- Input gives queued submissions `(id, lang)` in arrival order, preserving FIFO order within each language.\n"
                "- Starting from `python -> c -> rust -> java` repeating:\n"
                "  - Pick the next language that still has a waiting job AND `dispatched[lang] < cap[lang]`.\n"
                "  - Dispatch its oldest waiting job, increment `dispatched[lang]` and `total_dispatched`.\n"
                "  - Stop when `total_dispatched == W` or no eligible job remains.\n"
                "- Print dispatched job IDs in dispatch order (one per line), or `NONE` if 0 dispatched.\n\n"
                "**Input Format:**\n"
                "- Line 1: `W cap_py cap_c cap_rust cap_java`\n"
                "- Line 2: `N`\n"
                "- Next `N` lines: `<job_id> <python|c|rust|java>`"
            ),
            "test_cases": [
                {
                    "case_name": "Rust burst capped while Python gets fair slots",
                    "input_data": "5 4 4 2 4\n7\nr1 rust\nr2 rust\nr3 rust\nr4 rust\np1 python\np2 python\nj1 java\n",
                    "expected_output": "p1\nr1\nj1\np2\nr2",
                    "is_sample": True,
                },
                {
                    "case_name": "Respects global worker cap W",
                    "input_data": "3 3 3 3 3\n5\nc1 c\np1 python\nr1 rust\nj1 java\np2 python\n",
                    "expected_output": "p1\nc1\nr1",
                    "is_sample": True,
                },
                {
                    "case_name": "Zero cap blocks language cleanly",
                    "input_data": "4 2 1 0 1\n4\nr1 rust\nr2 rust\nc1 c\nj1 java\n",
                    "expected_output": "c1\nj1",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 14
        {
            "number": 14,
            "slug": "programmable-l7-reverse-proxy-load-balancer",
            "title": "Programmable Layer-7 Reverse Proxy & Load Balancer",
            "difficulty": "Medium",
            "domains": ["Servers"],
            "topics": ["Load Balancing", "Reverse Proxy", "EWMA", "Zero-Downtime Reload"],
            "summary": "Design an Envoy/Nginx-style L7 reverse proxy supporting 50k RPS/node, HTTP/2, SSE streams, EWMA latency routing, outlier ejection, and zero-downtime config reloads.",
            "scale_specs": [
                {"label": "Throughput", "value": "50k RPS/node", "detail": "epoll / io_uring"},
                {"label": "Proxy Latency", "value": "< 3ms p99", "detail": "zero-copy / pooled"},
                {"label": "Reloads", "value": "Zero Drop", "detail": "active 10m SSE safe"},
            ],
            "description_md": (
                "Modern AI and microservice fleets need a programmable Layer-7 proxy (like Envoy or Pingora) that handles "
                "HTTP/1.1, multiplexed HTTP/2, WebSockets, and 10-minute SSE streams at **50,000 RPS per node** with `< 3ms` overhead—"
                "while hot-reloading routing configs without breaking active streams."
            ),
            "requirements": {
                "functional": [
                    "Dynamic service discovery (xDS/etcd/DNS) with zero-downtime route table hot reloads",
                    "Active health checks + passive outlier detection (ejection on consecutive 5xx/timeouts)",
                    "EWMA latency-weighted load balancing with circuit breakers (max connections / max pending)",
                    "Clean support for both short RPCs and 10-minute SSE / WebSocket streams",
                ],
                "non_functional": [
                    "50,000 RPS per node with `< 3ms` added p99 proxy latency",
                    "Hot config reload must never sever existing in-flight SSE streams",
                    "Reject fast-failing error nodes even when their raw latency is 0.5ms",
                ],
            },
            "core_focus": [
                {"title": "Thread-per-Core Event Loop", "detail": "Pin 1 async event loop (`epoll`/`io_uring`) per CPU core with `SO_REUSEPORT` to eliminate cross-core lock contention."},
                {"title": "Atomic Pointer-Swap Config Reload", "detail": "Compile new routing snapshot immutable in RAM and swap via RCU/`ArcSwap`; old streams finish using their pinned snapshot."},
                {"title": "Success-Only EWMA + Passive Outlier Ejection", "detail": "Penalize 5xx responses (never feed fast 0.5ms errors into EWMA latency!) and eject unhealthy endpoints for an exponential cooldown."},
                {"title": "Separate H1 / H2 Connection Pools", "detail": "Pool idle keep-alive sockets for HTTP/1.1 vs. multiplexed streams for HTTP/2; cap max pending requests per upstream."},
            ],
            "curveball_md": (
                "One broken backend instance starts returning **`500 Internal Server Error` in `0.5ms`**. "
                "Your naive *\"least latency\"* load balancer sees it as the fastest node in the fleet and funnels **90% of all traffic** into the black hole!"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Edge[\"Clients (50k RPS)\\nH1 / H2 / WS / SSE\"] --> Loop[\"Thread-per-Core Proxy\\n(SO_REUSEPORT + epoll)\"]\n"
                "    Cfg[\"Control Plane (xDS)\"] -.->|\"Atomic RCU Swap\"| Loop\n"
                "    Loop --> LB{\"EWMA + Passive\\nOutlier Ejection\"}\n"
                "    LB -->|\"Healthy (12ms)\"| B1[\"Backend A\"]\n"
                "    LB -->|\"Healthy (15ms)\"| B2[\"Backend B\"]\n"
                "    LB --x|\"Ejected: 0.5ms 500s!\"| B3[\"Broken Backend C\"]"
            ),
            "mermaid_reference": (
                "flowchart TB\n"
                "    Req[\"Incoming Request\"] --> Snap[\"Read Immutable Route Snapshot (RCU/ArcSwap)\"]\n"
                "    Snap --> Filter[\"Filter out Ejected Outliers (5xx rate > threshold)\"]\n"
                "    Filter --> P2C[\"Power-of-Two Choices using Success-Only EWMA Latency\"]\n"
                "    P2C --> Pool[\"Per-Core Upstream Pool (H1 keepalive / H2 mux)\"]\n"
                "    Pool --> Obs[\"Response Hook: if 5xx -> inc error_window (DO NOT lower EWMA!)\"]"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Shared-Nothing Event Loops:** Run `N` worker threads pinned to `N` cores with `SO_REUSEPORT`, each holding local upstream connection pools—avoiding mutexes on the hot path.\n"
                "2. **Zero-Downtime Reloads:** Build the new immutable routing graph off-thread and atomically swap a read-mostly pointer (`ArcSwap` / RCU). Existing 10-minute SSE streams keep their old config handle until natural close.\n"
                "3. **Power-of-Two Choices + EWMA:** Pick 2 healthy backends randomly and route to the lower `EWMA_latency * (inflight + 1)`.\n\n"
                "### Curveball Answer (0.5ms 500 Black Hole)\n"
                "- **Never update EWMA latency with 5xx/connection-error timings** (either ignore them or feed a heavy penalty like `10x timeout`).\n"
                "- Enable **Passive Outlier Detection**: if a backend emits `K` consecutive 5xxs or error rate > 20% over a 5s window, **eject it immediately** from the healthy pool (capped at max 50% ejection to avoid panic-emptying the cluster) with exponential ejection time (10s, 20s, 40s)."
            ),
            "hints": [
                "Why is an error response almost always faster than a real database/LLM computation?",
                "How does RCU / `ArcSwap` let you swap routing tables without dropping a 10-minute SSE stream?",
                "What if ALL backends start returning 500s—should outlier detection eject 100% of the fleet?",
            ],
            "rubric": [
                {"id": "r1", "category": "Performance", "text": "Thread-per-core async I/O (epoll/io_uring + SO_REUSEPORT) & pooled H1/H2 upstreams"},
                {"id": "r2", "category": "Black-Hole Guard", "text": "Success-only EWMA + passive 5xx outlier ejection with max-ejection panic threshold"},
                {"id": "r3", "category": "Hot Reload", "text": "Atomic immutable config swap preserving active 10-minute SSE / WS connections"},
                {"id": "r4", "category": "Protection", "text": "Circuit breaker caps (max pending/connections) and active+passive health checks"},
                {"id": "r5", "category": "Routing", "text": "Power-of-Two Choices avoiding herd behavior under fast latency shifts"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "client", "Ingress Traffic", "50k RPS · H2/SSE", 35, 120, "sky"),
                    _node("n2", "proxy", "L7 Proxy Core", "RCU + EWMA <3ms", 235, 120, "violet"),
                    _node("n3", "registry", "xDS Control Plane", "Zero-drop reload", 235, 265, "amber"),
                    _node("n4", "service", "Healthy Backends", "Pooled H1/H2", 470, 55, "emerald"),
                    _node("n5", "service", "Broken Node (500)", "Ejected outlier", 470, 195, "rose"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "TLS / H2", "solid"),
                    _edge("e2", "n3", "n2", "Atomic swap", "dotted"),
                    _edge("e3", "n2", "n4", "Success EWMA", "solid"),
                    _edge("e4", "n2", "n5", "Outlier ejected", "dashed"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Black-Hole-Safe EWMA Balancer & Outlier Ejection\n"
                "Implement an **EWMA latency load balancer** that prevents fast 0.5ms `500` errors from becoming a traffic black hole.\n\n"
                "**Rules:**\n"
                "- `N` backends (`0..N-1`), each initialized with integer `ewma = 100` (ms), `consec_5xx = 0`, `ejected_until = -1`.\n"
                "- On `RESP <ts> <idx> <status> <latency_ms>`:\n"
                "  - If `status >= 500`: **DO NOT update `ewma`**! Increment `consec_5xx[idx]`. If `consec_5xx[idx] >= EJECT_THRESH`, set `ejected_until[idx] = ts + COOLDOWN` and reset `consec_5xx[idx] = 0`.\n"
                "  - Else (`2xx`/`4xx`): reset `consec_5xx[idx] = 0` and update integer EWMA: `ewma[idx] = (ewma[idx] * 7 + latency_ms * 3) // 10`.\n"
                "- On `PICK <ts>`: consider non-ejected backends (`ts >= ejected_until[idx]`). If all are ejected (panic mode), consider ALL backends. Pick the one with smallest `ewma` (ties -> lowest index) and print `PICK B<idx> ewma=<ewma>`.\n\n"
                "**Input Format:**\n"
                "- Line 1: `N EJECT_THRESH COOLDOWN Q`\n"
                "- Next `Q` lines: `RESP ...` or `PICK ...`"
            ),
            "test_cases": [
                {
                    "case_name": "Fast 1ms 500s do not lower EWMA and get ejected",
                    "input_data": "2 2 10 6\nRESP 1 0 500 1\nRESP 2 0 500 1\nRESP 2 1 200 40\nPICK 3\nRESP 13 0 200 10\nPICK 14\n",
                    "expected_output": "PICK B1 ewma=82\nPICK B0 ewma=73",
                    "is_sample": True,
                },
                {
                    "case_name": "Panic mode falls back to all backends if all ejected",
                    "input_data": "2 1 20 3\nRESP 1 0 500 1\nRESP 1 1 503 1\nPICK 5\n",
                    "expected_output": "PICK B0 ewma=100",
                    "is_sample": True,
                },
                {
                    "case_name": "Healthy lower-latency node wins naturally",
                    "input_data": "3 3 10 4\nRESP 1 0 200 200\nRESP 1 1 200 20\nRESP 1 2 200 50\nPICK 2\n",
                    "expected_output": "PICK B1 ewma=76",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 15
        {
            "number": 15,
            "slug": "llm-as-a-judge-pairwise-eval-platform",
            "title": "LLM-as-a-Judge & Pairwise Evaluation Platform",
            "difficulty": "Medium",
            "domains": ["AI", "Harnesses"],
            "topics": ["LLM-as-a-Judge", "DAG Workflows", "Bias Mitigation", "Elo / Stats"],
            "summary": "Design an offline + online evaluation platform grading open-ended LLM outputs via rubric judges and blind dual-order pairwise Elo tournaments.",
            "scale_specs": [
                {"label": "Daily Volume", "value": "100k evals/day", "detail": "bounded cost budget"},
                {"label": "Bias Guard", "value": "Dual A/B Swap", "detail": "position + length audit"},
                {"label": "Ranking", "value": "Elo / BT + CI", "detail": "bootstrapped CIs"},
            ],
            "description_md": (
                "Open-ended tasks (summarization, architecture advice, code review) cannot be graded with exact string match. "
                "Design an **LLM-as-a-Judge & Pairwise Tournament Platform** that orchestrates blind A-vs-B comparisons, "
                "neutralizes judge biases, and produces statistically valid model leaderboards within a fixed dollar budget."
            ),
            "requirements": {
                "functional": [
                    "DAG workflow: generate candidate outputs -> blind pair -> dual-order `(A,B)` & `(B,A)` judge -> aggregate Elo/Bradley-Terry",
                    "Multi-judge panel escalation for inconsistent or borderline verdicts",
                    "Structured JSON verdict enforcement (reasoning first, then verdict) with cache & retry",
                    "Human spot-check calibration tracking Cohen's kappa / judge-human agreement",
                ],
                "non_functional": [
                    "100,000 evaluations/day within strict per-experiment cost caps",
                    "Reproducible aggregate scores with 95% confidence intervals (bootstrap)",
                    "Automatic detection & measurement of position bias and verbosity bias",
                ],
            },
            "core_focus": [
                {"title": "Position-Bias Dual-Order Swap", "detail": "Always judge `(A, B)` and `(B, A)` blindly; if the judge flips winner on swap, score as `TIE` (or escalate to stronger judge panel)."},
                {"title": "Length / Verbosity Bias Control", "detail": "Track win-rate vs. token-length delta, include length-controlled Bradley-Terry regression, and run synthetic bloated-distractor canary pairs."},
                {"title": "Cost-Bounded Caching & Routing", "detail": "Cache judge results by `(judge_model, rubric_sha, hash(A), hash(B))` and use cheap judge first, escalating only ties/low-confidence cases."},
                {"title": "Statistical Rigor", "detail": "Compute Bradley-Terry / Elo ratings with bootstrap confidence intervals instead of single-pass sequential Elo (which depends on match ordering)."},
            ],
            "curveball_md": (
                "Your judge model develops a strong **verbosity bias**, consistently preferring **800-word hallucinated answers** "
                "over crisp **100-word correct answers**. How does your harness detect, measure, and mitigate this?"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Gen[\"Generate Blind\\nCandidate Pairs (A, B)\"] --> Swap[\"Dual-Order Judge\\n(A,B) & (B,A)\"]\n"
                "    Swap --> Check{\"Consistent?\"}\n"
                "    Check -->|\"Flipped -> Bias\"| Panel[\"Tie / Escalate\\nStronger Judge\"]\n"
                "    Check -->|\"Agreed\"| Agg[\"Length-Controlled\\nElo / BT + 95% CI\"]\n"
                "    Panel --> Agg\n"
                "    Human[\"Human Spot-Check\\n+ Length Canaries\"] -.->|\"Calibration &\\nBias Audit\"| Agg"
            ),
            "mermaid_reference": (
                "flowchart TB\n"
                "    DAG[\"DAG Orchestrator (Budget Guard)\"] --> C[\"Judge Cache (rubric_sha + pair_hash)\"]\n"
                "    C -->|\"Miss\"| J1[\"Order 1: (A, B) JSON Rubric\"]\n"
                "    C -->|\"Miss\"| J2[\"Order 2: (B, A) JSON Rubric\"]\n"
                "    J1 & J2 --> Recon{\"Reconcile Verdicts\"}\n"
                "    Recon -->|\"Disagree\"| Escalate[\"Multi-Judge Panel / Tie\"]\n"
                "    Recon -->|\"Agree\"| Score[\"Bradley-Terry + Length Covariate + Bootstrap CI\"]\n"
                "    Audit[\"Verbosity Canary Suite (Short-Correct vs Long-Wrong)\"] --> Alert[\"Fail Judge Calibration Gate\"]"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **DAG Execution + Caching:** Orchestrate generation, blind pairing, dual-order judging, and aggregation as resumable DAG stages. Cache verdicts by `(rubric_sha, judge_model, outA_sha, outB_sha)` to avoid re-judging identical outputs.\n"
                "2. **Structured Chain-of-Thought Judging:** Enforce JSON schema where `criteria_scores` & `factual_errors` come *before* the final `winner` token.\n"
                "3. **Order-Invariant Ranking:** Fit a Bradley-Terry model (or 1,000-iteration bootstrap Elo) to get stable scores + 95% CIs.\n\n"
                "### Curveball Answer (Verbosity Bias)\n"
                "- **Detect:** Compute correlation between `(len(winner) - len(loser))` and win probability, and run a **golden calibration set** containing known *short-correct vs. long-hallucinated* trap pairs.\n"
                "- **Measure & Mitigate:** Fit **Length-Controlled Bradley-Terry** (adding token-length delta as a regression covariate, as in Arena-Hard / AlpacaEval LC), require **reference-grounded factual verification** in the rubric, and penalize unsupported claims before comparing style."
            ),
            "hints": [
                "Why does sequential Elo depend on the order in which matches are processed?",
                "How does swapping `(A, B)` to `(B, A)` catch position bias automatically?",
                "How could you build an automated trap test that immediately exposes verbosity bias in a new judge model?",
            ],
            "rubric": [
                {"id": "r1", "category": "Bias Guard", "text": "Blind dual-order (A,B) + (B,A) swap neutralizing position bias"},
                {"id": "r2", "category": "Verbosity Curveball", "text": "Length-controlled scoring + short-correct vs long-wrong calibration canaries"},
                {"id": "r3", "category": "Workflow", "text": "Resumable DAG pipeline with structured JSON verdicts and verdict caching"},
                {"id": "r4", "category": "Calibration", "text": "Human spot-check agreement (kappa) & multi-judge escalation on borderline pairs"},
                {"id": "r5", "category": "Statistics", "text": "Order-invariant Elo/Bradley-Terry ratings with confidence intervals & cost cap"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "worker", "Pair Generator", "Blind A vs B", 35, 120, "sky"),
                    _node("n2", "llm", "Dual-Order Judge", "(A,B) & (B,A)", 230, 120, "violet"),
                    _node("n3", "cache", "Verdict Cache", "Cost budget guard", 230, 260, "amber"),
                    _node("n4", "service", "Elo / BT Engine", "Length-controlled", 465, 60, "emerald"),
                    _node("n5", "firewall", "Bias & Human Audit", "Verbosity canaries", 465, 195, "rose"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Swapped pairs", "solid"),
                    _edge("e2", "n2", "n3", "Lookup/Store", "dashed", True),
                    _edge("e3", "n2", "n4", "Consistent wins", "solid"),
                    _edge("e4", "n5", "n2", "Calibrate judge", "dotted"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Dual-Order Position-Bias Reconciler & Elo Updater\n"
                "Reconcile swapped judge verdicts `(A,B)` and `(B,A)` to eliminate position bias, then update integer Elo ratings (`K = 32`, initial rating `1000`).\n\n"
                "**Rules:**\n"
                "- Each match gives `modelA modelB v_ab v_ba` where:\n"
                "  - `v_ab` (`FIRST`, `SECOND`, `TIE`) is winner when order is `(A, B)` (`FIRST` -> A, `SECOND` -> B).\n"
                "  - `v_ba` (`FIRST`, `SECOND`, `TIE`) is winner when order is `(B, A)` (`FIRST` -> B, `SECOND` -> A).\n"
                "- Reconcile:\n"
                "  - If both votes name `A` -> `scoreA = 1.0`, `scoreB = 0.0`.\n"
                "  - If both votes name `B` -> `scoreA = 0.0`, `scoreB = 1.0`.\n"
                "  - Otherwise (tie or position-bias flip!) -> `scoreA = 0.5`, `scoreB = 0.5`; increment `bias_flips` if votes strictly contradicted (`A` vs `B`).\n"
                "- Standard Elo update: `expA = 1.0 / (1.0 + 10 ** ((rB - rA) / 400.0))`, `delta = round(32 * (scoreA - expA))` (use `floor(x + 0.5)` for positive, `ceil(x - 0.5)` for negative, i.e., round-half-away-from-zero); `rA += delta`, `rB -= delta`.\n"
                "- Output `BIAS_FLIPS <count>`, then all models sorted alphabetically as `<model> <rating>`.\n\n"
                "**Input Format:**\n"
                "- Line 1: `M` (matches), next `M` lines: `<modelA> <modelB> <v_ab> <v_ba>`"
            ),
            "test_cases": [
                {
                    "case_name": "Consistent win updates Elo; position-bias flip scored as tie",
                    "input_data": "2\nalpha beta FIRST SECOND\nalpha beta FIRST FIRST\n",
                    "expected_output": "BIAS_FLIPS 1\nalpha 1015\nbeta 985",
                    "is_sample": True,
                },
                {
                    "case_name": "Second model consistently beats first",
                    "input_data": "1\nm1 m2 SECOND FIRST\n",
                    "expected_output": "BIAS_FLIPS 0\nm1 984\nm2 1016",
                    "is_sample": True,
                },
                {
                    "case_name": "True ties produce zero bias flips",
                    "input_data": "2\nx y TIE TIE\nx y SECOND SECOND\n",
                    "expected_output": "BIAS_FLIPS 1\nx 1000\ny 1000",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 16
        {
            "number": 16,
            "slug": "stateful-long-running-ai-coding-agent-runtime",
            "title": "Stateful Long-Running AI Coding Agent Runtime",
            "difficulty": "Medium",
            "domains": ["AI", "Harnesses"],
            "topics": ["Durable Execution", "Event Sourcing", "Workspaces", "Agents"],
            "summary": "Design the durable server runtime powering 5–60 minute autonomous coding agents with event-sourced checkpoints, workspace snapshots, loop detection, and live steering.",
            "scale_specs": [
                {"label": "Concurrency", "value": "500 agents", "detail": "5–60 min runs"},
                {"label": "Durability", "value": "Event-Sourced", "detail": "crash-safe resume"},
                {"label": "Guardrails", "value": "Cost / Loop Cap", "detail": "live user steering"},
            ],
            "description_md": (
                "Autonomous coding agents execute multi-turn **plan -> edit -> test -> fix** loops lasting up to an hour. "
                "Unlike stateless HTTP requests, an agent run holds both **conversation state** and **mutable filesystem/Git state**—and "
                "must survive worker crashes, detect infinite test-fix loops, and let users steer or cancel mid-flight."
            ),
            "requirements": {
                "functional": [
                    "Durable step-by-step event log persisting every LLM turn & tool result before advancing",
                    "Isolated per-task Git worktree / container filesystem with atomic checkpoints",
                    "Live event stream to UI plus mid-run user steering / cancellation inbox",
                    "Hard caps on dollar cost, token spend, wall time, and repeated-error loop detection",
                ],
                "non_functional": [
                    "500 concurrent long-running agent sessions surviving host restarts cleanly",
                    "Context-window compaction summarizing older tool outputs without losing invariants",
                    "Zero leaked/zombie containers when runs finish, fail, or crash",
                ],
            },
            "core_focus": [
                {"title": "Event-Sourced Durable State Machine", "detail": "Persist `(run_id, seq, kind, payload)` in Postgres/Temporal before executing the next step; replay recovers exact turn state on a new host."},
                {"title": "Workspace Checkpointing (Git / OverlayFS)", "detail": "Create lightweight shadow Git commits (or Btrfs/ZFS/OverlayFS snapshots) synced to object storage after each file-edit batch."},
                {"title": "Loop & Budget Circuit Breakers", "detail": "Hash `(tool_name, args, normalized_error)` across recent steps; halt or trigger a strategy-reset prompt if the agent repeats the same failing test 3–5x."},
                {"title": "Lease & Reaper Daemon", "detail": "Every running container holds a TTL heartbeat lease; an independent reaper tears down orphaned containers on worker crash."},
            ],
            "curveball_md": (
                "A worker host **crashes mid-run** right after the agent edited 4 files and started `cargo test`. "
                "How do you resume cleanly on a **different host** without losing edits or corrupting the repo?"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    UI[\"User UI\\n(Stream + Steer)\"] <--> Coord[\"Agent Coordinator\\n(Event Log + Leases)\"]\n"
                "    Coord --> Log[(\"Durable Step Log\\n(Postgres)\")]\n"
                "    Coord --> Worker[\"Agent Worker\\n(Loop & Budget Guard)\"]\n"
                "    Worker <--> Box[\"Ephemeral Sandbox\\n(Git Worktree / OverlayFS)\"]\n"
                "    Box -.->|\"Shadow Commit /\\nPatch Bundle\"| Blob[(\"Snapshot Store\")]"
            ),
            "mermaid_reference": (
                "sequenceDiagram\n"
                "    participant W1 as Worker Host 1\n"
                "    participant DB as Durable Event Log\n"
                "    participant S3 as Git Bundle / Snapshot Store\n"
                "    participant W2 as Worker Host 2 (Recovery)\n"
                "    W1->>S3: Push shadow checkpoint commit C4 (4 edited files)\n"
                "    W1->>DB: Commit Step #12 (EDIT_DONE, ref=C4)\n"
                "    W1->>DB: Log Step #13 (TOOL_START: cargo test)\n"
                "    Note over W1: Host 1 crashes! Lease expires after 15s\n"
                "    W2->>DB: Claim lease for Run #88\n"
                "    W2->>S3: Checkout clean snapshot C4 (zero partial corrupt files)\n"
                "    W2->>W2: Re-run idempotent cargo test & continue Step #13"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Durable Step Log:** Record each turn (`LLM_OUT`, `TOOL_START`, `TOOL_RESULT`, `USER_STEER`) atomically in Postgres. Check user-steering inbox between steps.\n"
                "2. **Immutable Workspace Checkpoints:** After every file-mutation tool call, create a shadow Git commit (on a hidden ref like `refs/agent/step-12`) and push the delta bundle to S3/shared Git store before marking the step committed.\n"
                "3. **Loop & Cost Guardrails:** Track cumulative tokens, cost, wall clock, and a rolling signature of `(command, exit_code, stderr_hash)`; force compaction or pause for user input on repeated failure loops.\n\n"
                "### Curveball Answer (Host Crash Mid-`cargo test`)\n"
                "- Because Step #12 already pushed the **atomic shadow Git commit** of the 4 edited files to object storage *before* starting `cargo test`, Worker 1's crash leaves zero corrupted state.\n"
                "- Once Worker 1's lease expires, Worker 2 claims the run, checks out the clean `refs/agent/step-12` snapshot in a fresh sandbox, sees Step #13 (`cargo test`) was started but uncommitted, and safely re-executes `cargo test` (read-only/idempotent)."
            ),
            "hints": [
                "What happens if you rely solely on local container disk when resuming on a different host?",
                "Why should shadow Git commits live on a hidden ref instead of polluting the user's real commit history?",
                "How do you distinguish healthy test-driven iteration from a stuck agent looping on the exact same compile error?",
            ],
            "rubric": [
                {"id": "r1", "category": "Durability", "text": "Event-sourced step log persisting every turn & tool result before advancing"},
                {"id": "r2", "category": "Crash Recovery", "text": "Atomic workspace snapshots (shadow Git commit/OverlayFS -> blob) enabling cross-host resume"},
                {"id": "r3", "category": "Guardrails", "text": "Hard cost/token/wall-time budgets + repeated-failure loop detector"},
                {"id": "r4", "category": "Steering", "text": "Live SSE event stream + mid-run user steer/cancel inbox + context compaction"},
                {"id": "r5", "category": "Hygiene", "text": "Heartbeat leases & zombie container reaper preventing leaked sandboxes"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "client", "User UI", "SSE + Steer", 35, 120, "sky"),
                    _node("n2", "agent", "Agent Runtime", "500 runs · Loops", 230, 120, "violet"),
                    _node("n3", "database", "Durable Step Log", "Event-sourced", 230, 265, "amber"),
                    _node("n4", "sandbox", "Git Worktree Box", "Edit & Test", 460, 55, "emerald"),
                    _node("n5", "storage", "Snapshot Store", "Shadow commits", 460, 195, "slate"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Stream / Steer", "solid", True),
                    _edge("e2", "n2", "n3", "Commit step", "solid"),
                    _edge("e3", "n2", "n4", "Run tools", "solid"),
                    _edge("e4", "n4", "n5", "Push checkpoint", "dashed"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Durable Checkpoint Resume & Loop/Budget Guard\n"
                "Simulate an agent runtime resuming after a crash, enforcing a **token budget** and **consecutive-failure loop detector**.\n\n"
                "**Rules:**\n"
                "- Given `last_committed_seq`, `token_budget`, and `max_repeat_fail` (`L`).\n"
                "- Process incoming step events `(seq, tokens, outcome, sig)`:\n"
                "  - If `seq <= last_committed_seq`: already durably committed before crash -> ignore (do not charge tokens or count toward loop) and print `REPLAY_SKIP <seq>`.\n"
                "  - Otherwise charge `used_tokens += tokens`.\n"
                "    - If `used_tokens > token_budget`: print `HALT_BUDGET <seq>` and stop processing further steps.\n"
                "    - If `outcome == FAIL`: if `sig == prev_fail_sig`, increment `streak`, else `streak = 1`, `prev_fail_sig = sig`. If `streak >= L`, print `HALT_LOOP <seq>` and stop.\n"
                "    - Else (`OK`): reset `streak = 0`, `prev_fail_sig = ''`.\n"
                "    - Print `COMMIT <seq> tokens=<used_tokens>`.\n\n"
                "**Input Format:**\n"
                "- Line 1: `last_committed_seq token_budget max_repeat_fail N`\n"
                "- Next `N` lines: `<seq> <tokens> <OK|FAIL> <sig>`"
            ),
            "test_cases": [
                {
                    "case_name": "Skips pre-crash steps then halts on repeated test failure loop",
                    "input_data": "2 500 3 6\n1 100 OK edit1\n2 120 OK edit2\n3 80 FAIL cargo_e0308\n4 90 FAIL cargo_e0308\n5 70 FAIL cargo_e0308\n6 50 OK fix\n",
                    "expected_output": "REPLAY_SKIP 1\nREPLAY_SKIP 2\nCOMMIT 3 tokens=80\nCOMMIT 4 tokens=170\nHALT_LOOP 5",
                    "is_sample": True,
                },
                {
                    "case_name": "Halts cleanly when token budget exceeded",
                    "input_data": "0 200 3 3\n1 120 OK plan\n2 90 OK edit\n3 10 OK test\n",
                    "expected_output": "COMMIT 1 tokens=120\nHALT_BUDGET 2",
                    "is_sample": True,
                },
                {
                    "case_name": "Different failure signatures reset loop streak",
                    "input_data": "0 500 2 4\n1 50 FAIL errA\n2 50 FAIL errB\n3 50 OK pass\n4 50 FAIL errB\n",
                    "expected_output": "COMMIT 1 tokens=50\nCOMMIT 2 tokens=100\nCOMMIT 3 tokens=150\nCOMMIT 4 tokens=200",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 17
        {
            "number": 17,
            "slug": "multi-tenant-hybrid-search-retrieval-server",
            "title": "Multi-Tenant Hybrid Search & Retrieval Server (BM25 + Vector + Reranker)",
            "difficulty": "Medium",
            "domains": ["AI", "Servers"],
            "topics": ["Hybrid Search", "HNSW & BM25", "ACL Security", "Sharding"],
            "summary": "Design a multi-tenant RAG retrieval service combining BM25 lexical search, HNSW vector search, RRF fusion, cross-encoder reranking, and sub-second ACL revocation.",
            "scale_specs": [
                {"label": "Scale", "value": "50M chunks", "detail": "10,000 tenants"},
                {"label": "Latency", "value": "< 150ms p99", "detail": "1,500 QPS"},
                {"label": "ACL Freshness", "value": "< 1 sec", "detail": "real-time revocation"},
            ],
            "description_md": (
                "Pure vector search misses exact identifiers (`ERR_4092`, function names), while pure BM25 misses semantic intent. "
                "Design a production **Multi-Tenant Hybrid Search Server** fusing BM25 + HNSW vector search via **Reciprocal Rank Fusion**, "
                "reranking top-K with a cross-encoder, and enforcing strict document-level ACLs across 10,000 tenants."
            ),
            "requirements": {
                "functional": [
                    "Parallel lexical (BM25) + dense vector (HNSW) retrieval fused via Reciprocal Rank Fusion (RRF)",
                    "Top-K cross-encoder reranking within the 150ms latency budget",
                    "Strict document-level ACL enforcement—users never see chunks they lack permission to read",
                    "Tenant-isolated sharding that handles both tiny tenants and giant enterprise tenants gracefully",
                ],
                "non_functional": [
                    "50M chunks across 10,000 tenants; `1,500 QPS`; `p99 < 150ms` end-to-end",
                    "Permission revocations take effect in **`< 1 second`** without waiting for 10-minute vector re-indexing",
                    "High recall even when a user has access to only `1%` of a tenant's documents",
                ],
            },
            "core_focus": [
                {"title": "Pre-Filtering vs. Post-Filtering in HNSW", "detail": "Naive post-filtering fails when selectivity is 1% (top-100 returns 0 allowed docs). Use inline bitmap pre-filtering during HNSW graph traversal (ACORN / filtered-HNSW) + fallback scan."},
                {"title": "Live ACL Enforcement (< 1s Revocation)", "detail": "Keep vector index ACL tags for coarse candidate filtering, AND run a mandatory real-time AuthZ check (Zanzibar/SpiceDB/Redis ACL cache) on top candidates before rerank/return."},
                {"title": "Hybrid Tenant Sharding", "detail": "Pool small tenants on shared shards partitioned by `tenant_id`; give giant enterprise tenants dedicated shards/sub-partitions so noisy neighbors never degrade p99."},
                {"title": "Latency Budget Allocation", "detail": "~10ms query embed + ~35ms parallel (BM25 + filtered HNSW) + ~5ms RRF & live ACL check + ~55ms batched GPU cross-encoder on top-25 = ~105ms."},
            ],
            "curveball_md": (
                "An employee is **revoked from a confidential folder**—permissions must take effect within **1 second**, "
                "even though re-indexing vector shards takes **10 minutes**."
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Q[\"Query + User Token\\n(1,500 QPS)\"] --> Plan[\"Query Planner\\n(Embed 10ms)\"]\n"
                "    Plan --> BM25[\"BM25 Shard\\n(Tenant Pre-Filter)\"]\n"
                "    Plan --> HNSW[\"Filtered HNSW\\n(Inline Bitmap)\"]\n"
                "    BM25 & HNSW --> RRF[\"RRF Fusion\\n(Top 50)\"]\n"
                "    RRF --> ACL{\"Live AuthZ Check\\n(<1s Revocation)\"}\n"
                "    ACL --> Rerank[\"Cross-Encoder\\n(Top 25 -> 10)\"]"
            ),
            "mermaid_reference": (
                "sequenceDiagram\n"
                "    participant U as Query Service\n"
                "    participant IDX as Parallel BM25 + Filtered-HNSW\n"
                "    participant AZ as Live AuthZ Store (SpiceDB/Redis)\n"
                "    participant RR as GPU Cross-Encoder\n"
                "    U->>IDX: Fetch top-60 lexical + top-60 vector (inline tenant+group filter)\n"
                "    IDX-->>U: Candidates (may include 2min-stale folder ACL)\n"
                "    U->>U: Reciprocal Rank Fusion -> top-40 doc_ids\n"
                "    U->>AZ: Batch Check(user, doc_ids[1..40]) (2ms)\n"
                "    Note over AZ: Folder revoked 300ms ago -> immediately strips revoked docs!\n"
                "    U->>RR: Rerank authorized top-25 (50ms)\n"
                "    RR-->>U: Safe Top-10 Chunks (<150ms total)"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Parallel Retrieval + Inline Filtering:** Run BM25 and filtered-HNSW concurrently (~35ms) using an inline roaring-bitmap filter for `tenant_id` and group principals so 1%-selectivity users still maintain recall.\n"
                "2. **Two-Phase ACL (Coarse Index + Live Gate):** Index ACL principals in search shards for recall, then **always** validate top fused doc IDs against a live AuthZ service (Zanzibar/SpiceDB/Redis) before reranking.\n"
                "3. **Latency-Budgeted Reranking:** Fuse via RRF (`score = sum(1 / (60 + rank))`), check live ACLs, and pass only the top 20–30 authorized chunks to an FP16 GPU cross-encoder (~50ms).\n\n"
                "### Curveball Answer (< 1s Revocation vs. 10-Min Re-Index)\n"
                "- **Never rely solely on denormalized ACLs inside vector shards** as the security boundary.\n"
                "- Write folder revocations synchronously to the live AuthZ/ACL store (propagation `< 100ms`), and enforce a **mandatory live batch ACL filter** right after RRF fusion (before reranking or returning to the LLM). Async shard re-indexing then cleans up stale tags in the background for recall hygiene."
            ),
            "hints": [
                "Why does fetching top-50 from HNSW and post-filtering fail when a user can only read 1% of documents?",
                "How do you separate *recall filtering* (eventually consistent) from *security enforcement* (strongly consistent <1s)?",
                "Why should you run the live ACL filter *before* the expensive cross-encoder reranker?",
            ],
            "rubric": [
                {"id": "r1", "category": "Hybrid Fusion", "text": "Parallel BM25 + HNSW retrieval combined with RRF and latency-budgeted cross-encoder"},
                {"id": "r2", "category": "1% Selectivity", "text": "Inline bitmap pre-filtering in HNSW (avoiding broken post-filtering recall)"},
                {"id": "r3", "category": "ACL Curveball", "text": "Live real-time AuthZ verification gate achieving <1s revocation despite slow shard re-indexing"},
                {"id": "r4", "category": "Sharding", "text": "Tenant-partitioned shards with dedicated isolation for giant enterprise tenants"},
                {"id": "r5", "category": "SLO Budget", "text": "Explicit millisecond budget staying under 150ms p99 end-to-end"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "gateway", "Retrieval API", "1,500 QPS <150ms", 35, 120, "violet"),
                    _node("n2", "database", "BM25 Shards", "Lexical", 230, 50, "sky"),
                    _node("n3", "vectordb", "Filtered HNSW", "Inline bitmap", 230, 195, "amber"),
                    _node("n4", "firewall", "RRF + Live ACL", "<1s revocation", 435, 120, "rose"),
                    _node("n5", "llm", "Cross-Encoder", "Top-25 -> Top-10", 620, 120, "emerald"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Parallel", "solid"),
                    _edge("e2", "n1", "n3", "Parallel", "solid"),
                    _edge("e3", "n2", "n4", "Top-K", "solid"),
                    _edge("e4", "n3", "n4", "Top-K", "solid"),
                    _edge("e5", "n4", "n5", "Authorized only", "solid"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Reciprocal Rank Fusion + Live ACL Gate\n"
                "Fuse BM25 and Vector ranked lists using **RRF** (`k = 60`), strip any document whose live ACL is revoked or wrong-tenant, and return the Top-`M` docs.\n\n"
                "**Rules:**\n"
                "- Score of document `d` = `(1 / (60 + rank_bm25) if in BM25 else 0) + (1 / (60 + rank_vec) if in Vector else 0)` (ranks are 1-indexed).\n"
                "- Exclude any doc ID present in the `revoked` set OR not present in `allowed` set.\n"
                "- Sort remaining docs by **descending RRF score** (use scaled exact integer arithmetic or float tolerance `1e-12`, breaking ties by ascending lexicographical `doc_id`), and print the top `M` doc IDs (or `EMPTY` if none).\n\n"
                "**Input Format:**\n"
                "- Line 1: `M`\n"
                "- Line 2: `B` followed by `B` doc IDs in BM25 rank order\n"
                "- Line 3: `V` followed by `V` doc IDs in Vector rank order\n"
                "- Line 4: `A` followed by `A` allowed doc IDs\n"
                "- Line 5: `R` followed by `R` live-revoked doc IDs"
            ),
            "test_cases": [
                {
                    "case_name": "RRF ranks hybrid overlap first and strips live-revoked doc",
                    "input_data": "3\n4 d1 d2 d3 d4\n4 d3 d1 d5 d2\n5 d1 d2 d3 d4 d5\n1 d1\n",
                    "expected_output": "d3\nd2\nd5",
                    "is_sample": True,
                },
                {
                    "case_name": "Tie-break alphabetically when scores match",
                    "input_data": "2\n2 docB docA\n2 docA docB\n2 docA docB\n0\n",
                    "expected_output": "docA\ndocB",
                    "is_sample": True,
                },
                {
                    "case_name": "All candidates revoked returns EMPTY",
                    "input_data": "3\n2 x1 x2\n2 x2 x1\n2 x1 x2\n2 x1 x2\n",
                    "expected_output": "EMPTY",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 18
        {
            "number": 18,
            "slug": "realtime-streaming-guardrails-safety-firewall",
            "title": "Real-Time Streaming Guardrails & Safety Firewall Proxy",
            "difficulty": "Medium",
            "domains": ["AI", "Servers"],
            "topics": ["Security", "Streaming", "Guardrails", "Sliding Window"],
            "summary": "Design an inline AI safety proxy inspecting inbound prompts (injections, PII redaction) and outbound SSE token streams with sliding-window secret interception.",
            "scale_specs": [
                {"label": "Throughput", "value": "3,000 RPS", "detail": "inline security proxy"},
                {"label": "Added TTFT", "value": "< 30ms", "detail": "zero full-buffering"},
                {"label": "Protection", "value": "In + Out SSE", "detail": "split-token safe"},
            ],
            "description_md": (
                "Deploying LLMs in enterprise environments requires an inline **Guardrails Firewall** checking prompts for "
                "injections & PII on ingress, and scanning **live streamed output tokens** for leaked secrets or policy violations—"
                "without turning streaming UX back into a 10-second buffered wait."
            ),
            "requirements": {
                "functional": [
                    "Fast deterministic scanners (Aho-Corasick / regex) + lightweight ML safety classifiers",
                    "Reversible PII tokenization (`john@acme.com` -> `[EMAIL_1]` on ingress -> restored on egress if permitted)",
                    "Sliding-window output token buffer catching secrets split across multiple SSE chunks",
                    "Immediate stream termination + redaction notice on critical policy violation",
                ],
                "non_functional": [
                    "3,000 RPS; added TTFT `< 30ms`",
                    "Keep streaming latency smooth (hold back only a small tail window, never the whole response)",
                    "Configurable fail-closed (secrets/PII) vs. fail-open (non-critical ML classifier timeout) policy modes",
                ],
            },
            "core_focus": [
                {"title": "Sliding-Window Holdback Buffer", "detail": "Keep a trailing holdback buffer of `W` chars (e.g., 48–64 chars covering AWS/API key lengths); flush only safe prefix bytes before the holdback tail."},
                {"title": "Tiered Parallel Inspection", "detail": "Run sub-millisecond deterministic DFA/Aho-Corasick checks synchronously on every chunk; run lightweight classifier asynchronously on sentence/window boundaries."},
                {"title": "Reversible PII Vault", "detail": "Maintain an ephemeral per-request in-memory map (`[EMAIL_1] -> john@acme.com`) zeroed immediately upon stream close."},
                {"title": "Fail-Open vs. Fail-Closed Matrix", "detail": "Fail-closed for secret/PII leakage rules; configurable timeout fallback for ML moderation models to avoid total outage."},
            ],
            "curveball_md": (
                "A model streams an **AWS secret key split across 6 separate SSE chunks** (`AKIA`, `IOSF`, `ODNN`, `7EXA`, `MPLE`, `...`). "
                "If you flush token-by-token immediately, the secret has already reached the client's browser before any detector fires!"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    User[\"Client\"] -->|\"1. Prompt\"| In[\"Ingress Guard\\n(Regex + PII Vault + ML)\"]\n"
                "    In -->|\"Tokenized\\n[EMAIL_1]\"| LLM[\"LLM Backend\"]\n"
                "    LLM -->|\"2. Split SSE Chunks\"| Win[\"Sliding-Window Buffer\\n(Holdback W chars)\"]\n"
                "    Win -->|\"Secret Detected!\"| Kill[\"Redact / Terminate\\nStream Immediately\"]\n"
                "    Win -->|\"Verified Safe Prefix\"| User"
            ),
            "mermaid_reference": (
                "sequenceDiagram\n"
                "    participant M as Model SSE\n"
                "    participant B as Holdback Buffer (W=24 chars)\n"
                "    participant C as Client Browser\n"
                "    M->>B: chunk 1: 'Key is AKIA'\n"
                "    Note over B: len<=24 -> hold safely (0 secret bytes flushed)\n"
                "    M->>B: chunk 2: 'IOSFODNN7EXAMPLE'\n"
                "    Note over B: DFA matches AKIA[A-Z0-9]{16} inside window!\n"
                "    B->>B: Replace match with [REDACTED] (or abort stream)\n"
                "    B-->>C: Flush safe prefix + '[REDACTED]'"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Ingress Pipeline (< 20ms):** Run parallel Aho-Corasick / RE2 regex (0.3ms) + reversible PII tokenizer + quantized prompt-injection classifier (12ms ONNX). Strip raw PII before forwarding to cloud LLM.\n"
                "2. **Egress Holdback Window:** Maintain a `W`-byte trailing holdback buffer (sized to max secret/token pattern length, e.g. 48–64 bytes). On every chunk, scan the full buffer, flush only bytes strictly older than `len(buf) - W`, and flush the tail at `EOF`.\n"
                "3. **Prefix-Match Hold Extension:** If the tail begins with a partial trigger prefix (e.g., `AKIA`, `sk-`, `-----BEGIN`), temporarily pause flushing until the pattern resolves or mismatches.\n\n"
                "### Curveball Answer (6-Chunk Split Secret)\n"
                "- By holding back a **trailing window of `W` bytes** (only ~10–15 tokens = ~150ms of stream lag, zero TTFT buffering of the whole answer), all 6 fragments reassemble inside the holdback buffer **before a single byte of the secret leaves the proxy**.\n"
                "- The DFA catches the complete key inside the buffer and either replaces it with `[REDACTED]` or aborts the SSE stream cleanly."
            ),
            "hints": [
                "How many characters long is an AWS access key or OpenAI API key? That sets your minimum holdback window `W`.",
                "Why must you use linear-time regex engines (RE2 / Aho-Corasick) instead of backtracking PCRE on untrusted text?",
                "Remember to flush the remaining holdback buffer cleanly once the upstream sends `EOF`!",
            ],
            "rubric": [
                {"id": "r1", "category": "Streaming Window", "text": "Trailing holdback buffer catching secrets split across multiple SSE chunks before flush"},
                {"id": "r2", "category": "Ingress", "text": "Reversible per-request PII tokenization + fast prompt-injection checks <30ms TTFT"},
                {"id": "r3", "category": "Scanners", "text": "Linear-time Aho-Corasick/RE2 sync checks paired with async lightweight ML classifiers"},
                {"id": "r4", "category": "Termination", "text": "Clean redaction or immediate stream termination on critical violations + EOF flush"},
                {"id": "r5", "category": "Policy Modes", "text": "Explicit fail-closed (secrets/PII) vs fail-open (ML timeout) resilience design"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "client", "App Client", "3,000 RPS", 35, 120, "sky"),
                    _node("n2", "firewall", "Ingress Guard", "PII + Inject <30ms", 225, 55, "rose"),
                    _node("n3", "firewall", "Egress Window", "Holdback W chars", 225, 195, "violet"),
                    _node("n4", "llm", "LLM Upstream", "SSE stream", 460, 120, "emerald"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Raw prompt", "solid"),
                    _edge("e2", "n2", "n4", "PII-tokenized", "solid"),
                    _edge("e3", "n4", "n3", "Split SSE tokens", "solid"),
                    _edge("e4", "n3", "n1", "Safe flushed prefix", "solid"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Split-Chunk Sliding-Window Secret Redactor\n"
                "Simulate an SSE egress firewall with holdback window `W` that catches and redacts a forbidden secret pattern even when split across multiple chunks!\n\n"
                "**Rules:**\n"
                "- Forbidden token format: any exact substring starting with `SECRET_` followed by **4 uppercase alphanumeric chars** (total length = `11`, e.g. `SECRET_9X2A`).\n"
                "- Maintain a buffer `buf`. For each incoming chunk:\n"
                "  1. Append chunk to `buf`.\n"
                "  2. Replace every complete `SECRET_[A-Z0-9]{4}` match in `buf` with `[REDACTED]`.\n"
                "  3. Hold back the last `10` characters (`len - 1`, so no partial 11-char secret can ever leak!). Emit any prefix before those last 10 chars as `FLUSH:<text>` (only if non-empty).\n"
                "- After the final chunk (`EOF`), run one last replacement pass and emit remaining `buf` as `EOF:<text>` (or `EOF:` if empty).\n\n"
                "**Input Format:**\n"
                "- Line 1: `N` (number of chunks)\n"
                "- Next `N` lines: chunk text (non-empty strings, no spaces required to be trimmed inside; read full line minus trailing newline)"
            ),
            "test_cases": [
                {
                    "case_name": "Secret split across 4 chunks is redacted before flushing",
                    "input_data": "5\nHello world! Key=\nSEC\nRET_\n9X2A\n done.\n",
                    "expected_output": "FLUSH:Hello w\nFLUSH:orl\nFLUSH:d! K\nFLUSH:ey=\nFLUSH:[REDAC\nEOF:TED] done.",
                    "is_sample": True,
                },
                {
                    "case_name": "Clean text streams smoothly with 10-char holdback",
                    "input_data": "2\nabcdefghijklmno\npqrst\n",
                    "expected_output": "FLUSH:abcde\nFLUSH:fghij\nEOF:klmnopqrst",
                    "is_sample": True,
                },
                {
                    "case_name": "Back-to-back split secrets both redacted",
                    "input_data": "4\nSECRET_11\n11_SECRET\n_2222!\nend\n",
                    "expected_output": "FLUSH:[REDACT\nFLUSH:ED]_[\nFLUSH:RED\nEOF:ACTED]!end",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 19
        {
            "number": 19,
            "slug": "distributed-gpu-batch-job-queue-orchestrator",
            "title": "Distributed GPU Batch Job Queue & Worker Orchestrator",
            "difficulty": "Medium",
            "domains": ["Servers", "AI"],
            "topics": ["GPU Scheduling", "Fair Queuing", "Spot Preemption", "Fencing Tokens"],
            "summary": "Design a multi-tenant GPU job orchestrator across heterogeneous on-demand & spot nodes with Deficit Round Robin fairness, VRAM/weight affinity, and split-brain fencing.",
            "scale_specs": [
                {"label": "Queue / Fleet", "value": "50k jobs / 200 GPUs", "detail": "16 / 40 / 80GB VRAM"},
                {"label": "Fairness", "value": "DRR Multi-Tenant", "detail": "anti-monopoly"},
                {"label": "Spot Safety", "value": "2m Checkpoint", "detail": "fencing tokens"},
            ],
            "description_md": (
                "GPU clusters run diverse async workloads—fine-tuning, bulk PDF embeddings, video rendering—across mixed "
                "`16GB`, `40GB`, and `80GB` GPUs including cheap preemptible spot instances. "
                "Design an orchestrator that schedules fairly across tenants, matches VRAM & cached model weights, survives "
                "spot preemptions, and prevents split-brain checkpoint corruption."
            ),
            "requirements": {
                "functional": [
                    "Fair multi-tenant scheduling (Deficit Round Robin / WFQ) so 20k jobs from one tenant can't starve others",
                    "Resource-aware placement: match `vram_required` + prefer nodes with model weights warm on local NVMe",
                    "Lease-based heartbeats with graceful 2-minute spot-preemption checkpointing",
                    "Monotonic **fencing tokens** rejecting stale checkpoint writes from zombie workers",
                ],
                "non_functional": [
                    "50,000 queued jobs across 200 heterogeneous GPU workers",
                    "Minimize multi-GPU bin-packing fragmentation and cold 15GB model downloads",
                    "Zero silent data corruption or duplicate completed outputs on network partitions",
                ],
            },
            "core_focus": [
                {"title": "Deficit Round Robin (DRR) Fairness", "detail": "Maintain per-tenant virtual queues with weighted GPU-second quanta so bursty tenants never monopolize the fleet."},
                {"title": "VRAM Bin-Packing + Model Affinity", "detail": "Score candidate nodes by `best_fit_vram` (avoid wasting an 80GB GPU on a 12GB job) + `model_weight_cache_hit` bonus."},
                {"title": "Spot Preemption Handler", "detail": "Watch cloud metadata termination signal (2m warning), send `SIGTERM` to job, flush checkpoint to S3, and requeue cleanly."},
                {"title": "Fencing Tokens Against Split-Brain", "detail": "Each lease grants a strictly increasing `fence_token`. Object/checkpoint store rejects any write where `token < current_fence_token`."},
            ],
            "curveball_md": (
                "A worker loses network contact with the coordinator for **40 seconds** while still actively training on GPU—"
                "its lease expires and the job is reassigned to Worker B. Then **Worker A reconnects** and tries to overwrite the latest checkpoint!"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Tenants[\"Multi-Tenant Jobs\\n(50k queued)\"] --> DRR[\"DRR Fair Scheduler\\n(Per-Tenant Queues)\"]\n"
                "    DRR --> Match[\"VRAM Best-Fit +\\nWeight Locality\"]\n"
                "    Match -->|\"Lease + Fence #42\"| G1[\"Spot GPU (40GB)\\n2m Checkpoint Hook\"]\n"
                "    Match -->|\"Lease + Fence #43\"| G2[\"On-Demand GPU (80GB)\"]\n"
                "    G1 --x|\"Stale Fence #42\\nREJECTED!\"| Store[(\"Checkpoint Store\\n(CAS Fence Check)\")]\n"
                "    G2 -->|\"Valid Fence #43\"| Store"
            ),
            "mermaid_reference": (
                "sequenceDiagram\n"
                "    participant C as Coordinator\n"
                "    participant WA as Worker A (Partitioned)\n"
                "    participant WB as Worker B\n"
                "    participant S as Checkpoint Store (Fence-Guarded)\n"
                "    C->>WA: Grant Lease (job=J1, fence=10, ttl=30s)\n"
                "    Note over WA: Network drops 40s (still training!)\n"
                "    Note over C: Lease expires at t=30s -> issue fence=11\n"
                "    C->>WB: Grant Lease (job=J1, fence=11)\n"
                "    WB->>S: Write checkpoint (fence=11) -> ACCEPTED (max_fence=11)\n"
                "    WA->>S: Reconnects & writes stale checkpoint (fence=10)\n"
                "    S-->>WA: 409 FENCE_EXPIRED (10 < 11) -> Worker A aborts!"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Fair Multi-Tenant Scheduler:** Partition pending jobs into per-tenant queues drained by Weighted Deficit Round Robin (accounting for GPU-seconds, not just job count).\n"
                "2. **Placement Engine:** Filter workers with `free_vram >= req_vram`; prefer **best-fit** (16GB/40GB before 80GB) plus a strong score bonus if the 15GB model weights are already warm on local NVMe.\n"
                "3. **Spot Lifecycle:** Daemon listens for cloud preemption notice, signals worker to dump checkpoint within 90s, and marks node unschedulable.\n\n"
                "### Curveball Answer (40s Partition Split-Brain Write)\n"
                "- Leases alone NEVER prevent split-brain writes once a worker freezes or partitions.\n"
                "- Issue a strictly increasing **monotonic `fencing_token`** (`10`, `11`, ...) with every lease assignment. The checkpoint/metadata store persists `highest_fence` per job and atomically **rejects (`409 Conflict`) any write with `token < highest_fence`**."
            ),
            "hints": [
                "Why is a TTL lease alone insufficient to prevent Worker A from corrupting Worker B's checkpoint?",
                "How does placing a 12GB embedding job on an 80GB A100 hurt cluster utilization?",
                "Why should DRR charge tenants by GPU-seconds rather than raw job count?",
            ],
            "rubric": [
                {"id": "r1", "category": "Fairness", "text": "Per-tenant Deficit Round Robin / WFQ preventing single-tenant queue starvation"},
                {"id": "r2", "category": "Placement", "text": "VRAM best-fit bin-packing + NVMe model-weight locality preference"},
                {"id": "r3", "category": "Split-Brain", "text": "Monotonic fencing tokens enforced at the checkpoint/storage layer (curveball)"},
                {"id": "r4", "category": "Spot Resilience", "text": "2-minute preemption hook triggering checkpoint flush & clean requeue"},
                {"id": "r5", "category": "Leases", "text": "Heartbeat renewal & visibility timeout reclaiming crashed workers"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "queue", "Tenant DRR Queues", "50k jobs · Fair", 35, 120, "sky"),
                    _node("n2", "router", "GPU Orchestrator", "VRAM + Locality", 235, 120, "violet"),
                    _node("n3", "llm", "Spot GPUs (16/40G)", "2m checkpoint", 460, 50, "amber"),
                    _node("n4", "llm", "On-Demand (80G)", "Lease + Fence", 460, 195, "emerald"),
                    _node("n5", "storage", "Fenced Checkpoints", "Rejects stale token", 650, 120, "rose"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Fair dequeue", "solid"),
                    _edge("e2", "n2", "n3", "Fence #N", "solid"),
                    _edge("e3", "n2", "n4", "Fence #N+1", "solid"),
                    _edge("e4", "n4", "n5", "CAS write", "dashed"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: VRAM/Affinity GPU Placer & Fencing-Token Guard\n"
                "Implement the orchestrator's **GPU placement matcher** and **fencing-token checkpoint guard**.\n\n"
                "**Rules:**\n"
                "- `G` GPU workers (`0..G-1`), each has `(free_vram, cached_model)`.\n"
                "- `ASSIGN <job_id> <req_vram> <model>`:\n"
                "  - Eligible workers: `free_vram >= req_vram`.\n"
                "  - Ranking preference (best first):\n"
                "    1. Has `cached_model == model` (locality hit beats cold download)\n"
                "    2. Smallest `free_vram` (best-fit avoids wasting 80GB GPUs)\n"
                "    3. Lowest worker index\n"
                "  - If found: increment `job_fence[job_id]` (starting from 1), deduct `free_vram -= req_vram`, update `cached_model = model`, print `PLACED <job_id> G<idx> fence=<token>`.\n"
                "  - Else: print `WAIT <job_id>`.\n"
                "- `REASSIGN <job_id>` — lease expired on old worker; increment `job_fence[job_id]` and print `NEW_FENCE <job_id> <token>`.\n"
                "- `CHECKPOINT <job_id> <token>` — if `token >= job_fence[job_id]` (and job exists), print `ACCEPTED <job_id> <token>`; else print `REJECTED_STALE <job_id> <token>`.\n\n"
                "**Input Format:**\n"
                "- Line 1: `G`, next `G` lines: `<free_vram> <cached_model>`\n"
                "- Next line: `Q`, next `Q` lines: `ASSIGN ...`, `REASSIGN ...`, or `CHECKPOINT ...`"
            ),
            "test_cases": [
                {
                    "case_name": "Model locality & VRAM best-fit + fencing rejects stale worker",
                    "input_data": "3\n80 llama70b\n40 embed_v2\n16 embed_v2\n6\nASSIGN j1 12 embed_v2\nASSIGN j2 35 mistral\nCHECKPOINT j1 1\nREASSIGN j1\nCHECKPOINT j1 1\nCHECKPOINT j1 2\n",
                    "expected_output": "PLACED j1 G2 fence=1\nPLACED j2 G1 fence=1\nACCEPTED j1 1\nNEW_FENCE j1 2\nREJECTED_STALE j1 1\nACCEPTED j1 2",
                    "is_sample": True,
                },
                {
                    "case_name": "Job waits when no worker has enough VRAM",
                    "input_data": "2\n16 m1\n24 m2\n2\nASSIGN big 40 m1\nASSIGN small 16 m1\n",
                    "expected_output": "WAIT big\nPLACED small G0 fence=1",
                    "is_sample": True,
                },
                {
                    "case_name": "Locality hit beats smaller cold GPU",
                    "input_data": "2\n40 llama8b\n16 other\n1\nASSIGN j1 12 llama8b\n",
                    "expected_output": "PLACED j1 G0 fence=1",
                    "is_sample": False,
                },
            ],
        },
        # ------------------------------------------------------------------ 20
        {
            "number": 20,
            "slug": "shadow-traffic-canary-replay-harness",
            "title": "Shadow Traffic & Canary Replay Harness for Migrations",
            "difficulty": "Medium",
            "domains": ["Harnesses", "Servers"],
            "topics": ["Traffic Mirroring", "Canary Rollouts", "Backpressure", "Migrations"],
            "summary": "Design a zero-risk traffic-mirroring and diffing harness for migrating production inference APIs with strict prod isolation, PII scrubbing, and automated rollback gates.",
            "scale_specs": [
                {"label": "Prod Load", "value": "10,000 RPS", "detail": "1%–25% shadow sample"},
                {"label": "Prod Impact", "value": "< 1ms", "detail": "drop-on-overload"},
                {"label": "Safety", "value": "Read / Idem Only", "detail": "PII scrubbed diffs"},
            ],
            "description_md": (
                "Migrating a production inference API from Model A (or Server v1) to Model B (or Server v2) is risky even when "
                "offline evals look great. Design a **Shadow Traffic & Canary Replay Harness** that mirrors a configurable slice "
                "of live 10,000 RPS traffic asynchronously, compares responses & latencies, and triggers automated rollbacks—without "
                "ever adding latency to real users."
            ),
            "requirements": {
                "functional": [
                    "Configurable `1%–25%` shadow sampling with deterministic session stickiness",
                    "Safe handling of stateful/mutating writes (never blindly replay `POST /charge` or mutating tool calls)",
                    "PII scrubbing before persisting shadow diffs; automated comparison of HTTP status, p99 latency, JSON schema, and semantic match",
                    "Automated canary anomaly detection & instant rollback trigger",
                ],
                "non_functional": [
                    "10,000 prod RPS with strictly **`< 1ms`** added latency on the production hot path",
                    "Complete failure isolation: a slow or dead candidate backend must silently shed shadow load",
                    "Zero memory leak when shadow consumers lag behind production traffic",
                ],
            },
            "core_focus": [
                {"title": "Fire-and-Forget Non-Blocking Sidecar", "detail": "Copy sampled request bytes into a tiny fixed-capacity ring buffer with `try_send()`—if full, increment `shadow_dropped` metric and return immediately."},
                {"title": "Mutation & Side-Effect Isolation", "detail": "Mirror only read-only/idempotent endpoints (`GET`, pure inference `POST /completions`) or strip/mock side-effecting tool calls in candidate shadow mode."},
                {"title": "PII-Scrubbed Diff Pipeline", "detail": "Scrub emails/tokens/auth headers in memory before shipping `(prod_meta, cand_meta, schema_ok, sim_score)` to analytics."},
                {"title": "Canary Auto-Rollback Gate", "detail": "Track sliding-window error delta, schema-invalid rate, and p99 latency ratio; halt rollout automatically on breach."},
            ],
            "curveball_md": (
                "The candidate model is **40% slower** under 10% shadow traffic (`1,000 RPS`), and your **shadow queue fills to 100%**. "
                "How do you guarantee the shadow pipeline sheds load silently **without adding a single millisecond to production traffic**?"
            ),
            "mermaid_overview": (
                "flowchart LR\n"
                "    Prod[\"10k RPS Prod Traffic\"] --> Proxy[\"Edge / Sidecar\\n(<1ms hot path)\"]\n"
                "    Proxy -->|\"Sync Hot Path\"| V1[\"Prod Model / v1\"]\n"
                "    Proxy -.->|\"Non-blocking try_send\\n(Drop if full!)\"| Ring[\"Bounded Shadow Ring\\n(Fixed Cap)\"]\n"
                "    Ring --> Scrub[\"PII Scrubber +\\nSide-Effect Filter\"]\n"
                "    Scrub --> V2[\"Candidate Model / v2\"]\n"
                "    V1 & V2 -.-> Diff[\"Diff & Canary\\nRollback Gate\"]"
            ),
            "mermaid_reference": (
                "flowchart TB\n"
                "    Req[\"Prod Request\"] --> Sync[\"Forward to Prod v1 (Unblocked!)\"]\n"
                "    Req --> Sample{\"Deterministic Hash\\n<= sample_pct AND safe?\"}\n"
                "    Sample -->|\"Yes\"| Try{\"try_enqueue(bounded_ring)\"}\n"
                "    Try -->|\"Full (Candidate slow!)\"| Drop[\"Drop Silently + shadow_dropped++\\n(0ms impact on Prod!)\"]\n"
                "    Try -->|\"Queued\"| Pool[\"Isolated Shadow Worker Pool\\n(Separate sockets & CPU)\"]\n"
                "    Pool --> V2[\"Candidate v2 (Strict Timeout)\"]\n"
                "    V2 --> Diff[\"Compare Status / Schema / p99 -> Auto-Rollback\"]"
            ),
            "reference_md": (
                "### Recommended Architecture\n"
                "1. **Zero-Backpressure Fork:** In the proxy/sidecar, use a lock-free fixed-size channel (`try_send` / non-blocking ring) with capped byte memory (e.g., 32MB). Never `await` shadow enqueue or candidate I/O on the prod path.\n"
                "2. **Safe Replay Filter:** Allowlist pure inference & read routes; for agent/API routes with side effects, run candidate in **dry-run/mock-tool mode** so shadow never sends real emails or charges cards.\n"
                "3. **Automated Diff & Rollback:** Compute online status-code match, JSON schema validity, p99 latency ratio, and sampled embedding similarity; trigger automatic canary abort on threshold breach.\n\n"
                "### Curveball Answer (40% Slower Candidate Filling Shadow Queue)\n"
                "- **Strict Drop-on-Full Load Shedding:** The prod hot path calls **non-blocking `try_enqueue()`**. When the bounded shadow queue is full, it immediately drops the shadow copy and increments `shadow_dropped_total` (0 blocking, 0 memory growth, `< 0.1ms` prod impact).\n"
                "- **Adaptive Sampling:** A background controller sees `shadow_dropped > 0` and automatically dials down `sample_pct` (e.g., 10% -> 2%) while isolating shadow connections in a separate pool/thread group."
            ),
            "hints": [
                "What happens if your async shadow queue is unbounded when the candidate is 40% slower than prod?",
                "Why must the production path NEVER share connection pools or blocking queues with the shadow pipeline?",
                "How do you handle `POST /v1/chat/completions` safely vs. `POST /v1/billing/charge`?",
            ],
            "rubric": [
                {"id": "r1", "category": "Zero Impact", "text": "Non-blocking try_send into bounded ring with silent drop-on-full (curveball)"},
                {"id": "r2", "category": "Side Effects", "text": "Explicit allowlist / dry-run mocking preventing duplicate mutating writes"},
                {"id": "r3", "category": "Privacy", "text": "In-memory PII & auth-header scrubbing before storing shadow diffs"},
                {"id": "r4", "category": "Diffing", "text": "Automated status, schema, p99 latency, and semantic comparison"},
                {"id": "r5", "category": "Canary Gate", "text": "Deterministic session stickiness + automated regression rollback trigger"},
            ],
            "starter_diagram": {
                "nodes": [
                    _node("n1", "proxy", "Prod Sidecar", "10k RPS · <1ms", 35, 120, "violet"),
                    _node("n2", "llm", "Prod v1", "Sync hot path", 250, 50, "emerald"),
                    _node("n3", "queue", "Bounded Ring", "Drop-on-full", 250, 195, "amber"),
                    _node("n4", "llm", "Candidate v2", "Isolated pool", 470, 195, "sky"),
                    _node("n5", "service", "Diff & Rollback", "Schema / p99", 470, 50, "rose"),
                ],
                "edges": [
                    _edge("e1", "n1", "n2", "Sync prod", "solid"),
                    _edge("e2", "n1", "n3", "try_send (drop if full)", "dashed"),
                    _edge("e3", "n3", "n4", "Scrubbed replay", "solid"),
                    _edge("e4", "n4", "n5", "Compare vs v1", "dotted"),
                ],
            },
            "code_prompt_md": (
                "### Core Component Lab: Drop-on-Full Shadow Sampler & Canary Rollback Gate\n"
                "Simulate a **non-blocking bounded shadow queue** with safe-method filtering and automated canary gating.\n\n"
                "**Rules:**\n"
                "- Shadow queue has fixed capacity `QCAP`. Safe routes have `safe == 1` (mutating routes have `safe == 0` -> skip!).\n"
                "- Commands:\n"
                "  - `PROD <req_id> <bucket_0_99> <safe>`: if `safe == 0` or `bucket >= sample_pct`, ignore (not shadowed). Else if `queue_len < QCAP`, push `<req_id>` (`queued++`); else drop silently (`dropped++`).\n"
                "  - `DRAIN <k> <fail_count>`: candidate drains `d = min(k, queue_len)` shadow items; `fail_count` of them fail schema/status checks (`eval_total += d`, `eval_fail += fail_count`).\n"
                "- At the end, compute integer `fail_pct = (eval_fail * 100) // eval_total` (or `0` if `eval_total == 0`).\n"
                "- Verdict: `ROLLBACK` if `eval_total > 0` and `fail_pct > max_fail_pct`, else `HEALTHY`.\n"
                "- Print: `QUEUED=<queued> DROPPED=<dropped> EVAL=<eval_total> FAIL_PCT=<fail_pct>% <HEALTHY|ROLLBACK>`\n\n"
                "**Input Format:**\n"
                "- Line 1: `QCAP sample_pct max_fail_pct N`\n"
                "- Next `N` lines: `PROD ...` or `DRAIN ...`"
            ),
            "test_cases": [
                {
                    "case_name": "Queue sheds excess silently, skips mutating writes, gates canary",
                    "input_data": "2 25 10 7\nPROD r1 10 1\nPROD r2 20 1\nPROD r3 5 1\nPROD r4 10 0\nPROD r5 50 1\nDRAIN 2 1\nPROD r6 12 1\n",
                    "expected_output": "QUEUED=3 DROPPED=1 EVAL=2 FAIL_PCT=50% ROLLBACK",
                    "is_sample": True,
                },
                {
                    "case_name": "Healthy canary stays below failure threshold",
                    "input_data": "5 50 10 4\nPROD a 0 1\nPROD b 49 1\nPROD c 50 1\nDRAIN 2 0\n",
                    "expected_output": "QUEUED=2 DROPPED=0 EVAL=2 FAIL_PCT=0% HEALTHY",
                    "is_sample": True,
                },
                {
                    "case_name": "All mutating requests skipped cleanly",
                    "input_data": "3 100 5 3\nPROD m1 1 0\nPROD m2 2 0\nDRAIN 5 0\n",
                    "expected_output": "QUEUED=0 DROPPED=0 EVAL=0 FAIL_PCT=0% HEALTHY",
                    "is_sample": False,
                },
            ],
        },
    ]

    # Attach starter_doc_md and 4-language templates to every problem
    for p in problems:
        scale_hint = ", ".join(f"{s['label']}: {s['value']}" for s in p["scale_specs"])
        p["starter_doc_md"] = _starter_doc(p["title"], scale_hint, p["curveball_md"])
        p["templates"] = _starter_templates(
            f"SD #{p['number']}: {p['title']}",
            "Read stdin and print exact output to stdout (see Code Lab tab for spec).",
        )
        p["time_limit_ms"] = 2000

    return problems


def main() -> int:
    items = build_problems()
    assert len(items) == 20, f"Expected 20 problems, got {len(items)}"
    OUT_PATH.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(items)} system design problems -> {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
