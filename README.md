<div align="center">
  <img src="docs/assets/hero-banner.svg" alt="4Son — Local Engineering Practice Studio" width="100%" />

  <p>
    <strong>100% Local &amp; Offline-First Engineering Practice Platform</strong><br />
    460 Curated Challenges · 5 Practice Tracks · Native Compilers &amp; Bubblewrap Sandboxing · Zero Accounts · Single SQLite WAL File
  </p>

  <p>
    <a href="#quick-start">Quick Start</a> ·
    <a href="#practice-tracks">5 Practice Tracks</a> ·
    <a href="#study-studio--mobile-pwa">Study Studio &amp; Mobile</a> ·
    <a href="#visual-walkthrough">Visual Walkthrough</a> ·
    <a href="#architecture--sandboxing">Architecture</a> ·
    <a href="#cli--keyboard-shortcuts">CLI &amp; Shortcuts</a> ·
    <a href="docs/TAILSCALE_SETUP.md">Tailscale Setup</a> ·
    <a href="docs/ARCHITECTURE.md">Architecture Docs</a> ·
    <a href="docs/AUTHORING_PROBLEMS.md">Authoring Guide</a>
  </p>
</div>

---

<div align="center">
  <img src="docs/assets/4son-demo.gif" alt="4Son Interactive Tour across Command Palette, DSA, SQL, Bash, Git, System Design, and Profile Analytics" width="100%" />
</div>

---

## Why 4Son?

**4Son** brings a complete, keyboard-driven technical interview and systems engineering studio to `localhost`—with zero logins, zero cloud round-trips, and zero telemetry:

- **Five Complete Tracks (460 Built-In Challenges):** Move seamlessly between **200 DSA**, **100 SQL**, **100 Bash**, **40 Git**, and **20 AI / Distributed System Design** challenges from a unified top bar or the `Ctrl+K` Command Palette.
- **Real Native Compilers & Hardened Sandboxes:** Execute **Python**, **C**, **Rust**, **Java**, **SQL**, **Bash**, and **Git** inside network-isolated Linux `bubblewrap` (`bwrap`) containers with `systemd-run --user --scope` cgroup v2 memory/fork limits, cleared environments, and read-only system mounts.
- **Built-In Study Studio (`/study`):** SM-2 **spaced repetition** driven automatically by your submission history, **timed DSA + SQL mock tests** with persistent drafts and full result summaries, and a **weak-topics** diagnostics view with targeted drills.
- **Mobile-Ready & Installable PWA:** Tabbed 380px workspaces, a thumb-friendly code editing toolbar (Tab/Outdent, brackets, Run/Submit), Home Screen installation over Tailscale HTTPS, and a clear host-unreachable recovery banner when your Linux machine sleeps.
- **Private Tailscale Access:** Serve the built UI and API from one `127.0.0.1` port behind private HTTPS `tailscale serve`, gated by `Tailscale-User-Login`, `Host`, and `Origin` checks (never `tailscale funnel` or `0.0.0.0`).
- **Truly Offline Bundle:** Monaco Editor web workers, Mermaid v11 diagramming, interactive Node-Arrow & Freehand canvases, and all 460 problem banks are bundled locally—zero runtime CDN fetches.
- **Single-File SQLite WAL Persistence:** Profiles, per-language auto-saved drafts, whiteboard & architecture diagrams, notes, bookmarks, submission history, SRS review cards, mock sessions, and a 52-week contribution heatmap live in `data/4son.db`.

---

## Practice Tracks

