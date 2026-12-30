# Tailscale Setup Guide (Private Phone & Laptop Access)

This guide walks through accessing 4Son over HTTPS from your phone and laptop on your private Tailscale network (**tailnet**) without exposing 4Son to the public internet.

---

## How the Security Layers Work (Plain Language)

1. **Single localhost-only port (`127.0.0.1:6000`):** FastAPI serves both the API (`/api/*`) and the built React frontend (`frontend/dist`) from `127.0.0.1` — never `0.0.0.0`. Nothing on your Wi-Fi/LAN or the public internet can connect directly.
2. **Private HTTPS via `tailscale serve` (never `tailscale funnel`):** Tailscale terminates TLS using your machine's MagicDNS certificate and forwards traffic privately over WireGuard to `http://127.0.0.1:6000`.
3. **Tailscale identity allowlist (`Tailscale-User-Login`):** For every request arriving via Tailscale, `tailscale serve` injects the authenticated `Tailscale-User-Login` header (stripping any spoofed header from the client). 4Son rejects every tailnet request (`403 Forbidden`) unless that header matches `FOURSON_ALLOWED_TAILSCALE_LOGIN`. Plain localhost access (`http://127.0.0.1:6000`) still works on your host machine without Tailscale headers.
4. **`Host` and `Origin` checks:**
   - Every request must have a valid `Host` (and `X-Forwarded-Host`) header, blocking DNS-rebinding attacks.
   - Every request that changes data or runs code (`POST`, `PUT`, `PATCH`, `DELETE`) must carry a matching `Origin`, blocking cross-site request forgery (CSRF).
   - Bulk `/admin/import` endpoints are blocked over Tailscale by default (localhost only).
5. **Mandatory `bwrap` sandboxing:** `make serve-tailnet` sets `FOURSON_REQUIRE_SANDBOX=1` and verifies `bwrap` before starting. Remote execution is refused (`503`) if `bwrap` is unavailable.

---

## One-Time Prerequisites

1. **Install and connect Tailscale** on your Linux host, phone, and laptop (all signed in to the same Tailscale account):
   ```bash
   tailscale status
   ```
2. **Enable MagicDNS and HTTPS Certificates** in the Tailscale Admin Console (`DNS` tab → enable **MagicDNS** and **HTTPS Certificates**).
3. **Allow your Linux user to run `tailscale serve` without `sudo`** (one-time command):
   ```bash
   sudo tailscale set --operator=$USER
   ```
4. **Find your exact Tailscale login name:**
   ```bash
   tailscale status --json | python3 -c "import json,sys; d=json.load(sys.stdin); uid=str(d['Self']['UserID']); print(d['User'][uid]['LoginName'])"
   ```
   (Usually your email or handle, e.g. `you@example.com` or `you@github`.)

---

## Running 4Son Over Tailscale

```bash
FOURSON_ALLOWED_TAILSCALE_LOGIN="you@example.com" make serve-tailnet
```

What this does automatically:
- Builds the production frontend (`frontend/dist`)
- Verifies `bwrap` sandboxing works
- Auto-detects your node's MagicDNS name (`FOURSON_TAILSCALE_HOST`)
- Starts 4Son on `http://127.0.0.1:6000` (without `--reload`)
- Starts `tailscale serve --https=443 http://127.0.0.1:6000` in the foreground

Open the printed `https://<machine>.<tailnet>.ts.net` URL on your phone or laptop. Press `Ctrl+C` when done to stop both `tailscale serve` and 4Son cleanly.

### Optional Overrides

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `FOURSON_ALLOWED_TAILSCALE_LOGIN` | *(required)* | Exact `Tailscale-User-Login` permitted over Tailscale |
| `FOURSON_TAILSCALE_HOST` | *(auto-detected)* | Explicit MagicDNS hostname allowed in `Host`/`Origin` |
| `BACKEND_PORT` / `FOURSON_BACKEND_PORT` | `6000` | Local `127.0.0.1` port serving UI + API |
| `TAILSCALE_HTTPS_PORT` | `443` | Tailnet HTTPS port (e.g. `8443` if port 443 is already used by another service) |

---

## Installing as a Phone App (PWA)

Because `tailscale serve` provides valid HTTPS, you can install 4Son directly to your phone's home screen:

- **Android (Chrome / Edge):** Open your `https://<machine>.<tailnet>.ts.net` URL and tap the **Install** button in the top navbar (or browser menu → **Install app**).
- **iPhone / iPad (Safari):** Open your URL, tap **Share** → **Add to Home Screen**.

The service worker caches only the UI shell and static bundles—never `/api/*`. If your Linux host is asleep or Tailscale is disconnected, 4Son displays a **Host Unreachable** banner with a **Retry** button and automatically reconnects once the host is back online.
