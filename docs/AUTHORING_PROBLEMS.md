# Authoring & Importing Custom Problems

4Son ships with **460 problems** out of the box (`data/4son_*.json`), and every track supports idempotent bulk JSON import via both CLI scripts (`Makefile`) and REST endpoints. Upserts are keyed by `slug`, so re-importing an updated JSON pack safely updates problem metadata, templates, and test cases without breaking existing user profiles.

---

## 1. Import Commands & Endpoints

| Track | Default Bank File | CLI Import (Upsert / Replace) | REST Endpoint |
| :--- | :--- | :--- | :--- |
| **DSA** | `data/4son_200_problems.json` | `make import FILE=my_dsa.json` | `POST /api/admin/import` |
| **SQL** | `data/4son_100_sql_problems.json` | `make import-sql FILE=my_sql.json` | `POST /api/sql/admin/import` |
| **Bash** | `data/4son_100_bash_problems.json` | `make import-shell FILE=my_bash.json` | `POST /api/admin/import-shell` |
| **Git** | `data/4son_40_git_problems.json` | `make import-shell FILE=my_git.json` | `POST /api/admin/import-shell` |
| **System Design** | `data/4son_system_design_20.json` | `make import-sd FILE=my_sd.json` | `POST /api/system-design/admin/import` |

> **Tip:** To reset any track back to its canonical built-in bank, run `make seed` (DSA), `make seed-sql` (SQL), `make seed-shell` (100 Bash + 40 Git), or `make seed-sd` (20 System Design).

---

## 2. DSA Problem JSON Schema (`backend/scripts/import_problems.py`)

Each file is a JSON array of problem objects containing starter templates for all four supported languages (`python`, `c`, `rust`, `java`).

```json
[
  {
    "number": 201,
    "slug": "sum-of-distinct-elements",
    "title": "Sum of Distinct Elements",
    "difficulty": "Easy",
    "source": "LeetCode",
    "source_url": null,
    "topics": ["Array", "Hashing"],
    "io_mode": "stdio",
    "time_limit_ms": 2000,
    "memory_limit_mb": 256,
    "description_md": "Given `n` integers, print the sum of all distinct values.\n\n### Input Format\n- Line 1: `n`\n- Line 2: `n` space-separated integers",
    "constraints_md": "- `1 <= n <= 10^5`\n- `-10^9 <= a[i] <= 10^9`",
    "examples": [
      {
        "input": "5\n1 2 2 3 1",
        "output": "6",
        "explanation": "Distinct values are {1, 2, 3}, whose sum is 6."
      }
    ],
    "hints": [
      "Insert elements into a hash set or sort the array first."
    ],
    "templates": {
      "python": {
        "starter_code": "import sys\n\n# Read from stdin and print to stdout.\n",
        "driver_code": null,
        "reference_solution": "import sys\ndata = list(map(int, sys.stdin.read().split()))\nprint(sum(set(data[1:1 + data[0]])))\n"
      },
      "c": {
        "starter_code": "#include <stdio.h>\n\nint main(void) {\n    return 0;\n}\n",
        "driver_code": null,
        "reference_solution": null
      },
      "rust": {
        "starter_code": "use std::io::{self, Read};\n\nfn main() {\n}\n",
        "driver_code": null,
        "reference_solution": null
      },
      "java": {
        "starter_code": "public class Main {\n    public static void main(String[] args) throws Exception {\n    }\n}\n",
        "driver_code": null,
        "reference_solution": null
      }
    },
    "test_cases": [
      { "input": "5\n1 2 2 3 1", "expected_output": "6", "is_sample": true },
      { "input": "3\n-4 -4 -4", "expected_output": "-4", "is_sample": false }
    ]
  }
]
```

**Notes:**
- `source` must be one of `"LeetCode"`, `"HackerRank"`, or `"CodeChef"`.
- In Java, the entry-point class must be `public class Main`.
- If `io_mode` is `"driver"`, `driver_code` may include a `// {{USER_CODE}}` (or `# {{USER_CODE}}`) placeholder where the learner's snippet is spliced before compilation.

---

## 3. SQL Problem JSON Schema (`backend/scripts/import_sql_problems.py`)

SQL problems run against an isolated in-memory SQLite engine. Column metadata for the visual Table Schema viewer is parsed automatically from `schema_sql` (or supplied explicitly via `schema_meta`).

