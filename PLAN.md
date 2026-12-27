# 4Son — Master Improvement Plan

> **Objective:** Evolve **4Son** into a cohesive, **100% offline-first Engineering Workbench** modeled after **T3 Code**'s minimalist desktop IDE design language—high-density, monochrome-first, keyboard-driven, accessible (WCAG AA), and fast across all 5 tracks (DSA, SQL, Bash, Git, System Design).

---

## Plan Structure

Detailed technical specifications are split into four focused documents so every requirement is defined once, with zero duplication:

| Spec | File | Scope |
| :--- | :--- | :--- |
| **UI & Design System** | [docs/plans/01-ui-design-system.md](docs/plans/01-ui-design-system.md) | T3 Code aesthetic, OKLCH tokens, Appearance × 6 Palettes, offline typography, Sidebar V2 app shell, hairline panes, shared UI primitives, unified track lists & dashboard |
| **UX & Editor Ergonomics** | [docs/plans/02-ux-and-editor.md](docs/plans/02-ux-and-editor.md) | Lossless auto-save flushing, inline Monaco compiler diagnostics, console & SQL diffs, editor preferences & Vim mode, local code formatter, Command Palette V2 |
| **Core Features** | [docs/plans/03-features.md](docs/plans/03-features.md) | Spoiler-gated Reference Solutions + Diff Editor, DSA snippets & driver mode, Spaced Repetition (SRS) & Study Lists, Mock Interview simulator, PTY shell sandbox & SQL `EXPLAIN`, profile backup & authoring studio |
| **Performance, Judge & Schema** | [docs/plans/04-performance-and-judge.md](docs/plans/04-performance-and-judge.md) | Precomputed case previews, unified `bwrap`/`rlimit` + `memory_limit_mb` enforcement, parallel batch judge, FTS5 search index, slim history payloads, persistent SQLite read cache, frontend rendering & bundle fixes, additive DB schema |

---

## Baseline Audit Summary

Measured issues in the current codebase that drive this plan:

| Area | Current State | Target State | Spec Ref |
| :--- | :--- | :--- | :--- |
| **Color System** | 298 hard-coded accent hex values across 28 files; 5 competing neon track colors | 100% semantic OKLCH CSS tokens; single restrained palette accent | `UI-1` |
| **Contrast (WCAG AA)** | Dark `--text-muted` fails AA (**3.15–3.79:1**); light `--accent-text` (**3.38–3.68:1**) and light badges (**1.64–2.50:1**) fail AA | **≥ 4.5:1** across every text, muted, placeholder, and badge pair in Dark & Light modes | `UI-1` |
| **Typography** | 263 sub-12px classes (`9px`–`11px`); `Inter` & `JetBrains Mono` declared but not bundled locally | Self-hosted offline `Inter` + `JetBrains Mono`; strict `12px` minimum floor; `tabular-nums` | `UI-2` |
| **Navigation & Chrome** | Crowded 48px top `Navbar`; 4 duplicated list pages; floating `rounded-xl` workspace cards with 6px splitters; 10 raw `✓`/`✗` glyphs | Collapsible **T3 Code Sidebar V2** with Inbox shelves; unified `<TrackListLayout>`; edge-to-edge 1px hairline panes; 100% Lucide icons | `UI-3`, `UI-4` |
| **Theme Consistency** | Only `"dark" \| "light"`; Monaco, Mermaid, and Canvases hard-code dark colors | Orthogonal `System \| Dark \| Light` × 6 built-in T3 palettes synced live to Monaco, Mermaid, and Canvases | `UI-1` |
| **Data Safety & UX** | Unmounting a workspace cancels pending `1.1–1.5s` draft saves without flushing; `reference_sql`/`reference_solution` exist in SQLite for 240+ problems but are hidden | Lossless unmount/`beforeunload` flush; spoiler-gated Reference tab + Monaco `DiffEditor` across all tracks | `UX-1`, `FEAT-1` |
| **Runtime & Judge** | `GET /api/shell/problems/{slug}` spawns ~12 subprocesses per request/hover; 1 Hz timer re-renders entire workspace; `memory_limit_mb` unenforced for C/Rust/Python; `Ctrl+K` fires 5 full list endpoints | Precomputed previews (<1 ms); isolated `<PracticeTimer />`; unified `bwrap` + `rlimit` MLE enforcement; single FTS5 `/api/search/index` | `PERF-1`, `PERF-2` |

---

## Key Architectural Decisions (Conflict Resolutions)

These decisions are binding across all sub-plans:

