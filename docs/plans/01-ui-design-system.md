# 01 — T3 Code UI & Design System Specification

> Part of [PLAN.md](../../PLAN.md). Defines all visual design tokens, typography, app shell layout, shared UI primitives, and component styling rules modeled after **T3 Code** and verified against `ui-ux-pro-max` (`Minimalism & Swiss Style`, Variance `2/10`, Motion `3/10`, Density `8/10`).

---

## `UI-1` OKLCH Token Architecture & Theme Engine

### `UI-1.1` Default Palette (`t3-code`)
All UI surfaces, borders, text, and status cues consume semantic CSS variables defined in `frontend/src/index.css`. Zero raw hex colors in components.

| Token | Dark (`t3-code`) | Light (`t3-code`) | Role |
| :--- | :--- | :--- | :--- |
| `--bg-canvas` | `oklch(0.145 0.004 260)` (`#0e0e11`) | `oklch(0.975 0.002 260)` (`#f6f6f8`) | App shell & sidebar base |
| `--bg-subtle` | `oklch(0.160 0.004 260)` (`#111114`) | `oklch(0.960 0.003 260)` (`#f1f1f4`) | Headers, tab strips, table headers |
| `--bg-surface` | `oklch(0.175 0.005 260)` (`#141418`) | `oklch(1.000 0.000 0)` (`#ffffff`) | Primary workspace panes & tables |
| `--bg-elevated` | `oklch(0.215 0.006 260)` (`#1e1e23`) | `oklch(0.935 0.004 260)` (`#eaecef`) | Active tabs, hover rows, modals, popovers |
| `--bg-code` | `oklch(0.155 0.004 260)` (`#101013`) | `oklch(0.968 0.003 260)` (`#f4f4f7`) | Monaco editor, code blocks, terminal output |
| `--border-default` | `oklch(0.265 0.006 260)` (`#26262c`) | `oklch(0.900 0.005 260)` (`#e2e2e7`) | 1px structural hairline seams |
| `--border-strong` | `oklch(0.340 0.008 260)` (`#383842`) | `oklch(0.820 0.007 260)` (`#cacad2`) | Inputs, active splitters, `<kbd>` borders |
| `--text-primary` | `oklch(0.950 0.003 260)` (`#f0f0f3`) | `oklch(0.180 0.006 260)` (`#141418`) | Headings, titles, primary code |
| `--text-secondary` | `oklch(0.760 0.008 260)` (`#b2b2bc`) | `oklch(0.420 0.008 260)` (`#4d4d56`) | Prose, inactive tabs, secondary labels |
| `--text-muted` | `oklch(0.660 0.008 260)` (**5.86:1 AA**) | `oklch(0.500 0.008 260)` (**5.61:1 AA**) | Metadata, `#number`, timestamps, placeholders |
| `--accent` | `oklch(0.930 0.004 260)` (crisp zinc) | `oklch(0.205 0.006 260)` (crisp ink) | Primary CTA fill & active highlight |
| `--accent-fg` | `oklch(0.150 0.004 260)` | `oklch(0.985 0.002 260)` | Foreground text/icon on `--accent` |
| `--status-easy` | `oklch(0.74 0.14 165)` | `oklch(0.45 0.12 165)` (**≥ 4.8:1 AA**) | Easy / Accepted / Ready |
| `--status-medium` | `oklch(0.78 0.14 80)` | `oklch(0.47 0.13 70)` (**≥ 4.7:1 AA**) | Medium / Attempted / TLE |
| `--status-hard` | `oklch(0.68 0.19 20)` | `oklch(0.48 0.19 20)` (**≥ 4.9:1 AA**) | Hard / Error / Failed |

### `UI-1.2` Orthogonal Appearance × Built-In T3 Palettes
- **Appearance (`data-appearance` + `.dark` class):** `system` (`prefers-color-scheme`) | `dark` | `light`.
- **Built-In Palettes (`data-palette`):**
  1. `t3-code` *(default)* — neutral obsidian dark / crisp paper light
  2. `t3-chat` — warm violet-tinted slate
  3. `grove` — muted pine charcoal
  4. `ocean` — cool deep slate-blue
  5. `ember` — warm graphite with restrained amber accent
  6. `iris` — soft indigo-neutral
- **Controls:** Stored in `AppContext` + `localStorage`; quick-cycled via `Ctrl+Alt+A` or Command Palette (`theme`).
- **De-Rainbow Rule:** Remove the 5 neon per-track color schemes (DSA amber, SQL sky, Bash green, Git orange, System Design purple). Track badges, source chips, and language tags become calm monochrome bordered pills (`bg-[var(--bg-elevated)] border-[var(--border-default)] text-[var(--text-secondary)]`) paired with semantic icons or subtle 6px status dots.