```json
[
  {
    "number": 101,
    "slug": "active-paid-workspaces",
    "title": "Active Paid Workspaces",
    "difficulty": "Easy",
    "source": "4Son Original",
    "source_url": null,
    "topics": ["Filtering", "Aggregations & HAVING"],
    "order_sensitive": true,
    "query_mode": "select",
    "verify_sql": null,
    "time_limit_ms": 2000,
    "description_md": "Return `workspace_id` and `seat_count` for paid workspaces with at least `5` seats, ordered by `seat_count` descending, then `workspace_id` ascending.",
    "schema_sql": "CREATE TABLE Workspaces (\n    workspace_id INTEGER PRIMARY KEY,\n    plan TEXT NOT NULL,\n    seat_count INTEGER NOT NULL\n);\n",
    "examples": [
      {
        "input": "Workspaces: (1, 'pro', 8), (2, 'free', 12), (3, 'enterprise', 25)",
        "output": "workspace_id | seat_count\n3            | 25\n1            | 8",
        "explanation": "Workspace 2 is on the free plan and excluded."
      }
    ],
    "hints": [
      "Filter `plan != 'free'` and `seat_count >= 5`, then sort with `ORDER BY seat_count DESC, workspace_id ASC`."
    ],
    "starter_sql": "-- Write your SQLite query below.\n",
    "reference_sql": "SELECT workspace_id, seat_count\nFROM Workspaces\nWHERE plan != 'free' AND seat_count >= 5\nORDER BY seat_count DESC, workspace_id ASC;",
    "test_cases": [
      {
        "case_name": "Mixed plans",
        "seed_sql": "INSERT INTO Workspaces VALUES (1, 'pro', 8), (2, 'free', 12), (3, 'enterprise', 25);",
        "expected_columns": ["workspace_id", "seat_count"],
        "expected_rows": [[3, 25], [1, 8]],
        "is_sample": true
      }
    ]
  }
]
```

**Notes:**
- Set `"order_sensitive": false` when the problem allows rows in any order.
- For `UPDATE` / `DELETE` tasks, set `"query_mode": "dml"` and provide `"verify_sql": "SELECT * FROM Workspaces ORDER BY workspace_id;"` so the judge evaluates table state after the user's mutation runs.

---

## 4. Bash & Git Problem JSON Schema (`backend/scripts/import_shell_problems.py`)

Both `"track": "bash"` and `"track": "git"` share the unified Workspace Judge schema.