| Track | Route | Built-In Bank | Execution Engine | Signature Capabilities |
| :--- | :--- | :--- | :--- | :--- |
| **DSA** | `/problems` | **200** (`100 Easy · 75 Med · 25 Hard`) | 4-Language Compiler Judge (`python3`, `gcc`, `rustc`, `javac`/`java`) | 32-entry LRU binary cache, parallel test workers, custom testcases, per-language solved badges |
| **SQL** | `/sql` | **100** (`Easy · Medium · Hard`) | Authorizer-Locked In-Memory SQLite Judge | Visual Table Schema cards with PK indicators, `SELECT` & `DML` modes, order-aware/multiset tabular diffs |
| **Bash** | `/bash` | **100** (`50 Easy · 30 Med · 20 Hard`) | Unified Sandboxed Workspace Judge (`bwrap` / `rlimit`) | Seeded file-tree inspector with octal modes & 4 KB previews, forbidden-tool regex checks, interactive Sandbox shell |
| **Git** | `/git` | **40** (`15 Easy · 15 Med · 10 Hard`) | Unified Sandboxed Workspace Judge (`bwrap` / `rlimit`) | ASCII commit graph viewer, bare `../origin.git` remotes, Before vs. After repository diffs, interactive Sandbox shell |
| **System Design** | `/system-design` | **20** (`AI · Servers · Harnesses`) | Architecture Studio + 4-Language Component Lab | Offline Mermaid diagrams, togglable 23-primitive Node-Arrow canvas, togglable Freehand Whiteboard, rubric & 4-lang lab |

---

## Study Studio & Mobile PWA

### Study Studio (`/study`)
- **Spaced Repetition (SM-2):** Automatically schedules review cards from submission history across DSA, SQL, Bash, Git, and System Design. Unresolved failures stay due immediately; struggled solves schedule shorter intervals; clean solves grow intervals (`2d → 6d → interval × ease`), with quick **Again / Hard / Good / Easy** ratings and pause/resume support.
- **Timed Mock Tests (`/study/mock/:sessionId`):** Launch preset sprints (30m `1 DSA + 1 SQL`, 60m `2 DSA + 2 SQL`, 90m `3 DSA + 2 SQL`) or custom mixes (`smart`, `weak_topics`, `due_review`, `unsolved`, `random`). Drafts and countdown state persist in SQLite, all runs execute inside `bwrap`, and completed mocks show a breakdown by track, case pass rate, topics tested, and expandable code snapshots.
- **Weak Topics View:** Ranks topics across tracks as **Needs Work**, **Rusty**, **Unexplored**, or **Strong** using unresolved failures, acceptance rate, overdue reviews, and coverage, with 1-click **Drill** buttons for DSA and SQL.

### Mobile & Private Tailscale Access
- **380px Phone Layouts:** Compact top navigation, tap-friendly card lists on all banks, tabbed workspaces instead of split panes (preserving saved desktop pane sizes), and a mobile editor toolbar for `Tab`/Outdent, brackets/symbols, `Run`, and `Submit`.
- **Installable Web App (PWA):** Includes `manifest.webmanifest`, app icons, and a service worker (`sw.js`) that caches only the UI shell and hashed Vite assets (never `/api/*`). When the host is sleeping or disconnected, 4Son shows a clear **Host Unreachable** banner with a **Retry** button.
- **Private HTTPS:** Run `FOURSON_ALLOWED_TAILSCALE_LOGIN="you@example.com" make serve-tailnet` to expose 4Son privately to your devices over Tailscale. See **[`docs/TAILSCALE_SETUP.md`](docs/TAILSCALE_SETUP.md)**.

---

## Visual Walkthrough

### 1. DSA Workspace — 4-Language Native Judge (`/problems/:slug`)
Write solutions in **Python**, **C (C17)**, **Rust**, or **Java** with offline Monaco syntax highlighting, automatic draft persistence per `(profile, problem, language)`, custom testcase editing, and sub-50 ms cached binary runs.

![DSA Workspace](docs/assets/dsa-workspace.png)

### 2. SQL Workspace — Schema Inspector & Isolated SQLite VM (`/sql/:slug`)
Inspect relational schemas visually (or toggle Raw DDL), test queries against seeded per-case tables, and compare expected vs. actual rows side-by-side with automatic floating-point tolerance and multiset normalization.

![SQL Workspace](docs/assets/sql-workspace.png)