### `UI-1.3` Live Sub-System Theme Synchronization
Add `frontend/src/lib/theme.ts` exposing `syncExternalThemes()` on appearance/palette changes:
- **Monaco Editor (`frontend/src/lib/monaco.ts`):** Dynamically registers/updates the active Monaco theme using `getComputedStyle(document.documentElement)` (`--bg-code`, `--bg-elevated`, `--text-primary`, `--text-muted`, `--border-default`, `--accent`) instead of hard-coded `#1f1f1f` / `#ffa116`.
- **Mermaid (`frontend/src/components/MermaidDiagram.tsx`):** Computes `themeVariables` from active CSS tokens instead of hard-coded `#a855f7` / `#ffa116`.
- **Canvases (`NodeArrowCanvas.tsx`, `FreehandCanvas.tsx`):** Reads active surface, grid, stroke, and ink variables dynamically.
- **Branding (`frontend/index.html`):** Update `<title>` to `4Son — Local Engineering Workbench` and replace the amber SVG favicon with a neutral monochrome mark.

### `UI-1.4` Custom Theme Settings & `ThemeFile v1` JSON *(Phase 6)*
- Add an **Appearance Settings Modal** (`Settings → Appearance`) with live palette preview swatches, density toggle (`Compact` | `Comfortable`), and **JSON Import/Export** (`version: 1`, `appearance`, `colors: { canvas, surface, subtle, elevated, border, text, accent }`).
- Optional scoped Custom CSS override targeting `data-slot` selectors, strictly rejecting external `@import` or remote `url()` directives to preserve 100% offline security.

---

## `UI-2` Offline Developer Typography

- **Bundled Local Fonts:** Install `@fontsource-variable/inter` (UI & prose) and `@fontsource-variable/jetbrains-mono` (code, IDs, metrics, badges) so Vite bundles `.woff2` files directly into `frontend/dist/` with zero CDN calls.
- **Standardized Type Scale** *(eliminating all 263 sub-12px classes)*:
  - `12px` (`text-xs`): Strict minimum floor for badges, `<kbd>`, table column headers, and mono metadata.
  - `13px` (`text-[13px]`): Dense IDE controls, sidebar rows, tabs, table cells, console labels.
  - `14px` (`text-sm`): Problem description prose (`leading-[1.65]`, max measure `72ch`).
  - `15px–16px`: Workspace titles, page headings, and dialog headers (`font-semibold tracking-[-0.01em]`).
- **Tabular Numerals:** Apply `tabular-nums` to problem numbers (`#146`), streak counts, solved ratios (`42/200`), runtime `ms`, memory `MB`, and timers.

---

## `UI-3` T3 Code App Shell & Sidebar V2

Replace the crowded 48px top `Navbar.tsx` with `<AppShell>` (`frontend/src/components/layout/AppShell.tsx`):

```text
┌───────────────────────────┬──────────────────────────────────────────────────────┐
│ 4Son          [⌘K]  [⟨]   │  DSA / #146 LRU Cache  [Medium]   [Run] [Submit] [⏱] │
│ ───────────────────────── ├──────────────────────────┬───────────────────────────┤
│ Tracks                    │ Description │ Ref │ Subs │ Python ▾  saved  [-14+] ⤢ │
│  > DSA             42/200 │                          │                           │
│    SQL             18/100 │  Problem prose           │  Monaco Editor            │
│    Bash            12/100 │  Examples                │  (1px hairline seam)      │
│    Git              9/40  │  Constraints             │                           │
│    System Design    5/20  │  Hints                   ├───────────────────────────┤
│    Profile & Stats        │                          │ Testcase │ Test Result    │
│ ───────────────────────── │                          │  [Case 1] [Case 2] [+]    │
│ Inbox Shelves             │                          │                           │
│ ▾ Active / Attempted  (3) │                          │  Input / Inline Diff      │
│   ┌─────────────────────┐ │                          │                           │
│   │ #146 LRU Cache      │ │                          │                           │
│   │ DSA · Medium · Rs   │ │                          │                           │
│   └─────────────────────┘ │                          │                           │
│ ▸ Bookmarked          (6) │                          │                           │
│ ▸ Settled (Solved)   (86) │                          │                           │
│ ───────────────────────── │                          │                           │
│ [Streak 7d] [4/4] [◐] [P] │                          │                           │
└───────────────────────────┴──────────────────────────┴───────────────────────────┘
```

### `UI-3.1` Collapsible Left Sidebar (`Sidebar.tsx`)
- **States & Shortcuts:**
  - Desktop (`≥ 1024px`): `248px` expanded ↔ `48px` icon rail toggled via **`Ctrl+B`**.
  - Mobile / Narrow (`< 1024px`): Hidden by default; opens as an accessible slide-over drawer with scrim and `Escape` dismissal.
  - **Focus Mode Composition:** Workspace `Maximize2` hides the left problem description pane and optionally collapses the sidebar to its `48px` icon rail, restoring previous state when exited.