1. **Palette Naming & Accent Discipline:** The default palette is **`T3 Code`** (neutral obsidian dark / crisp paper light), accompanied by built-in T3 palettes **`T3 Chat`**, **`Grove`**, **`Ocean`**, **`Ember`**, and **`Iris`**. Appearance (`System` | `Dark` | `Light`) is strictly orthogonal to palette choice.
2. **Offline Font Pairing:** Standardize on self-hosted **`Inter`** (UI & prose) + **`JetBrains Mono`** (code, timers, `#number`, badges, metrics) bundled into Vite assets—zero external network requests.
3. **DOM Theme Attributes:** Apply `.dark` (kept for Tailwind `dark:` compatibility) alongside `data-appearance="dark|light"` and `data-palette="<id>"` on `<html>`, and `data-slot="<role>"` on shared UI primitives.
4. **Sidebar vs. Focus Mode Composition:** `Ctrl+B` toggles the sidebar (`248px` expanded ↔ `48px` icon rail on desktop `≥ 1024px`, or slide-over drawer `< 1024px`). Workspace Focus Mode (`Maximize2`) hides the description pane and optionally collapses the sidebar to icon rail, restoring prior state on exit.
5. **Single-Scroll Virtualized Tables:** Use **SQL-level filtering** (`WHERE` + indexes) combined with **client-side row virtualization** (when `> 100` rows) for continuous desktop-style scrolling—no multi-page numbered pagination buttons.
6. **Backward-Compatible Bookmarks → Study Lists:** Existing `is_bookmarked` flags map directly to the default built-in `"Bookmarked"` shelf/list; custom named Study Lists layer on top in Phase 6 without migrating away or losing existing bookmarks.
7. **DSA Snippets vs. Driver Mode:** All 200 existing `stdio` DSA problems immediately gain the 1-click I/O & Data-Structure Snippet Injector; the `Function` / `Stdio` mode toggle appears automatically for any problem whose template includes `driver_code`.
8. **Zero Emojis in UI:** Use `lucide-react` outline icons exclusively—no raw Unicode glyphs (`✓`, `✗`) or emojis anywhere in chrome, popovers, or status pills.

---

## Phased Implementation Roadmap

Each phase is independently shippable and leaves `make test` and `make build` green.

### Phase 1 — T3 Code Theme Engine & Offline Typography
- **Specs:** `UI-1` (core Appearance × 6 Palettes + live sub-theming), `UI-2` (offline fonts & type scale)
- **Primary Files:**
  - `frontend/src/index.css`, `frontend/index.html`, `frontend/package.json`
  - `frontend/src/lib/theme.ts` *(new)*, `frontend/src/context/AppContext.tsx`
  - `frontend/src/lib/monaco.ts`, `frontend/src/components/MermaidDiagram.tsx`
- **Outcome:** AA-compliant OKLCH tokens, 6 built-in T3 palettes, `System | Dark | Light` appearance, `Ctrl+Alt+A` switcher, bundled `Inter` + `JetBrains Mono`, 1px hairline splitters, and live theme syncing for Monaco/Mermaid/Canvases.

### Phase 2 — UI Primitives & Codebase Token Sweep
- **Specs:** `UI-4.1` (primitives), `UI-1` (de-rainbow sweep), `UI-2` (12px floor & `tabular-nums`)
- **Primary Files:**
  - `frontend/src/components/ui/*` *(new: `Button`, `IconButton`, `Badge`, `Kbd`, `Tabs`, `Dialog`, `Popover`, `Select`, `Skeleton`, `EmptyState`)*
  - `frontend/src/components/Badges.tsx`, `Toast.tsx`, `NewProfileModal.tsx`, `SubmissionModal.tsx`
  - Token, typography, icon, and transition sweep across `frontend/src/`
- **Outcome:** 0 hard-coded accent hexes, 0 sub-12px body/label classes, 0 `transition-all` declarations, 0 raw `✓`/`✗` glyphs, and strict `aria-label` enforcement on icon buttons.

### Phase 3 — T3 Code App Shell, Sidebar V2 & Unified Views
- **Specs:** `UI-3` (AppShell, Sidebar V2 with *Attempted*, *Bookmarked*, and *Settled* shelves, `<WorkspaceHeader>`, seamless hairline panes), `UI-4.2` (`<TrackListLayout>`), `UI-4.3` (Swiss Bento Profile Dashboard), `UX-5` (Command Palette V2)
- **Primary Files:**
  - `frontend/src/App.tsx`
  - `frontend/src/components/layout/AppShell.tsx` *(new)*, `Sidebar.tsx` *(new)*, `WorkspaceHeader.tsx` *(new)*, `TrackListLayout.tsx` *(new)*
  - `frontend/src/components/CommandPalette.tsx`, `DifficultyDonut.tsx`, `ContributionHeatmap.tsx`
  - `frontend/src/pages/*ListPage.tsx`, `*WorkspacePage.tsx`, `ProfileDashboardPage.tsx`
- **Outcome:** Full T3 Code desktop shell (`Ctrl+B` sidebar, Inbox shelves, `<1024px` drawer, skip link), edge-to-edge 1px hairline workspaces, deduplicated list pages, calm Swiss dashboard, and prefix-enabled Command Palette V2.

