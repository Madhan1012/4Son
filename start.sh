#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

BACKEND_PORT="${FOURSON_BACKEND_PORT:-6020}"
FRONTEND_PORT="${FOURSON_FRONTEND_PORT:-6021}"

VENV_PY="$ROOT_DIR/backend/.venv/bin/python"
if [ ! -x "$VENV_PY" ]; then
  echo "[4Son] Creating Python virtualenv in backend/.venv..."
  python3 -m venv "$ROOT_DIR/backend/.venv"
  "$ROOT_DIR/backend/.venv/bin/pip" install -r "$ROOT_DIR/backend/requirements.txt"
fi

if [ ! -d "$ROOT_DIR/frontend/node_modules" ]; then
  echo "[4Son] Installing frontend dependencies..."
  npm install --prefix "$ROOT_DIR/frontend"
fi

echo "[4Son] Initializing SQLite database (auto-seeding if empty)..."
"$VENV_PY" -c "from backend.database import init_db; path = init_db(seed_if_empty=True); print(f'[4Son] Database ready at {path}')"

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  echo ""
  echo "[4Son] Shutting down..."
  if [ -n "$FRONTEND_PID" ] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
    kill "$FRONTEND_PID" 2>/dev/null || true
  fi
  if [ -n "$BACKEND_PID" ] && kill -0 "$BACKEND_PID" 2>/dev/null; then
    kill "$BACKEND_PID" 2>/dev/null || true
  fi
  wait 2>/dev/null || true
}

trap cleanup INT TERM EXIT

echo "[4Son] Starting FastAPI backend on http://127.0.0.1:${BACKEND_PORT} ..."
"$VENV_PY" -m uvicorn backend.main:app --host 127.0.0.1 --port "$BACKEND_PORT" --reload &
BACKEND_PID=$!

echo "[4Son] Starting Vite frontend on http://localhost:${FRONTEND_PORT} ..."
VITE_API_PORT="$BACKEND_PORT" VITE_PORT="$FRONTEND_PORT" npm run dev --prefix "$ROOT_DIR/frontend" &
FRONTEND_PID=$!

echo "[4Son] Ready! Open http://localhost:${FRONTEND_PORT} in your browser."
wait "$BACKEND_PID" "$FRONTEND_PID"