### 3. Bash & Git Workspaces — Sandboxed Filesystem, Commit Graphs & Scratchpad (`/bash/:slug`, `/git/:slug`)
Explore Sample Case 1's seeded files, permissions, and initial Git commit graph (`git log --all --graph --decorate --oneline`) before running a single line. Experiment interactively in the **Sandbox** tab, then send verified commands directly to the editor.

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/bash-workspace.png" alt="Bash Workspace with File Tree Inspector" />
      <p align="center"><sub><strong>Bash Track:</strong> File-tree inspector, regex tool constraints &amp; stdout/workspace grading</sub></p>
    </td>
    <td width="50%">
      <img src="docs/assets/git-workspace.png" alt="Git Workspace with ASCII Commit Graph" />
      <p align="center"><sub><strong>Git Track:</strong> Branching commit graph snapshots, bare remotes &amp; repository state assertions</sub></p>
    </td>
  </tr>
</table>

### 4. System Design Studio — Mermaid, Node-Arrow Canvas, Whiteboard & 4-Language Lab (`/system-design/:slug`)
Tackle 20 modern architecture prompts spanning **LLM gateways, token rate limiters, judge sandboxes, SSE streaming servers, semantic caches, and distributed harnesses**. Toggle the interactive **Node-Arrow** diagrammer (23 component types + 4 connector styles) and **Freehand Whiteboard** independently, draft your design doc, self-grade against the rubric, and implement the core mechanism in the runnable **4-Language Component Lab**.

![System Design Studio](docs/assets/system-design-workspace.png)

### 5. Multi-Profile Streak & Mastery Dashboard (`/profile`)
Every accepted solve across **DSA, SQL, Bash, Git, and System Design** updates your local profile's streak counters and 52-week contribution heatmap, alongside 4-language mastery bars and per-track topic breakdowns.

![Profile & Tracker Dashboard](docs/assets/profile-dashboard.png)

---

## Quick Start

### 1. Prerequisites

- **Required:** Python **3.11+**, Node.js **20+** & `npm`, `bash`, `git`, `awk`, `sed`, `grep`
- **Recommended Compilers & Sandbox** (detected live in the navbar toolchain popover):
  - **C:** `gcc` · **Rust:** `rustc` · **Java:** JDK 17+ (`javac` & `java`) · **Sandbox:** `bubblewrap` (`bwrap`, Linux)

<details>
<summary><strong>Install toolchains on Ubuntu / Debian, Arch Linux, or macOS</strong></summary>

```bash
# Ubuntu / Debian
sudo apt update && sudo apt install -y python3 python3-venv gcc rustc default-jdk bubblewrap git gawk sed grep

# Arch Linux
sudo pacman -S --needed python gcc rust jdk-openjdk bubblewrap git gawk sed grep nodejs npm

# macOS (Homebrew — uses rlimit sandbox fallback automatically)
brew install python node gcc rust openjdk git gawk gnu-sed grep
```
</details>

### 2. Launch 4Son

```bash
git clone https://github.com/Madhan1012/4Son.git
cd 4Son

./start.sh
# or: make start
```

On first launch, `./start.sh` automatically creates `backend/.venv`, installs backend & frontend dependencies, initializes `data/4son.db` in SQLite WAL mode, seeds all **460 problems**, and starts both servers:

- **Frontend Studio:** `http://localhost:6001` (proxies `/api` to `:6000`)
- **FastAPI Backend:** `http://127.0.0.1:6000` (OpenAPI docs at `http://127.0.0.1:6000/docs`)

### Environment Overrides

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `FOURSON_BACKEND_PORT` | `6000` | FastAPI listen port (`127.0.0.1`) |
| `FOURSON_FRONTEND_PORT` | `6001` | Vite dev server port (`localhost`) |
| `FOURSON_DB_PATH` | `data/4son.db` | Custom path for the SQLite WAL database file |
| `FOURSON_ALLOWED_TAILSCALE_LOGIN` | *(unset)* | Exact `Tailscale-User-Login` allowed on tailnet requests |
| `FOURSON_TAILSCALE_HOST` | *(auto-detected)* | MagicDNS hostname allowed in `Host` / `Origin` checks |
| `FOURSON_REQUIRE_SANDBOX` | `0` (`1` via `make serve-tailnet`) | Refuse execution (`503`) if `bwrap` is unavailable |
| `FOURSON_FRONTEND_DIST` | `frontend/dist` | Custom directory served in single-port SPA mode |

---

## Architecture & Sandboxing

