# 04 — Performance, Judge Architecture & Database Schema Specification

> Part of [PLAN.md](../../PLAN.md). Covers backend/judge execution speed, memory sandboxing, SQLite query efficiency, frontend rendering/bundle optimizations, and all additive database migrations.

---

## `PERF-1` Backend & Judge Optimizations

### `PERF-1.1` Precomputed Bash, Git & SQL Sample Previews
- **Bottleneck:** `GET /api/shell/problems/{slug}` runs `preview_shell_case()` live for every sample case—even on table-row hover prefetches (`prefetchShellProblemDetail`). A Git problem with 2 sample cases spawns ~12 subprocesses (`setup_sh` + 5 `git` commands per case). Similarly, `GET /api/sql/problems/{slug}` rebuilds in-memory SQLite tables on every GET.
- **Fix:**
  - Precompute initial file-tree/Git snapshots (`preview_json`) in `import_shell_problems.py` and initial table previews (`preview_tables_json`) in `import_sql_problems.py`, persisting them on test-case rows (`DB-1`).
  - Keep an in-memory LRU cache keyed by `sha256(setup_sh)` / `sha256(schema_sql + seed_sql)` as fallback for legacy rows.
  - Result: Hover prefetch and workspace load drop from ~150–300 ms of subprocess churn to **< 1 ms** SQLite reads.

### `PERF-1.2` Unified `bwrap` / `rlimit` Sandboxing & `memory_limit_mb` Enforcement
- **Gap:** `problems.memory_limit_mb` exists in SQLite, but `backend/judge/runner.py` only passes a hardcoded `-Xmx256m` to Java and enforces **zero memory or process limits** on C, Rust, or Python.
- **Fix:**
  - Extract shared sandbox helpers (`_probe_bwrap`, `_build_bwrap_cmd`, `_make_rlimit_preexec`) from `workspace_runner.py` into `backend/judge/sandbox.py` and reuse across both `runner.py` and `workspace_runner.py`.
  - Dynamically pass `-Xmx{memory_limit_mb}m` for Java and enforce `RLIMIT_AS` + `RLIMIT_NPROC` for C, Rust, and Python.
  - Record peak child RSS (`ru_maxrss` via `os.wait4` / `resource.getrusage`) to return `memory_kb` and detect **`Memory Limit Exceeded`** (`DB-2`).

### `PERF-1.3` Parallel Case Evaluation & Isolated Per-Case Working Directories
- **Bug & Bottleneck:** During parallel `Run`, `runner.py` threads share the exact same `workdir` (risking file races). During `Submit`, test cases execute sequentially, causing 15–40 cold JVM boots for Java (~100–180 ms each) and serial setup/verify latency in `workspace_runner.py`.
- **Fix:**
  - Assign every case execution its own isolated `workdir / f"case_{idx}"` directory.
  - Execute `Submit` cases in bounded parallel chunks (`ThreadPoolExecutor`, 4 workers) with early cancellation on first failure across `runner.py`, `sql_runner.py`, and `workspace_runner.py`.
  - Support single-process multi-case batch harnesses for driver-mode DSA problems to measure algorithmic runtime cleanly without process-boot noise.

### `PERF-1.4` Unified FTS5 Search Index & Slim History Payloads
- **Command Palette Fan-Out:** Replace `CommandPalette`'s 5 simultaneous full-list HTTP calls with one `GET /api/search/index?profile_id=...` backed by SQLite FTS5 (`DB-3`), returning `{ section, id, number, slug, title, difficulty, topics, status }` in **< 2 ms**.
- **Heavy History Blobs:** Update `GET /api/submissions`, `/api/sql/submissions`, `/api/shell/submissions`, and `/api/system-design/attempts` to return compact metadata columns only (omitting full `code`, `failed_case_json`, `doc_md`, `diagram_json`, and multi-thousand-point `whiteboard_json` arrays).
- Add detail endpoints (`GET /api/submissions/{id}`, `/api/sql/submissions/{id}`, `/api/shell/submissions/{id}`, `/api/system-design/attempts/{id}`) fetched lazily when inspecting a modal or restoring a snapshot.