- **Navigation & Inbox Shelves (T3 Sidebar V2 pattern):**
  - **Top Bar:** Monochrome `4Son` wordmark, `Ctrl+K` quick-jump button, and sidebar collapse toggle.
  - **Track List:** `DSA`, `SQL`, `Bash`, `Git`, `System Design`, and `Profile` with right-aligned `tabular-nums` completion counts.
  - **Inbox Shelves:**
    - *Active / Attempted* (Phase 3): Unfinished problems with drafts or recent non-AC attempts shown as compact interactive cards (`#number Title`, track, difficulty dot, hover prefetch).
    - *Due for Review* (plugged in during Phase 6 via SRS `FEAT-3.1`).
    - *Bookmarked* (Phase 3): Quick access to saved problems (backed by `is_bookmarked`, later expanding to named Study Lists).
    - *Settled / Solved* (Phase 3): Collapsible archive of completed problems.
- **Footer Utility Bar:** Streak counter (Lucide `Flame`), Toolchain health popover (replacing raw `✓`/`✗` with Lucide `Check`/`X`), Appearance/Palette switcher (`Ctrl+Alt+A`), and local Profile switcher.
- **Accessibility:** Include a `<a href="#main-content" class="sr-only focus:not-sr-only">Skip to main content</a>` link as the first focusable node.

### `UI-3.2` Slim Workspace Header & Hairline Split Panes
- **Shared `<WorkspaceHeader>` (40px height):** Used uniformly across `ProblemWorkspacePage`, `SqlWorkspacePage`, `ShellWorkspacePage`, and `SystemDesignWorkspacePage`:
  - Left: Track breadcrumb (`DSA / #146 LRU Cache`), Prev/Next buttons, subtle status dot + `Difficulty` pill.
  - Right: Ghost `Run` (`Ctrl+'`), primary `Submit` (`Ctrl+Enter`), isolated `<PracticeTimer />`, Bookmark toggle, and Focus Mode toggle.
- **Edge-to-Edge Hairline Panes:**
  - Remove outer `p-2` gaps and `rounded-xl` floating pane cards inside workspaces; panes meet directly along `1px solid var(--border-default)` edges.
  - Redesign `.resize-handle-h` / `.resize-handle-v` in `index.css` to render a crisp `1px` seam inside an invisible `8px` pointer grab target that highlights subtly on hover/drag.

---

## `UI-4` Shared Primitives, Unified Lists & Swiss Dashboard

### `UI-4.1` Component Primitives (`frontend/src/components/ui/`)
Create thin, zero-dependency primitives styled via `data-slot` attributes and targeted transitions (`transition-colors`, `transition-opacity`, `transition-transform`—zero `transition-all`):
- `Button` (`primary`, `secondary`, `ghost`, `danger`) and `IconButton` (requires `aria-label` in TypeScript props).
- `Badge` (`whitespace-nowrap min-w-0 truncate shrink-0` so compact chips never wrap mid-pill).
- `Kbd` (monospace 12px shortcut cap).
- Compound `Tabs` (`<Tabs>`, `<TabList>`, `<Tab>`, `<TabPanel>` sharing context with proper `role="tablist"` / `aria-selected`).
- `Dialog`, `Popover`, `Select`, `Skeleton`, and `EmptyState`.
- Enforce `aria-hidden="true"` on decorative icons beside visible labels and `role="status" aria-atomic="true"` on dynamic live count updates.

### `UI-4.2` Unified `<TrackListLayout>`
Consolidate `ProblemListPage`, `SqlListPage`, `ShellListPage`, and `SystemDesignListPage` onto one shared layout component (`frontend/src/components/layout/TrackListLayout.tsx`):
- **Header + Inline Bullet Strip:** Track title, `Pick Random` button, and a compact inline progress bar strip (Total + Easy / Medium / Hard 4px horizontal bars with `tabular-nums` ratios) replacing the 4 bulky KPI cards.
- **Single Sleek Filter Row:** Search input, Difficulty/Status/Source(or Domain) selects, Topic filter, Bookmarked toggle, Tags visibility toggle, and Reset button.
- **Dense Hairline Table:** Sticky header (`bg-[var(--bg-subtle)]`), crisp `38px` rows, hairline row dividers, subtle hover highlight (`bg-[var(--bg-elevated)]`), zero zebra-striping noise, and `<Skeleton>` placeholder rows while loading.

### `UI-4.3` Swiss Bento Profile Dashboard
Restyle `ProfileDashboardPage.tsx`, `DifficultyDonut.tsx`, and `ContributionHeatmap.tsx`:
- Flat `1px`-bordered bento tiles (`rounded-lg`, zero heavy drop shadows) with thin `4px` progress tracks.
- `DifficultyDonut` and `ContributionHeatmap` consume semantic CSS variables rather than fixed hex arrays.
- Upgrade heatmap cells to `13px` rounded squares with keyboard focus rings, live text readout, and explicit intensity legend so meaning never relies on color alone.
