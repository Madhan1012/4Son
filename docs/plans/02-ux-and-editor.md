# 02 — UX, Editor Ergonomics & Workflow Specification

> Part of [PLAN.md](../../PLAN.md). Covers data-loss prevention, inline code diagnostics, diff inspection, power-user editor tooling, and keyboard-first command workflows.

---

## `UX-1` Lossless Auto-Save & Unload Flushing

### Problem
All four workspace pages (`ProblemWorkspacePage`, `SqlWorkspacePage`, `ShellWorkspacePage`, `SystemDesignWorkspacePage`) clear their debounce timers (`1.1s–1.5s`) inside `useEffect` cleanup without flushing dirty edits. Navigating to the next problem, switching languages, or closing the tab within that window silently discards recent work.

### Design
- Introduce a single shared hook `frontend/src/hooks/useAutosave.ts` replacing the 7 duplicated timer implementations across workspaces (code drafts, SQL drafts, Shell drafts, Notes, System Design doc/diagram/whiteboard).
- Maintain `dirtyRef.current` holding the latest unsaved payload and endpoint.
- **Immediate Flush Triggers:**
  1. Switching languages within the same problem.
  2. Unmounting / navigating to another route (`Prev` / `Next` / Sidebar / `Ctrl+K`).
  3. Browser tab close or reload (`beforeunload` and `pagehide`) via `fetch(url, { method: "PUT", headers, body, keepalive: true })`.
- Expose unified save status (`"saved" | "saving" | "dirty" | "error"`) announced subtly in the editor toolbar without layout shift.

---

## `UX-2` Inline Compiler & Syntax Diagnostics in Monaco

### Design
Create `frontend/src/lib/diagnostics.ts` to parse compiler and runtime `stderr` from `Run` and `Submit` responses into structured `{ line, column, endColumn, message, severity }` markers and apply them via `monaco.editor.setModelMarkers(model, "4son-judge", markers)`:

| Language | Error Format Parsed | Notes |
| :--- | :--- | :--- |
| **Python** | `File ".../solution.py", line N` (SyntaxError & Traceback frames) | Filter to user script frames only |
| **C (`gcc`)** | `main.c:LINE:COL: (error\|warning): MSG` | Subtract line offset when `driver_code` precedes `{{USER_CODE}}` |
| **Rust (`rustc`)** | `--> main.rs:LINE:COL` (or structured `--error-format=json`) | Map primary span + help hint |
| **Java (`javac`)** | `Main.java:LINE: error: MSG` | Parse caret column from following line when present |
| **Bash (`bash`)** | `user_solution.sh: line N: MSG` | Works for syntax errors and runtime failures |

- Clear markers automatically when the user edits affected lines or achieves a clean run.
- Add clickable `file:line:col` links inside `ConsolePanel` / `ShellConsolePanel` that reveal and focus the exact line in Monaco (`editor.revealLineInCenter` + `editor.setPosition`).

---

## `UX-3` T3-Style Inline Diff Views in Console Panels

- **DSA, System Design & Shell Consoles (`ConsolePanel.tsx`, `ShellConsolePanel.tsx`):**
  - Upgrade `DiffOutputBlock` to offer **Unified** and **Side-by-Side** line + character diffs using subtle tinted semantic rows (`--status-easy` for expected/additions, `--status-hard` for actual/mismatches).
  - Add a **"Show Whitespace"** toggle rendering trailing spaces (`·`), tabs (`→`), and newlines (`↵`) so invisible formatting errors are immediately obvious.
- **SQL Console (`SqlConsolePanel.tsx`):**
  - Highlight column header mismatches directly in the table header row.
  - Visually tag missing expected rows (`-`), unexpected extra rows (`+`), and misordered rows (when `order_sensitive = true`) in a unified comparison view rather than forcing side-by-side manual scanning.

---

## `UX-4` Editor Power-User Ergonomics

### `UX-4.1` Persisted Editor Preferences Popover
Add a compact settings popover in the editor toolbar (persisted to `localStorage` per profile):
- Font size (`12px`–`18px`), Tab size (`2` | `4`), Word Wrap (`Alt+Z`), Relative Line Numbers, and **Vim Keybinding Mode** (offline Vim adapter displaying `-- NORMAL --` / `-- INSERT --` / `-- VISUAL --` in a slim editor footer).

### `UX-4.2` Local Code Formatter (`Ctrl+Shift+I`)
- Add `POST /api/system/format` (`{ language, code }`) on the FastAPI backend invoking locally installed formatters discovered on `PATH`:
  - **Python:** `ruff format --stdin-filename solution.py -` (fallback: `black -q -`)
  - **C:** `clang-format`
  - **Rust:** `rustfmt --emit stdout`
  - **Java:** `google-java-format -` (if installed)
  - **Bash:** `shfmt -i 2`
- Surface formatter availability inside the Toolchain status popover; if a formatter is not installed locally, disable the button with a clear tooltip naming the binary.

---

## `UX-5` Keyboard-First Command Palette V2 (`Ctrl+K`)

Upgrade `frontend/src/components/CommandPalette.tsx` into a T3 Code-styled command dialog powered by the single FTS5 `/api/search/index` endpoint (`PERF-1.4`):

- **Default Mode:** Instant unified fuzzy search across all 5 tracks (`#number`, title, slug, topic, difficulty, status) with compact monochrome section tags (`DSA`, `SQL`, `BASH`, `GIT`, `SD`).
- **`>` Command Mode:** Workspace & app commands (*Toggle Sidebar*, *Focus Editor*, *Format Code*, *Reset to Starter*, *Pick Random Unsolved*, *Start Mock Interview*, *Export Profile Backup*).
- **Theme Switcher (`theme` prefix or `Ctrl+Alt+A`):** Live-preview `Appearance` (`System` | `Dark` | `Light`) and all 6 built-in palettes as you move with `↑`/`↓`, committing on `Enter` or reverting on `Esc`.
- **Keyboard Map Consistency:**

| Shortcut | Action |
| :--- | :--- |
| `Ctrl+K` | Open Command Palette |
| `Ctrl+B` | Toggle Sidebar (expanded ↔ icon rail / mobile drawer) |
| `Ctrl+Alt+A` | Open Theme / Palette Quick Picker |
| `Ctrl+'` | Run sample / custom test cases |
| `Ctrl+Enter` | Submit against all test cases |
| `Ctrl+Shift+I` | Format active editor buffer |
| `Alt+Z` | Toggle editor word wrap |
