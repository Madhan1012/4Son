<div align="center">
  <img src="docs/assets/hero-banner.svg" alt="4Son — Local Engineering Practice Studio" width="100%" />

  <p>
    <strong>100% Local &amp; Offline-First Engineering Practice Platform</strong><br />
    460 Curated Challenges · 5 Practice Tracks · Native Compilers &amp; Bubblewrap Sandboxing · Zero Accounts · Single SQLite WAL File
  </p>

  <p>
    <a href="#quick-start">Quick Start</a> ·
    <a href="#practice-tracks">5 Practice Tracks</a> ·
    <a href="#visual-walkthrough">Visual Walkthrough</a> ·
    <a href="#architecture--sandboxing">Architecture</a> ·
    <a href="#cli--keyboard-shortcuts">CLI &amp; Shortcuts</a> ·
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
- **Real Native Compilers & Sandboxed Judges:** Execute **Python**, **C**, **Rust**, and **Java** with an LRU compiled-binary cache; run **SQLite** against an authorizer-locked in-memory VM; and grade **Bash** & **Git** scripts inside network-isolated Linux `bubblewrap` (`bwrap`) containers.
- **Truly Offline Bundle:** Monaco Editor web workers, Mermaid v11 diagramming, interactive Node-Arrow & Freehand canvases, and all 460 problem banks are bundled locally—zero runtime CDN fetches.
- **Single-File SQLite WAL Persistence:** Profiles, per-language auto-saved drafts, whiteboard & architecture diagrams, notes, bookmarks, submission history, and a 52-week contribution heatmap live in `data/4son.db`.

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

- **4-Language Compiler Judge (`backend/judge/runner.py`):** Compiles C (`-O2 -std=c17`), Rust (`-O`), and Java into a 32-entry thread-safe LRU binary cache, evaluates cases across 4 worker threads, caps stdout/stderr at 64 KB, and kills full process groups (`os.killpg`) on timeout.
- **In-Memory SQLite Judge (`backend/judge/sql_runner.py`):** Runs each test case inside an isolated `:memory:` connection locked down via `sqlite3.set_authorizer` (blocking `ATTACH`, `DETACH`, and filesystem access) and bounded via `set_progress_handler`.
- **Unified Workspace Judge (`backend/judge/workspace_runner.py`):** Enforces pre-execution regex constraints, keeps solution scripts outside the mounted working tree (`sandbox/` vs `meta/`), isolates user Bash/Git commands inside `bwrap --unshare-net --unshare-pid` with read-only system mounts (or `RLIMIT_CPU` / `RLIMIT_FSIZE` / `RLIMIT_NPROC` fallback), and snapshots before/after file trees and Git commit graphs.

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
│   ├── judge/                  # Local execution engines
│   │   ├── runner.py           # 4-language compiler & process-group judge (Python, C, Rust, Java)
│   │   ├── sql_runner.py       # Authorizer-locked in-memory SQLite judge
│   │   └── workspace_runner.py # Bubblewrap / rlimit Bash & Git workspace judge + Sandbox sessions
│   ├── routers/                # Modular FastAPI routers (sql.py, shell.py, system_design.py)
│   ├── scripts/                # Idempotent CLI importers & System Design bank builder
│   ├── tests/                  # Pytest suites covering APIs, sandboxing, and reference solutions
│   ├── database.py             # SQLite WAL schema initialization & connection tuning
│   ├── main.py                 # FastAPI app, toolchain health, profiles, and DSA endpoints
│   └── stats.py                # Unified 5-track streak & 52-week heatmap aggregation
├── data/
│   ├── 4son_200_problems.json       # 200 DSA challenges (Python, C, Rust, Java)
│   ├── 4son_100_sql_problems.json   # 100 case-based SQLite challenges
│   ├── 4son_100_bash_problems.json  # 100 Bash challenges (50 Easy / 30 Medium / 20 Hard)
│   ├── 4son_40_git_problems.json    # 40 Git CLI workflow challenges (15 Easy / 15 Medium / 10 Hard)
│   └── 4son_system_design_20.json   # 20 AI / Servers / Harnesses System Design prompts + 4-lang labs
├── docs/
│   ├── assets/                 # Hero SVG banner, animated GIF tour, and workspace screenshots
│   ├── ARCHITECTURE.md         # Judge internals, SQLite schema, sandboxing & API reference
│   └── AUTHORING_PROBLEMS.md   # Custom JSON problem schemas & authoring recipes for all 5 tracks
├── frontend/
│   └── src/
│       ├── components/         # Navbar, CommandPalette, MermaidDiagram, NodeArrowCanvas, FreehandCanvas, Inspectors
│       ├── pages/              # Resizable split-pane workspaces, track problem tables, and Profile dashboard
│       └── lib/                # Offline Monaco worker setup & SWR caching API client
├── Makefile                    # One-command dev, seeding, importing, testing, and build targets
└── start.sh                    # Zero-config bootstrap & concurrent launcher
```