```mermaid
flowchart LR
    UI["React 19 + Vite SPA (:6001)"] <-->|"/api"| API["FastAPI Engine (:6000)"]
    API <--> DB[("SQLite WAL (data/4son.db)")]
    API --> J1["4-Lang Compiler Judge (Python · C · Rust · Java)"]
    API --> J2["In-Memory SQLite Judge (Authorizer + Timeout)"]
    API --> J3["Workspace Judge (bubblewrap + rlimit)"]
```

- **Shared Sandbox Layer (`backend/judge/sandbox.py`):** Wraps compile and run steps for **all** tracks inside `bwrap` (`--unshare-net`, `--unshare-pid`, minimal read-only system mounts, temporary writable workdir, cleared environment) plus `systemd-run --user --scope` cgroup v2 `TasksMax` and `MemoryMax` limits and `RLIMIT_CPU`/`RLIMIT_FSIZE`/`RLIMIT_NOFILE`/`RLIMIT_CORE=0`. Remote requests fail closed with HTTP `503` if `bwrap` is unavailable.
- **4-Language Compiler Judge (`backend/judge/runner.py`):** Compiles C (`-O2 -std=c17`), Rust (`-O`), and Java inside `bwrap` into a 32-entry thread-safe LRU binary cache, mounts compiled artifacts read-only at `/app`, evaluates cases across 4 worker threads, caps stdout/stderr at 64 KB, and kills full process groups on timeout.
- **Isolated SQLite Judge (`backend/judge/sql_runner.py` & `sql_worker.py`):** Executes each test case inside a `bwrap`-sandboxed subprocess running a pure-stdlib worker with an authorizer hook (blocking `ATTACH`, `DETACH`, and filesystem access) and `set_progress_handler` deadline enforcement installed *before* `schema_sql` and user-supplied `custom_cases[].seed_sql`.
- **Unified Workspace Judge (`backend/judge/workspace_runner.py`):** Enforces pre-execution regex constraints, isolates `setup_sh`, `user_solution.sh`, `verify_sh`, hardened read-only `git` snapshots (`core.fsmonitor=false`, `core.hooksPath=/dev/null`), and interactive Sandbox sessions inside `bwrap` + cgroup limits.
- **Tailscale & CSRF Guard (`backend/security.py`):** Enforces `Tailscale-User-Login`, `Host`/`X-Forwarded-Host`, and `Origin`/`Referer`/`Sec-Fetch-Site` checks while keeping plain localhost access working.

Read the full technical deep dive in **[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)**.

---

## CLI & Keyboard Shortcuts

### Global Keyboard Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Ctrl + K` (or `Cmd + K`) | Open **Command Palette** — fuzzy-search all 460 problems across 5 tracks, switch profile, pick random, or toggle dark/light theme |
| `Ctrl + '` | **Run** current code/query/script against sample or custom test cases |
| `Ctrl + Enter` | **Submit** solution against full sample + hidden test suite and record streak activity |

### Makefile Reference

| Command | Description |
| :--- | :--- |
| `make start` | Initialize DB (auto-seeding if empty) and run backend (`:6000`) + frontend (`:6001`) |
| `make setup` | Create `backend/.venv`, install Python packages, and run `npm install --prefix frontend` |
| `make backend` / `make frontend` | Run the FastAPI server or Vite frontend independently |
| `make serve` | Build `frontend/dist` and serve UI + API from one port on `127.0.0.1:6000` |
| `make serve-tailnet` | Serve UI + API on `127.0.0.1` behind private HTTPS `tailscale serve` (see [docs/TAILSCALE_SETUP.md](docs/TAILSCALE_SETUP.md)) |
| `make seed` | Reseed the 200-problem DSA bank (`data/4son_200_problems.json`) |
| `make seed-sql` | Reseed the 100-problem SQL bank (`data/4son_100_sql_problems.json`) |
| `make seed-shell` | Reseed the 100-problem Bash + 40-problem Git banks |
| `make seed-sd` | Reseed the 20-problem System Design bank (`data/4son_system_design_20.json`) |
| `make import FILE=...` | Idempotently upsert custom JSON packs (`import`, `import-sql`, `import-shell`, `import-sd`) |
| `make test` | Run the full `pytest` backend & judge verification suite |
| `make build` | Type-check (`tsc -b`) and build the production frontend bundle (`frontend/dist`) |

