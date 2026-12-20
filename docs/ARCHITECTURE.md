# 4Son System Architecture

**4Son** is a 100% local, offline-first software engineering practice platform. Every component—problem banks, code editors, diagram renderers, database persistence, compiler execution, SQLite query evaluation, and Linux/Git workspace sandboxing—runs locally on `127.0.0.1` without external accounts, cloud dependencies, or runtime CDN requests.

---

## 1. High-Level Topology

```mermaid
flowchart TB
    subgraph Browser["Frontend SPA (React 19 + TypeScript + Vite :6021)"]
        UI["Track Workspaces (DSA · SQL · Bash · Git · System Design)"]
        Monaco["Offline Monaco Editor (Local Web Workers)"]
        Visuals["Mermaid v11 + Node-Arrow SVG Canvas + Freehand Whiteboard"]
        Cache["SWR In-Memory Cache + Hover Prefetch + Command Palette (Ctrl+K)"]
    end

    subgraph API["Backend Engine (FastAPI + Uvicorn :6020)"]
        CoreRouter["Core & DSA Router (/api/*)"]
        SqlRouter["SQL Router (/api/sql/*)"]
        ShellRouter["Shell Router (/api/shell/*)"]
        SdRouter["System Design Router (/api/system-design/*)"]
        Stats["Unified Streak & Analytics Aggregator (backend/stats.py)"]
    end

    subgraph Judges["Local Execution & Sandboxing Judges"]
        CodeJudge["4-Lang Compiler Judge (Python · C · Rust · Java + LRU Binary Cache)"]
        SqliteJudge["Authorizer SQLite Judge (In-Memory :memory: + Opcode Timeout)"]
        WsJudge["Sandboxed Workspace Judge (Linux bubblewrap / rlimit + Git Graph Diff)"]
    end

    subgraph Storage["Local Persistence"]
        DB[("SQLite WAL Database (data/4son.db)")]
        Seeds["JSON Problem Banks (460 Problems in data/*.json)"]
    end

    UI --> Monaco
    UI --> Visuals
    UI --> Cache
    Cache <-->|"/api proxy"| CoreRouter
    Cache <-->|"/api/sql"| SqlRouter
    Cache <-->|"/api/shell"| ShellRouter
    Cache <-->|"/api/system-design"| SdRouter

    CoreRouter --> CodeJudge
    SdRouter --> CodeJudge
    SqlRouter --> SqliteJudge
    ShellRouter --> WsJudge

    CoreRouter --> Stats
    SqlRouter --> Stats
    ShellRouter --> Stats
    SdRouter --> Stats

    CoreRouter <--> DB
    SqlRouter <--> DB
    ShellRouter <--> DB
    SdRouter <--> DB
    Stats <--> DB
    Seeds -.->|"Auto-seed on first boot / make seed-*"| DB
```

---

## 2. Local Execution Judges (`backend/judge/`)

4Son isolates untrusted user solutions using three purpose-built local judges depending on the practice track.

### 2.1 Four-Language Compiler & Process Judge (`backend/judge/runner.py`)
Powers **DSA (`/problems`)** and **System Design Component Labs (`/system-design`)**.

- **Strictly Native Toolchains:**
  - **Python:** `python3 solution.py`
  - **C:** `gcc -O2 -std=c17 -pipe solution.c -lm -o solution`
  - **Rust:** `rustc -O solution.rs -o solution`
  - **Java:** `javac -encoding UTF-8 Main.java` $\rightarrow$ `java -Xmx256m -Xss64m Main` (receives `+1000 ms` JVM cold-start grace headroom)
- **Thread-Safe LRU Compiled Binary Cache (`_CompiledArtifactCache`):**
  - Stores up to `32` compiled artifacts keyed by `SHA-256(language + final_source)`.
  - Clicking **Run** (`Ctrl+'`) compiles once; immediately clicking **Submit** (`Ctrl+Enter`) reuses the cached binary with `0 ms` recompilation overhead.