### `PERF-1.5` Persistent SQLite Page Cache, SQL-Level Filtering & Production Serve Mode
- **Thread-Local Read Connections:** `open_connection()` currently sets `PRAGMA cache_size = -16000` (16 MB) and `mmap_size = 64 MB`, then `get_db()` immediately closes the connection after each request—discarding the cache. Maintain reusable thread-local connections so SQLite's page cache stays warm across requests.
- **SQL-Level Filtering:** Move `difficulty`, `source`, `topic`, `status`, `bookmarked`, and `search` filters out of Python loops (`backend/main.py`, `routers/sql.py`, `routers/shell.py`, `routers/system_design.py`) into parameterized SQL queries so banks scale smoothly to thousands of problems.
- **Single-Port Production Mode (`make serve` / `./start.sh --prod`):** Mount prebuilt `frontend/dist` directly on FastAPI (`StaticFiles(html=True)`) without `uvicorn --reload` or the Vite dev server to eliminate watcher RAM overhead during daily practice.

---

## `PERF-2` Frontend Rendering & Bundle Optimizations

### `PERF-2.1` Isolated `<PracticeTimer />` Leaf Component
- Move `timerSec` and its 1-second `setInterval` out of `ProblemWorkspacePage`, `SqlWorkspacePage`, `ShellWorkspacePage`, and `SystemDesignWorkspacePage` into a memoized `<PracticeTimer ref={timerRef} />` leaf inside `<WorkspaceHeader>`.
- Read elapsed seconds imperatively via `timerRef.current.getSeconds()` on Submit/Snapshot, cutting idle workspace parent re-renders from 60/min to **0**.

### `PERF-2.2` Two-Layer `FreehandCanvas` & Deferred `NodeArrowCanvas` Serialization
- **`FreehandCanvas.tsx`:** Split into a static base `<canvas>` (background, dot grid, committed strokes—redrawn only on commit, undo/redo, theme change, or resize) and a lightweight overlay `<canvas>` (active stroke only) for locked 120 fps sketching without reallocating canvas backing stores on every `pointermove`.
- **`NodeArrowCanvas.tsx`:** Hold active node drag offsets in local component state during `pointermove`, committing `onChange` and running `JSON.stringify` only on `pointerup` (or inside the autosave debounce callback).

### `PERF-2.3` Lazy Mermaid Loading & Client-Side Table Virtualization
- **Defer 2.5 MB Mermaid Bundle:** Convert static `import mermaid from "mermaid"` in `MermaidDiagram.tsx` to dynamic `const { default: mermaid } = await import("mermaid")` inside the render effect so opening System Design does not download 2.5 MB until a diagram is actually visible.
- **Virtualized Single-Scroll Tables:** Virtualize rows inside `<TrackListLayout>` (e.g., `@tanstack/react-virtual`) whenever filtered row count exceeds `100`, keeping filtering and scrolling instant even with 2,000+ imported problems—without pagination buttons.

---

## Additive SQLite Schema Migrations (`backend/database.py`)

All migrations execute idempotently inside `init_db()` with zero breaking changes to existing `data/4son.db` data:

| ID | Migration | Phase |
| :--- | :--- | :--- |
| `DB-1` | `ALTER TABLE shell_test_cases ADD COLUMN preview_json TEXT;` and `ALTER TABLE sql_test_cases ADD COLUMN preview_tables_json TEXT;` | Phase 4 |
| `DB-2` | Add `memory_kb INTEGER` column to `submissions` and `sd_code_submissions`; widen status constraint to allow `'Memory Limit Exceeded'`. | Phase 4 |
| `DB-3` | Create `search_index_fts` (`VIRTUAL TABLE ... USING fts5(track, problem_id UNINDEXED, number, slug, title, topics)`) synchronized during seed/import. | Phase 4 |
| `DB-4` | Create `review_cards (profile_id, track, problem_id, interval_days, ease_factor, repetitions, due_date, last_reviewed_at, PRIMARY KEY (profile_id, track, problem_id))`. | Phase 6 |
| `DB-5` | Create `study_lists (id, profile_id, name, description, created_at)` and `study_list_items (list_id, track, problem_id, order_index, PRIMARY KEY (list_id, track, problem_id))`. | Phase 6 |
| `DB-6` | Create `interview_sessions (id, profile_id, title, duration_sec, started_at, finished_at, config_json)` and `interview_session_items (session_id, track, problem_id, status, elapsed_sec, submission_id)`. | Phase 6 |