---

## Importing & Authoring Custom Problems

All five tracks accept declarative JSON packs via `make import*` or REST `POST` endpoints (idempotent upsert by `slug`):

```bash
make import       FILE=path/to/dsa_pack.json
make import-sql   FILE=path/to/sql_pack.json
make import-shell FILE=path/to/bash_or_git_pack.json
make import-sd    FILE=path/to/system_design_pack.json
```

See **[`docs/AUTHORING_PROBLEMS.md`](docs/AUTHORING_PROBLEMS.md)** for complete JSON schemas, grading modes (`stdio`/`driver`, `select`/`dml`, `stdout`/`workspace`/`both`), bare-remote Git recipes, and ready-to-import examples.

---

## Repository Layout

```text
4Son/
├── backend/
│   ├── judge/                  # Local sandboxed execution engines
│   │   ├── sandbox.py          # Shared bwrap + cgroup v2 (TasksMax / MemoryMax) + rlimit wrapper
│   │   ├── runner.py           # 4-language compiler & process-group judge (Python, C, Rust, Java)
│   │   ├── sql_runner.py       # Sandboxed SQLite judge launcher & table comparator
│   │   ├── sql_worker.py       # Pure-stdlib bwrap worker with authorizer + progress deadline
│   │   └── workspace_runner.py # Bubblewrap Bash & Git workspace judge + Sandbox sessions
│   ├── routers/                # FastAPI routers (sql.py, shell.py, system_design.py, learning.py)
│   ├── scripts/                # Idempotent CLI importers & System Design bank builder
│   ├── tests/                  # Pytest suites (API, sandbox security, Tailscale/PWA, learning, Phase 5 fixes)
│   ├── database.py             # SQLite WAL schema initialization & connection tuning
│   ├── learning.py             # SM-2 spaced repetition, weak-topics analytics & timed mock engine
│   ├── main.py                 # FastAPI app, single-port SPA serving, profiles & DSA endpoints
│   ├── security.py             # Tailscale-User-Login, Host & Origin SecurityGuardMiddleware
│   └── stats.py                # Unified 5-track streak & 52-week heatmap aggregation
├── data/
│   ├── 4son_200_problems.json       # 200 DSA challenges (Python, C, Rust, Java)
│   ├── 4son_100_sql_problems.json   # 100 case-based SQLite challenges
│   ├── 4son_100_bash_problems.json  # 100 Bash challenges (50 Easy / 30 Medium / 20 Hard)
│   ├── 4son_40_git_problems.json    # 40 Git CLI workflow challenges (15 Easy / 15 Medium / 10 Hard)
│   └── 4son_system_design_20.json   # 20 AI / Servers / Harnesses System Design prompts + 4-lang labs
├── docs/
│   ├── assets/                 # Hero SVG banner, animated GIF tour, and workspace screenshots
│   ├── audit/phase5/           # Verified 4-language reference solutions & Phase 5 audit reports
│   ├── ARCHITECTURE.md         # Judge internals, SQLite schema, sandboxing & API reference
│   ├── AUTHORING_PROBLEMS.md   # Custom JSON problem schemas & authoring recipes for all 5 tracks
│   └── TAILSCALE_SETUP.md      # Private Tailscale HTTPS & mobile PWA setup guide
├── frontend/
│   ├── public/                 # PWA manifest, app icons, and shell-only service worker (sw.js)
│   └── src/
│       ├── components/         # Navbar, CommandPalette, HostStatusBanner, MobileCodeToolbar, Canvases
│       ├── pages/              # Track banks, split/tabbed workspaces, Study Studio, Mock runner & Profile
│       └── lib/                # Offline Monaco setup, SWR API client & responsive media-query hook
├── Makefile                    # One-command dev, single-port serve, tailnet, seeding, test & build targets
├── serve-tailnet.sh            # Localhost-only launcher behind private HTTPS tailscale serve
└── start.sh                    # Zero-config bootstrap & concurrent dev launcher
```