- **Parallel Case Evaluation & Process-Group Containment:**
  - Test cases execute concurrently across up to `4` worker threads (`ThreadPoolExecutor`).
  - Each subprocess starts in its own session (`start_new_session=True`). On `time_limit_ms` expiration, the entire process group is terminated cleanly via `os.killpg(..., SIGKILL)` so forked children never leak.
  - `stdout` and `stderr` are streamed incrementally and capped at **64 KB** per stream.

### 2.2 Isolated In-Memory SQLite Judge (`backend/judge/sql_runner.py`)
Powers **SQL (`/sql`)**.

- **Per-Case Ephemeral `:memory:` Database:**
  - Each test case instantiates a fresh in-memory SQLite database, registers a cached `REGEXP` function, executes the problem's `schema_sql` and case `seed_sql`, and snapshots the seeded input tables for UI inspection.
- **Authorizer Sandbox (`set_authorizer`):**
  - Before executing user SQL, an authorizer hook is installed that denies `SQLITE_ATTACH`, `SQLITE_DETACH`, and mutating `SQLITE_PRAGMA` calls—preventing queries from reading or writing files on disk.
  - In `select` mode, DDL/DML actions (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`) are also rejected at the SQLite VM layer.
- **Deterministic Opcode Timeout (`set_progress_handler`):**
  - Checked every `10,000` SQLite virtual-machine instructions against a monotonic deadline (`time_limit_ms`), cleanly aborting runaway recursive CTEs or accidental Cartesian joins (`Time Limit Exceeded`).
- **Result Comparison:**
  - Supports `select` mode (exact row order when `order_sensitive = 1`, or canonical sorted multiset comparison when `order_sensitive = 0`, with `1e-6` floating-point tolerance) and `dml` mode (executes user mutation statement(s), then runs `verify_sql` to compare resulting table state).

### 2.3 Unified Sandboxed Workspace Judge (`backend/judge/workspace_runner.py`)
Powers **Bash (`/bash`)** and **Git (`/git`)**, plus the interactive **Sandbox Explorer**.

```mermaid
sequenceDiagram
    participant API as Shell Router
    participant Check as Static Constraint Check
    participant Setup as Stage 1: setup_sh
    participant Bwrap as Stage 2: bwrap / rlimit Sandbox
    participant Verify as Stage 3: stdout & verify_sh

    API->>Check: Strip comment lines & test forbidden/required regexes
    alt Pattern Violated
        Check-->>API: Verdict = Constraint Violation
    else Passed
        Check->>Setup: Populate <case_root>/sandbox/work (+ bare ../origin.git)
        Setup-->>API: Capture Initial File Tree & Git Graph Snapshot
        API->>Bwrap: Run user_solution.sh (--unshare-net --unshare-pid, RO /usr /bin /lib)
        Bwrap-->>API: stdout, stderr, exit_code, runtime_ms + After Snapshot
        API->>Verify: Compare normalized/multiset stdout & execute verify_sh
        Verify-->>API: Accepted / Wrong Answer / Runtime Error / TLE
    end
```

- **Pre-Execution Static Constraint Check:**
  - Strips `#` comment-only lines and validates `constraints_json` (`forbidden_patterns` such as `\bpython3?\b|\bperl\b|\bnode\b` on pure shell problems, and `required_patterns`). Violations short-circuit before spawning any subprocess.
- **Clean Directory Separation (`sandbox/` vs `meta/`):**
  - `<case_root>/sandbox/work` (working directory), `<case_root>/sandbox/home` (`HOME`), `<case_root>/sandbox/tmp` (`TMPDIR`).
  - `<case_root>/meta/user_solution.sh` and `<case_root>/meta/user_stdout.txt` live outside `sandbox/` so `ls -la` and `git status` inside `work/` remain pristine—and inside `bubblewrap`, `meta/` is not mounted at all while user code runs.
- **Deterministic Scrubbed Environment:**
  - Exports `LC_ALL=C.UTF-8`, `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `init.defaultBranch=main`, `GIT_TERMINAL_PROMPT=0`, `GIT_PAGER=cat`, `GIT_EDITOR=true`, and deterministic `GIT_AUTHOR_*` / `GIT_COMMITTER_*` identities and timestamps.
- **Two-Tier OS Isolation:**
  1. **Primary (`bubblewrap` / `bwrap`):** Unshares network (`--unshare-net`) and PID (`--unshare-pid`) namespaces, binds `/usr`, `/bin`, `/lib`, `/lib64`, and `/etc/alternatives` read-only, mounts a fresh `/proc` and `/dev`, and bind-mounts only `<case_root>/sandbox` read-write. Host files and the network are unreachable.
  2. **Fallback (`rlimit_fallback`):** When `bwrap` is absent or user namespaces are disabled by the host kernel, falls back automatically to an isolated process group with `RLIMIT_CPU`, `RLIMIT_FSIZE` (16 MB), and `RLIMIT_NPROC` (64).
- **Exploratory Sandbox Sessions:**
  - An in-memory 32-entry LRU session manager (15-minute idle TTL) backs `/api/shell/sandbox/reset` and `/api/shell/sandbox/exec`, letting learners run ad-hoc inspection commands (`ls -la`, `head`, `git log --graph`, `git status`) and copy successful commands straight into the editor.

---

## 3. SQLite WAL Database Schema (`backend/database.py`)

All persistence lives in a single SQLite database (`data/4son.db`, overrideable via `FOURSON_DB_PATH`). Connections enable:
- `PRAGMA journal_mode = WAL`
- `PRAGMA foreign_keys = ON`
- `PRAGMA synchronous = NORMAL`
- `PRAGMA temp_store = MEMORY`
- `PRAGMA cache_size = -16000` (16 MB page cache) and `PRAGMA mmap_size = 67108864` (64 MB mmap)

### Table Families

| Domain | Tables | Purpose |
| :--- | :--- | :--- |
| **Shared Identity & Streaks** | `profiles`, `daily_activity` | Local user profiles, preferred language, current/longest streak counters, and daily submission/accepted counts feeding the 52-week heatmap across **all 5 tracks**. |
| **DSA Track (200)** | `problems`, `topics`, `problem_topics`, `problem_templates`, `test_cases`, `submissions`, `user_drafts`, `user_notes` | Problem statements, 4-language templates (`python`, `c`, `rust`, `java`), sample/hidden stdin-stdout test cases, submission history, per-language drafts, and bookmarks/notes. |
| **SQL Track (100)** | `sql_problems`, `sql_topics`, `sql_problem_topics`, `sql_test_cases`, `sql_submissions`, `sql_drafts`, `sql_notes` | DDL schemas, structured column metadata, per-case `seed_sql` and expected tabular results, `select`/`dml` grading config, submissions, and drafts. |
| **Bash & Git Tracks (100 + 40)** | `shell_problems`, `shell_topics`, `shell_problem_topics`, `shell_test_cases`, `shell_submissions`, `shell_drafts`, `shell_notes` | Unified schema parameterized by `track IN ('bash', 'git')` and `grade_mode IN ('stdout', 'workspace', 'both')`, storing `setup_sh`, `expected_stdout`, `verify_sh`, and regex constraints. |
| **System Design Track (20)** | `sd_problems`, `sd_topics`, `sd_problem_topics`, `sd_templates`, `sd_test_cases`, `sd_drafts`, `sd_code_drafts`, `sd_code_submissions`, `sd_attempts`, `sd_notes` | Scale specs, overview & reference Mermaid charts, starter Node-Arrow JSON diagrams, self-review rubrics, whiteboard strokes, design doc drafts, completed snapshots, and 4-language Component Lab test cases. |

---

## 4. Frontend Bundle & Offline Rendering (`frontend/`)

- **Zero Runtime CDN Requests:**
  - `frontend/src/lib/monaco.ts` configures `@monaco-editor/react` against the locally bundled `monaco-editor` package and Vite `?worker` bundles so syntax highlighting and editing work completely offline.
  - `frontend/src/components/MermaidDiagram.tsx` renders Mermaid v11 flowcharts and sequence diagrams client-side with theme-synchronized dark/light palettes, zoom/pan modal view, and raw Mermaid source inspection.
- **Interactive System Design Canvases:**
  - `NodeArrowCanvas.tsx`: Drag-and-drop architecture diagrammer featuring **23 categorized component primitives** (Edge/CDN, Load Balancer, API Gateway, LLM/GPU Node, Vector DB, Agent Runtime, Queue/Stream, Cache, SQL/KV Store, Sandbox/VM, etc.) and **4 edge connector styles** (sync solid, async dashed, streaming animated, bidirectional), plus PNG/JSON export.
  - `FreehandCanvas.tsx`: HTML5 Canvas freehand whiteboard supporting pen, highlighter, line, arrow, rectangle, and eraser tools with undo/redo and auto-saved stroke serialization.
  - Both canvases can be independently toggled open or hidden from the workspace toolbar.
- **Code Splitting & Instant Navigation:**
  - `frontend/vite.config.ts` isolates heavy libraries into cacheable manual chunks (`monaco`, `mermaid`, `markdown`, `icons`, `vendor-react`), paired with `React.lazy` route boundaries in `App.tsx`.
  - `frontend/src/lib/api.ts` implements an in-memory SWR response cache with hover prefetching on problem rows so opening a problem workspace feels instantaneous.

---

## 5. REST API Overview

| Prefix | Key Endpoints | Description |
| :--- | :--- | :--- |
| `/api/system` | `GET /api/system/toolchains` | Detects installed `python3`, `gcc`, `rustc`, `javac`/`java`, `sqlite3`, `bash`, `git`, `awk`, `sed`, `grep`, and `sandbox_mode` (`bubblewrap` vs `rlimit_fallback`). |
| `/api/profiles` | `GET / POST /api/profiles`, `PATCH /api/profiles/{id}`, `GET /api/profiles/{id}/stats` | Local profile CRUD, streak counters, 365-day heatmap series, and per-track mastery breakdown across DSA, SQL, Bash, Git, and System Design. |
| `/api` (DSA) | `GET /api/problems`, `GET /api/problems/random`, `GET /api/problems/{slug}`, `POST /api/execute/run`, `POST /api/execute/submit`, `PUT /api/drafts`, `PUT /api/notes`, `GET /api/submissions`, `POST /api/admin/import` | DSA problem bank browsing, 4-language execution, submission recording, auto-save drafts, notes/bookmarks, and bulk JSON import. |
| `/api/sql` | `GET /api/sql/problems`, `GET /api/sql/problems/random`, `GET /api/sql/problems/{slug}`, `POST /api/sql/execute/run`, `POST /api/sql/execute/submit`, `PUT /api/sql/drafts`, `PUT /api/sql/notes`, `GET /api/sql/submissions`, `POST /api/sql/admin/import` | Case-based SQLite problem bank, tabular run/submit execution, drafts, notes, and bulk JSON import. |
| `/api/shell` | `GET /api/shell/problems?track=bash\|git`, `GET /api/shell/problems/random`, `GET /api/shell/problems/{slug}`, `POST /api/shell/execute/run`, `POST /api/shell/execute/submit`, `POST /api/shell/sandbox/reset`, `POST /api/shell/sandbox/exec`, `PUT /api/shell/drafts`, `PUT /api/shell/notes`, `GET /api/shell/submissions`, `POST /api/admin/import-shell` | Bash & Git problem banks, initial workspace/Git graph snapshotting, sandboxed run/submit grading, and interactive Sandbox Explorer sessions. |
| `/api/system-design` | `GET /api/system-design/problems`, `GET /api/system-design/problems/random`, `GET /api/system-design/problems/{slug}`, `PUT /api/system-design/drafts`, `PUT /api/system-design/code-drafts`, `PUT /api/system-design/notes`, `POST /api/system-design/attempts`, `GET /api/system-design/attempts`, `POST /api/system-design/execute/run`, `POST /api/system-design/execute/submit`, `GET /api/system-design/submissions`, `POST /api/system-design/admin/import` | System Design prompts, design doc + Node-Arrow + Whiteboard auto-save, rubric attempt snapshots, and 4-language Component Lab judge endpoints. |
