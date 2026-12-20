# 4Son — Local Offline-First DSA Practice Platform

**4Son** is a 100% local, offline-first LeetCode clone with zero logins, SQLite persistence (`data/4son.db`), instant local profile switching, and a local 4-language execution judge supporting strictly **Python (`python3`)**, **C (`gcc`)**, **Rust (`rustc`)**, and **Java (`javac`/`java`)**.

## Quick Start

```bash
./start.sh
# or
make start
```

- Frontend: `http://localhost:6021` (proxies `/api` to `:6020`)
- Backend API: `http://127.0.0.1:6020`

Override ports anytime via `FOURSON_BACKEND_PORT` / `FOURSON_FRONTEND_PORT`.

## Keyboard Shortcuts

- `Ctrl+K`: Quick Command Palette (fuzzy-jump to any problem, switch profile, toggle theme, pick random)
- `Ctrl+'`: Run sample / custom test cases
- `Ctrl+Enter`: Submit against all test cases

## Importing Questions

Import DSA or SQL JSON question files (idempotent upsert by `slug`):

```bash
# DSA bank (200 problems)
make import FILE=data/4son_200_problems.json

# SQL bank (100 case-based SQLite problems)
make import-sql FILE=data/4son_100_sql_problems.json

# System Design bank (20 AI / Servers / Harnesses prompts + 4-lang labs)
make seed-sd

# Bash & Git tracks (100 Bash + 40 Git via Workspace Judge)
make seed-shell
make import-shell FILE=data/4son_100_bash_problems.json
```

You can also POST JSON arrays directly to `POST /api/admin/import` (DSA), `POST /api/sql/admin/import` (SQL), `POST /api/admin/import-shell` (Bash/Git), or `POST /api/system-design/admin/import` (System Design).

## Running Tests & Production Build

```bash
make test
make build
```
