#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

BACKEND_PORT="${FOURSON_BACKEND_PORT:-6000}"
TAILSCALE_HTTPS_PORT="${FOURSON_TAILSCALE_HTTPS_PORT:-443}"
ALLOWED_LOGIN="${FOURSON_ALLOWED_TAILSCALE_LOGIN:-}"

if [ -z "$ALLOWED_LOGIN" ]; then
  cat >&2 <<'EOF'
[4Son] Error: FOURSON_ALLOWED_TAILSCALE_LOGIN is required for tailnet access.

Set it to your Tailscale user login (usually your email or GitHub handle, e.g. you@example.com):

  FOURSON_ALLOWED_TAILSCALE_LOGIN="you@example.com" make serve-tailnet

Tip: find your login with:
  tailscale status --json | python3 -c "import json,sys; d=json.load(sys.stdin); uid=str(d['Self']['UserID']); print(d['User'][uid]['LoginName'])"
EOF
  exit 1
fi

if ! command -v tailscale >/dev/null 2>&1; then
  echo "[4Son] Error: 'tailscale' CLI not found on PATH. Install Tailscale first." >&2
  exit 1
fi

VENV_PY="$ROOT_DIR/backend/.venv/bin/python"
if [ ! -x "$VENV_PY" ]; then
  echo "[4Son] Virtualenv missing; running make setup..."
  make setup
fi

echo "[4Son] Verifying bubblewrap (bwrap) sandbox..."
if ! "$VENV_PY" -c "import sys; from backend.judge.sandbox import is_bwrap_available; sys.exit(0 if is_bwrap_available(force=True) else 1)"; then
  echo "[4Son] Error: bubblewrap (bwrap) is unavailable. Refusing to expose 4Son over Tailscale without sandboxing." >&2
  exit 1
fi

if [ ! -f "$ROOT_DIR/frontend/dist/index.html" ]; then
  echo "[4Son] Building frontend production bundle..."
  npm run build --prefix "$ROOT_DIR/frontend"
fi

# Auto-detect this node's MagicDNS hostname unless FOURSON_TAILSCALE_HOST was supplied
TAILSCALE_HOST="${FOURSON_TAILSCALE_HOST:-}"
if [ -z "$TAILSCALE_HOST" ]; then
  TAILSCALE_HOST="$(
    tailscale status --json 2>/dev/null | "$VENV_PY" -c '
import json, sys
try:
    data = json.load(sys.stdin)
    dns = (data.get("Self") or {}).get("DNSName") or ""
    print(dns.rstrip("."))
except Exception:
    print("")
' || true
  )"
fi

if [ -z "$TAILSCALE_HOST" ]; then
  echo "[4Son] Warning: Could not auto-detect MagicDNS hostname via 'tailscale status --json'." >&2
  echo "[4Son] Continuing with *.ts.net host matching; make sure Tailscale is running (tailscale up)." >&2
fi

echo "[4Son] Initializing SQLite database (auto-seeding if empty)..."
"$VENV_PY" -c "from backend.database import init_db; path = init_db(seed_if_empty=True); print(f'[4Son] Database ready at {path}')"

UVICORN_PID=""

cleanup() {
  echo ""
  echo "[4Son] Shutting down Tailscale serve and backend..."
  if [ -n "$UVICORN_PID" ] && kill -0 "$UVICORN_PID" 2>/dev/null; then
    kill "$UVICORN_PID" 2>/dev/null || true
    wait "$UVICORN_PID" 2>/dev/null || true
  fi
}

trap cleanup INT TERM EXIT

# Bind strictly to 127.0.0.1 (never 0.0.0.0) and enforce bwrap sandboxing
export FOURSON_ALLOWED_TAILSCALE_LOGIN="$ALLOWED_LOGIN"
export FOURSON_BACKEND_PORT="$BACKEND_PORT"
export FOURSON_REQUIRE_SANDBOX=1
if [ -n "$TAILSCALE_HOST" ]; then
  export FOURSON_TAILSCALE_HOST="$TAILSCALE_HOST"
fi

echo "[4Son] Starting single-port 4Son server on http://127.0.0.1:${BACKEND_PORT} ..."
"$VENV_PY" -m uvicorn backend.main:app --host 127.0.0.1 --port "$BACKEND_PORT" &
UVICORN_PID=$!

# Wait until local server is accepting connections
"$VENV_PY" - "$BACKEND_PORT" <<'PY'
import sys, time, urllib.request
port = sys.argv[1]
url = f"http://127.0.0.1:{port}/api/system/toolchains"
for _ in range(60):
    try:
        with urllib.request.urlopen(url, timeout=1) as resp:
            if resp.status == 200:
                sys.exit(0)
    except Exception:
        time.sleep(0.25)
sys.stderr.write("[4Son] Timed out waiting for local backend to become ready.\n")
sys.exit(1)
PY

if [ -n "$TAILSCALE_HOST" ]; then
  if [ "$TAILSCALE_HTTPS_PORT" = "443" ]; then
    PUBLIC_URL="https://${TAILSCALE_HOST}"
  else
    PUBLIC_URL="https://${TAILSCALE_HOST}:${TAILSCALE_HTTPS_PORT}"
  fi
else
  PUBLIC_URL="https://<your-tailscale-hostname>"
fi

echo ""
echo "[4Son] Local access:   http://127.0.0.1:${BACKEND_PORT}"
echo "[4Son] Tailnet access: ${PUBLIC_URL} (allowed login: ${ALLOWED_LOGIN})"
echo "[4Son] Starting 'tailscale serve' in foreground (press Ctrl+C to stop both)..."
echo "[4Son] Tip: if permission is denied, run once: sudo tailscale set --operator=\$USER"
echo ""

# Never use 'tailscale funnel' — private tailnet HTTPS only
tailscale serve --https="${TAILSCALE_HTTPS_PORT}" "http://127.0.0.1:${BACKEND_PORT}"
