# 03 — Core Feature Expansions Specification

> Part of [PLAN.md](../../PLAN.md). Defines product features that unlock existing local data, strengthen interview retention, and deepen offline practice workflows.

---

## `FEAT-1` Spoiler-Gated Reference Solutions & Monaco Diff Editor

### Context
SQL (`100` problems in `data/4son_100_sql_problems.json`), Bash (`100` in `data/4son_100_bash_problems.json`), and Git (`40` in `data/4son_40_git_problems.json`) **already store `reference_sql` / `reference_solution` in `data/4son.db`**, and `problem_templates` already includes a `reference_solution` column for DSA—yet only System Design exposes a Reference tab.

### Design
- **Backend:** Expose `has_reference: bool` and `reference_solution` (per language for DSA, single string for SQL/Bash/Git) on detail endpoints (`GET /api/problems/{slug}`, `/api/sql/problems/{slug}`, `/api/shell/problems/{slug}`).
- **Frontend (`ReferenceSolutionPanel.tsx`):**
  - Add a **Reference** tab to the left panel across DSA, SQL, and Bash/Git workspaces.
  - **Progressive Spoiler Gate:** Automatically unlocked when `problem.status === "Solved"`; otherwise gated behind an explicit *"Reveal Reference Solution"* confirmation state.
  - **Side-by-Side Diff:** Include a *"Compare with My Code"* toggle that renders Monaco's bundled `DiffEditor` (`Your Draft` ↔ `Reference Solution`) with zero new npm dependencies.

---

## `FEAT-2` DSA I/O Snippets & Driver Mode Support

### Context
All 200 seeded DSA problems currently use `io_mode = "stdio"` with a blank starter comment, causing tedious stdin parsing boilerplate in C, Rust, and Java (especially for trees, graphs, and matrices). Meanwhile, `backend/judge/runner.py` already supports `{{USER_CODE}}` driver injection.

### Design
1. **1-Click I/O & Data-Structure Snippet Injector (Works immediately for all 200 problems):**
   - Toolbar dropdown in `ProblemWorkspacePage` offering language-specific offline snippets for **Python**, **C**, **Rust**, and **Java**: *Fast Stdin Reader*, *Array / Matrix Parser*, *ListNode / TreeNode Builder*, *Graph Adjacency List*, *Disjoint Set (DSU)*, and *Min/Max Heap*.
   - Inserts cleanly at cursor or replaces empty default comment.
2. **Dual `Function` / `Stdio` Mode Toggle:**
   - For any problem whose `problem_templates` entry includes `driver_code` (future seeds or user-authored problems), display a clean segmented toggle letting the user practice LeetCode-style typed function signatures or switch to raw `stdio` mode.

---

## `FEAT-3` Spaced Repetition (SRS) Review Queue & Named Study Lists

### `FEAT-3.1` Spaced Repetition Engine (`review_cards`)
- Implement a lightweight SM-2 / FSRS-inspired scheduler stored in SQLite (`DB-4`).
- After an `Accepted` submission (or completed System Design attempt), show a subtle inline review prompt in the result bar:
  - `Again (1d)` · `Hard (3d)` · `Good (7d)` · `Easy (21d)`
  - If dismissed or ignored, auto-schedule a sensible default interval based on attempts and hints revealed.
- Plug the **`Due for Review`** shelf into Sidebar V2 (`UI-3.1`) and add a "Due Today" widget on `/profile`.

### `FEAT-3.2` Named Study Lists / Playlists (`study_lists`)
- Keep existing `is_bookmarked` flags intact as the built-in **"Bookmarked"** list so zero user data breaks.
- Add custom named cross-track playlists (e.g., *Pre-Interview Warmup*, *Tough Graphs*, *SQL Window Functions*) plus optional curated built-in filter lists, each showing completion progress bars and filterable inside `<TrackListLayout>`.

---

## `FEAT-4` Mock Interview & Timed Assessment Simulator

- New `/interview` route accessible from Sidebar V2 and `Ctrl+K`.
- **Session Presets & Custom Builder:**
  - *45m Coding Screen:* 1 Easy + 1 Medium DSA
  - *60m Full-Stack Loop:* 1 Medium DSA + 1 Medium/Hard SQL + 1 System Design
  - *30m Linux & Git Drill:* 3 Bash + 2 Git
  - *Custom:* Pick tracks, difficulty mix, and duration.
- **Exam Constraints Mode:**
  - Hides difficulty pills and topic tags during the active session.
  - Locks **Hints** and **Reference** tabs until submission or timeout.
  - Displays a live countdown timer and question switcher strip in `<WorkspaceHeader>`.
- **Post-Session Debrief:** Persists session results (`DB-6`) showing time spent per question, verdicts, attempts, and a 1-click *"Queue Missed Problems for SRS Review"* action.

---

## `FEAT-5` Persistent PTY Shell Sandbox & SQL Query Plan Inspector

### `FEAT-5.1` Stateful Interactive PTY Terminal (Bash & Git Tracks)
- **Current Limitation:** `/api/shell/sandbox/exec` spawns a stateless `bash -c` process per command, so `cd`, shell variables, aliases, and subshell context reset between every command.
- **Design:**
  - Add a WebSocket endpoint `WS /api/shell/sandbox/ws` backed by Python stdlib `pty` launching an interactive bash session inside the existing `bwrap` / `rlimit` sandbox directory.
  - Render an offline terminal panel in the Sandbox tab supporting `cd` persistence, command history, tab completion, and `Ctrl+C` interrupts, while preserving the **"Copy Commands to Editor"** action and sandbox reset button.

### `FEAT-5.2` SQL `EXPLAIN QUERY PLAN` & Scratchpad Runner
- Add `POST /api/sql/execute/explain` running `EXPLAIN QUERY PLAN <user_sql>` inside the authorizer-locked in-memory SQLite instance.
- Render a clean indented tree view in `SqlConsolePanel` highlighting full table scans (`SCAN`) vs. indexed lookups (`SEARCH`) and temporary sorts (`USE TEMP B-TREE`), helping learners optimize SQL queries locally.

---

## `FEAT-6` Profile Portability & In-App Problem Authoring Studio

### `FEAT-6.1` 1-Click Profile Backup & Restore (`.4son.json`)
- Endpoints: `GET /api/profiles/{id}/export` and `POST /api/profiles/import`.
- Bundles profile metadata, submissions across all 5 tracks, drafts, markdown notes, System Design diagrams/whiteboards/attempts, `daily_activity`, SRS `review_cards`, and `study_lists` into a single versioned JSON archive for easy offline backup or machine migration.

### `FEAT-6.2` In-App Problem Authoring Studio
- Dedicated `/author` page layered on top of existing `/api/*/admin/import` endpoints.
- Supports creating and editing custom DSA, SQL, Bash, Git, or System Design problems with live Markdown preview, Monaco code/test-case editors, and a **"Validate Reference Solution"** dry-run button that executes the judge against all test cases before committing to SQLite.