### Grading Modes (`grade_mode`)
- `"stdout"`: Compares user `stdout` against `expected_stdout` (exact line order when `stdout_order_sensitive: true`, or sorted multiset of lines when `false`).
- `"workspace"`: Executes `verify_sh` inside `<case_root>/sandbox/work` after the user script completes (`exit 0` = pass; non-zero = `Wrong Answer` surfacing `verify_sh`'s `stderr` diagnostic).
- `"both"`: Requires **both** `expected_stdout` match and `verify_sh` exit `0`.

```json
[
  {
    "number": 101,
    "slug": "bash-top-5xx-endpoints",
    "title": "Top 3 Endpoints Returning HTTP 5xx",
    "track": "bash",
    "difficulty": "Easy",
    "source": "4Son Original",
    "source_url": null,
    "topics": ["Log Forensics", "Pipelines", "awk"],
    "grade_mode": "stdout",
    "stdout_order_sensitive": true,
    "expected_exit_code": 0,
    "allow_nonzero_user_exit": false,
    "time_limit_ms": 3000,
    "description_md": "Given `access.log` (`IP STATUS PATH`), print the top 3 paths returning `5xx` status codes as `<count> <path>`, ordered by count descending then path ascending.",
    "constraints_md": "- Use standard POSIX/GNU shell utilities.\n- Do not invoke Python, Perl, Ruby, or Node.",
    "constraints": {
      "forbidden_patterns": ["\\bpython3?\\b", "\\bperl\\b", "\\bruby\\b", "\\bnode\\b"],
      "required_patterns": []
    },
    "examples": [
      {
        "input": "10.0.0.1 502 /v1/chat\n10.0.0.2 200 /health\n10.0.0.3 503 /v1/chat",
        "output": "2 /v1/chat",
        "explanation": "Both 502 and 503 are 5xx responses on /v1/chat."
      }
    ],
    "hints": [
      "Match `$2 >= 500 && $2 < 600` in `awk`, then `sort | uniq -c | sort -k1,1nr -k2,2 | head -n 3`."
    ],
    "starter_code": "#!/usr/bin/env bash\n# Write your Bash solution below.\n",
    "reference_solution": "awk '$2 >= 500 && $2 < 600 { print $3 }' access.log | sort | uniq -c | sort -k1,1nr -k2,2 | head -n 3 | awk '{ print $1, $2 }'\n",
    "test_cases": [
      {
        "case_name": "Sample log",
        "setup_sh": "cat <<'EOF' > access.log\n10.0.0.1 502 /v1/chat\n10.0.0.2 200 /health\n10.0.0.3 503 /v1/chat\nEOF",
        "stdin_data": null,
        "expected_stdout": "2 /v1/chat",
        "verify_sh": null,
        "is_sample": true
      }
    ]
  }
]
```

### Authoring Tips for Git Problems
1. **Deterministic Commit SHAs:** The Workspace Judge sets `GIT_AUTHOR_DATE` and `GIT_COMMITTER_DATE` to `2026-01-01T10:00:00Z` and `init.defaultBranch=main`. If a test case creates multiple commits where distinct timestamps matter (e.g., `git log --since` or reflog ordering), advance timestamps explicitly in `setup_sh` (`GIT_COMMITTER_DATE="2026-01-01T10:05:00Z" git commit ...`).
2. **Local Bare Remotes:** Because network access is disabled inside `bubblewrap` (`--unshare-net`), simulate remote workflows (`push`, `fetch --prune`, `pull --rebase`) by initializing a bare remote in the parent sandbox directory inside `setup_sh`:
   ```bash
   git init --bare ../origin.git
   git init -b main
   git remote add origin ../origin.git
   ```
   `<case_root>/sandbox` is writable inside `bwrap`, while `work/` is `<case_root>/sandbox/work`, so `../origin.git` resolves cleanly inside the isolated sandbox!

---

## 5. System Design Problem JSON Schema (`backend/scripts/import_system_design.py`)

Each System Design prompt combines architectural requirements, two offline Mermaid diagrams (`mermaid_overview` and `mermaid_reference`), a starter Node-Arrow graph (`starter_diagram`), a self-review rubric (`rubric`), and a runnable 4-language Component Lab (`templates` + `test_cases`).

```json
[
  {
    "number": 21,
    "slug": "distributed-webhook-delivery-engine",
    "title": "At-Least-Once Webhook Delivery Engine",
    "difficulty": "Medium",
    "domains": ["Servers", "Harnesses"],
    "topics": ["Retries & Backoff", "Idempotency", "Dead-Letter Queues"],
    "summary": "Design an outbound webhook dispatcher delivering 5,000 events/sec to unreliable third-party HTTPS endpoints without head-of-line blocking.",
    "scale_specs": [
      { "label": "INGEST RATE", "value": "5,000 events/s", "detail": "25k/s peak burst" },
      { "label": "FAST-PATH SLA", "value": "< 2s p95", "detail": "healthy endpoints" },
      { "label": "RETRY HORIZON", "value": "24 hours", "detail": "exponential backoff + jitter" }
    ],
    "description_md": " Design a multi-tenant outbound webhook delivery service...",
    "requirements": {
      "functional": ["HMAC-SHA256 payload signing with rotating secrets"],
      "non_functional": ["Slow tenant endpoints must never stall healthy tenants"]
    },
    "core_focus": ["Per-endpoint circuit breaking", "Partitioned retry scheduling"],
    "curveball_md": "A top tenant's endpoint hangs for 29 seconds on every request before returning HTTP 500.",
    "mermaid_overview": "flowchart LR\n  Prod[\"Event Producer\"] --> Outbox[\"Transactional Outbox\"]\n  Outbox --> Workers[\"Delivery Workers\"]\n  Workers --> Target[\"Tenant HTTPS Endpoint\"]",
    "mermaid_reference": "flowchart LR\n  Outbox[\"Outbox Poller\"] --> FastQ[\"Fast Lane Queue\"]\n  FastQ --> Pool[\"Per-Tenant Concurrency Limiter\"]\n  Pool -->|\"5xx / Timeout\"| RetryZ[\"Delayed Retry Wheel\"]\n  RetryZ -->|\"Max Attempts\"| DLQ[\"Dead-Letter Store\"]",
    "reference_md": "### Reference Notes\nSeparate fast-path delivery queues from delayed retry tiers...",
    "hints": ["Bound in-flight concurrency per destination host so one slow webhook cannot exhaust worker sockets."],
    "rubric": [
      { "id": "r1", "category": "Reliability", "item": "Uses transactional outbox or durable log before acknowledging event ingest." },
      { "id": "r2", "category": "Isolation", "item": "Enforces per-destination concurrency caps + circuit breakers." }
    ],
    "starter_doc_md": "# At-Least-Once Webhook Delivery Engine\n\n## 1. Delivery Guarantees & Signing\n",
    "starter_diagram": {
      "nodes": [
        { "id": "n1", "type": "service", "label": "Event API", "sublabel": "5k events/s", "x": 80, "y": 140 },
        { "id": "n2", "type": "queue", "label": "Fast Queue", "sublabel": "Partitioned", "x": 320, "y": 140 },
        { "id": "n3", "type": "worker", "label": "Dispatcher Pool", "sublabel": "HMAC + Timeout", "x": 560, "y": 140 }
      ],
      "edges": [
        { "id": "e1", "from": "n1", "to": "n2", "label": "enqueue", "style": "solid" },
        { "id": "e2", "from": "n2", "to": "n3", "label": "pull batch", "style": "dashed" }
      ]
    },
    "code_prompt_md": "Implement deterministic truncated exponential backoff schedule calculation...",
    "time_limit_ms": 2000,
    "templates": {
      "python": { "starter_code": "import sys\n" },
      "c": { "starter_code": "#include <stdio.h>\nint main(void) { return 0; }\n" },
      "rust": { "starter_code": "fn main() {}\n" },
      "java": { "starter_code": "public class Main { public static void main(String[] args) {} }\n" }
    },
    "test_cases": [
      { "case_name": "Standard backoff", "input": "3 100 1000", "expected_output": "100 200 400", "is_sample": true }
    ]
  }
]
```