### Phase 4 — Performance, Judge Sandboxing & Data Safety
- **Specs:** `UX-1` (lossless auto-save flush), `PERF-1` (backend/judge speed & MLE sandboxing), `PERF-2` (frontend rendering & bundle optimizations), `DB-1`–`DB-3` (schema additions)
- **Primary Files:**
  - `backend/database.py`, `backend/main.py`, `backend/routers/shell.py`, `backend/routers/sql.py`, `backend/routers/system_design.py`
  - `backend/judge/runner.py`, `backend/judge/workspace_runner.py`, `backend/judge/sql_runner.py`
  - `frontend/src/hooks/useAutosave.ts` *(new)*, `frontend/src/components/PracticeTimer.tsx` *(new)*
  - `frontend/src/components/FreehandCanvas.tsx`, `NodeArrowCanvas.tsx`, `MermaidDiagram.tsx`, `TrackListLayout.tsx`
  - `Makefile`, `start.sh`
- **Outcome:** Precomputed Bash/Git/SQL previews (<1 ms hover/load), unified `bwrap`/`rlimit` `memory_limit_mb` + `ru_maxrss` enforcement, parallel `Submit` batches with isolated per-case `workdir`, FTS5 `/api/search/index`, slim submission list responses, thread-local SQLite read cache, SQL-level filtering + table virtualization, lossless draft flushing, 0 Hz parent timer re-renders, two-layer `FreehandCanvas`, lazy `Mermaid`, and `make serve` single-port production mode.

### Phase 5 — Reference Solutions, Diagnostics & Editor Ergonomics
- **Specs:** `FEAT-1` (Reference tab + Monaco `DiffEditor`), `FEAT-2` (DSA Snippets & Driver Toggle), `UX-2` (Monaco diagnostics), `UX-3` (Console & SQL diffs), `UX-4` (Editor prefs, Vim mode, local formatter), `FEAT-5.2` (SQL `EXPLAIN QUERY PLAN`)
- **Primary Files:**
  - `backend/main.py`, `backend/routers/sql.py`, `backend/routers/shell.py`
  - `frontend/src/lib/diagnostics.ts` *(new)*, `frontend/src/components/ReferenceSolutionPanel.tsx` *(new)*
  - `frontend/src/components/ConsolePanel.tsx`, `SqlConsolePanel.tsx`, `ShellConsolePanel.tsx`
  - `frontend/src/pages/*WorkspacePage.tsx`
- **Outcome:** Spoiler-gated Reference + side-by-side `DiffEditor` across SQL/Bash/Git/DSA, inline compiler squiggles in Monaco, character/row diffs, SQL query plan viewer, Vim mode, `Ctrl+Shift+I` local formatter, and 1-click DSA I/O snippets.

### Phase 6 — Retention, Mock Interviews, PTY Sandbox & Portability
- **Specs:** `FEAT-3` (SRS Review Queue + Sidebar V2 *Due for Review* shelf + Named Study Lists), `FEAT-4` (Mock Interview Simulator), `FEAT-5.1` (Stateful PTY WebSocket Sandbox), `FEAT-6` (Profile `.4son.json` Export/Import + In-App Problem Studio), `UI-1.4` (Appearance Settings Modal + `ThemeFile v1` JSON Import/Export), `DB-4`–`DB-6`
- **Primary Files:**
  - `backend/routers/study.py` *(new)*, `backend/routers/interview.py` *(new)*, `backend/routers/shell.py`, `backend/main.py`
  - `frontend/src/pages/InterviewPage.tsx` *(new)*, `ProblemAuthorPage.tsx` *(new)*
  - `frontend/src/components/AppearanceSettingsModal.tsx` *(new)*, `Sidebar.tsx`, `ProfileDashboardPage.tsx`
- **Outcome:** Complete retention loop (*Due for Review* shelf + playlists), realistic timed mock interviews, real interactive PTY shell terminal, portable `.4son.json` backups, in-app problem authoring, and T3-style custom JSON themes.

---

## Master Verification Gates

Before declaring a phase complete, verify all applicable gates:

- [ ] **Visual & Contrast:** ≥ 4.5:1 WCAG AA contrast across Dark & Light appearances in all 6 built-in presets; 0 hard-coded hex accents; 0 raw emojis or Unicode checkmarks.
- [ ] **Offline & Typography:** 0 external network requests in DevTools; 0 sub-12px body/label text; `tabular-nums` on every counter, timer, runtime, and ratio.
- [ ] **Responsive & Accessibility:** 0 horizontal overflow at `375px`, `768px`, `1024px`, `1440px`; `whitespace-nowrap` on badges; skip link + unobscured 2px `:focus-visible` outlines; `aria-label` on all icon-only controls; `prefers-reduced-motion` honored; non-color chart legends.
- [ ] **Performance & Persistence:** 0 subprocess spawns on Bash/Git hover-prefetch; 0 parent workspace re-renders while the stopwatch runs; 0 dropped keystrokes on rapid navigation or tab close; `make test` and `make build` pass cleanly.
