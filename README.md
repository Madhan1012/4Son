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

Import one or more JSON question files (idempotent upsert by `slug`):

```bash
backend/.venv/bin/python -m backend.scripts.import_problems data/seed_sample.json
# or via Makefile
make import FILE=data/my_200_problems.json
```

You can also POST the JSON array directly to `POST /api/admin/import`.

## Running Tests & Production Build

```bash
make test
make build
```
