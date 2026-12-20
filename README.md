# 4Son — Local Offline-First DSA Practice Platform

**4Son** is a 100% local, offline-first LeetCode clone with zero logins, SQLite persistence (`data/4son.db`), instant local profile switching, and a local 4-language execution judge supporting strictly **Python (`python3`)**, **C (`gcc`)**, **Rust (`rustc`)**, and **Java (`javac`/`java`)**.

## Quick Start

```bash
chmod +x start.sh
./start.sh
# or
make start
```

- Frontend: `http://localhost:5173` (proxies `/api` to `:8000`)
- Backend API: `http://127.0.0.1:8000`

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
