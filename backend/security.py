"""Request security middleware and sandbox-enforcement guards for 4Son.

Plain-language overview of what this module enforces:
  1. Distinguishes plain localhost traffic (your browser on this machine) from
     tailnet/proxied traffic (your phone or laptop arriving via ``tailscale serve``).
  2. For tailnet requests, requires ``FOURSON_ALLOWED_TAILSCALE_LOGIN`` to be set
     and requires the ``Tailscale-User-Login`` header injected by ``tailscale serve``
     to match it exactly. Requests without a matching login are rejected (403).
  3. Validates the ``Host`` (and ``X-Forwarded-Host``) header on every request to
     block DNS-rebinding attacks from untrusted websites.
  4. Validates the ``Origin`` (and ``Referer`` / ``Sec-Fetch-Site``) header on all
     requests that change data or execute code (POST/PUT/PATCH/DELETE) to block
     cross-site request forgery (CSRF).
  5. Restricts ``/admin/import`` endpoints to localhost by default.
  6. Refuses remote code execution (503) whenever ``bwrap`` is unavailable.
"""

from __future__ import annotations

import hmac
import os
import re
from typing import Any
from urllib.parse import urlparse

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from backend.judge.sandbox import env_requires_sandbox, is_bwrap_available

_LOCAL_CLIENT_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})
_LOCAL_HOST_NAMES = frozenset({"127.0.0.1", "localhost", "::1", "[::1]"})
_MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_PROXY_HEADERS = (
    "tailscale-user-login",
    "tailscale-user-name",
    "tailscale-user-profile-pic",
    "x-forwarded-for",
    "x-forwarded-host",
    "x-forwarded-proto",
    "x-real-ip",
    "forwarded",
)

# Strict RFC-style hostname check for Tailscale MagicDNS (*.ts.net)
_TS_NET_HOST_RE = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*\.ts\.net$"
)


def _split_host_port(raw_host: str) -> tuple[str, int | None] | None:
    """Parse a Host/X-Forwarded-Host header into (lowercase_host, optional_port)."""
    s = raw_host.strip().lower()
    if not s or any(ch.isspace() for ch in s) or "/" in s or "@" in s or "," in s:
        return None
    if s.startswith("["):
        end = s.find("]")
        if end == -1:
            return None
        host = s[: end + 1]
        rest = s[end + 1 :]
        if not rest:
            return host, None
        if not rest.startswith(":"):
            return None
        port_str = rest[1:]
        if not port_str.isdigit():
            return None
        port = int(port_str)
        return (host, port) if 1 <= port <= 65535 else None

    if ":" in s:
        parts = s.split(":")
        if len(parts) != 2 or not parts[0] or not parts[1].isdigit():
            return None
        port = int(parts[1])
        return (parts[0], port) if 1 <= port <= 65535 else None

    return s, None


def _is_testclient_request(request: Request) -> bool:
    client_host = (request.client.host if request.client else "").strip().lower()
    return client_host == "testclient"


def _is_local_host(host_only: str, *, allow_testserver: bool = False) -> bool:
    if host_only in _LOCAL_HOST_NAMES:
        return True
    if allow_testserver and host_only == "testserver":
        return True
    return False


def _configured_tailscale_host() -> tuple[str, int | None] | None:
    raw = os.environ.get("FOURSON_TAILSCALE_HOST", "").strip()
    if not raw:
        return None
    # Allow user to paste either "mybox.tail.ts.net" or "https://mybox.tail.ts.net"
    if "://" in raw:
        parsed = urlparse(raw)
        raw = parsed.netloc
    return _split_host_port(raw)


def _is_allowed_tailnet_host(host_only: str, port: int | None) -> bool:
    configured = _configured_tailscale_host()
    if configured is not None:
        cfg_host, cfg_port = configured
        if host_only != cfg_host:
            return False
        if cfg_port is not None and port is not None and port != cfg_port:
            return False
        return True
    return bool(_TS_NET_HOST_RE.match(host_only))


def _canonical_netloc(host_only: str, port: int | None, scheme: str) -> str:
    default_port = 443 if scheme == "https" else 80
    if port is None or port == default_port:
        return host_only
    return f"{host_only}:{port}"


def _parse_origin(raw_origin: str) -> tuple[str, str, int | None] | None:
    """Parse an Origin header strictly (scheme://host[:port], no path/query/userinfo)."""
    s = raw_origin.strip()
    if not s or s.lower() == "null":
        return None
    parsed = urlparse(s)
    if parsed.scheme not in ("http", "https"):
        return None
    if not parsed.netloc or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        return None
    if parsed.username or parsed.password:
        return None
    hp = _split_host_port(parsed.netloc)
    if hp is None:
        return None
    return parsed.scheme.lower(), hp[0], hp[1]


def _parse_referer_origin(raw_referer: str) -> tuple[str, str, int | None] | None:
    s = raw_referer.strip()
    if not s:
        return None
    parsed = urlparse(s)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    hp = _split_host_port(parsed.netloc)
    if hp is None:
        return None
    return parsed.scheme.lower(), hp[0], hp[1]


def _allowed_local_origins(request: Request, host_port: int | None) -> set[str]:
    ports: set[int | None] = {None, 80, 6000, 6001, host_port}
    for env_key in ("FOURSON_BACKEND_PORT", "FOURSON_FRONTEND_PORT"):
        val = os.environ.get(env_key, "").strip()
        if val.isdigit():
            ports.add(int(val))

    origins: set[str] = set()
    local_hosts = ["127.0.0.1", "localhost", "[::1]"]
    if _is_testclient_request(request):
        local_hosts.append("testserver")
    for h in local_hosts:
        for p in ports:
            origins.add(f"http://{_canonical_netloc(h, p, 'http')}")
    return origins


def is_remote_request(request: Request) -> bool:
    """Return True if the request arrived over a proxy, Tailscale, or non-loopback interface."""
    headers = request.headers
    for hdr in _PROXY_HEADERS:
        if headers.get(hdr):
            return True

    client_host = (request.client.host if request.client else "").strip().lower()
    if client_host and client_host not in _LOCAL_CLIENT_HOSTS:
        return True

    raw_host = headers.get("host", "")
    parsed_host = _split_host_port(raw_host)
    if parsed_host is None:
        # Missing or malformed Host header is treated as untrusted/remote
        return bool(raw_host)
    host_only, _ = parsed_host
    if not _is_local_host(host_only, allow_testserver=_is_testclient_request(request)):
        return True

    return False


def _allow_remote_admin_import() -> bool:
    val = os.environ.get("FOURSON_ALLOW_REMOTE_ADMIN_IMPORT", "").strip().lower()
    return val in ("1", "true", "yes", "on")


def evaluate_request_security(request: Request) -> str | None:
    """Validate Tailscale login, Host, Origin, and admin-import rules.

    Returns an error detail string (HTTP 403) when rejected, or None when allowed.
    """
    allow_testserver = _is_testclient_request(request)
    raw_host = request.headers.get("host", "")
    parsed_host = _split_host_port(raw_host)
    if parsed_host is None:
        return "Forbidden: missing or invalid Host header."
    host_only, host_port = parsed_host

    remote = is_remote_request(request)

    if remote:
        # 1. Tailscale identity check (fail closed when login env var or header is absent)
        allowed_login = os.environ.get("FOURSON_ALLOWED_TAILSCALE_LOGIN", "").strip().lower()
        if not allowed_login:
            return (
                "Tailnet access denied: FOURSON_ALLOWED_TAILSCALE_LOGIN is not configured "
                "on the server."
            )
        actual_login = request.headers.get("tailscale-user-login", "").strip().lower()
        if not actual_login:
            return "Tailnet access denied: missing Tailscale-User-Login header."
        if not hmac.compare_digest(actual_login, allowed_login):
            return "Tailnet access denied: Tailscale user login is not authorized."

        # 2. Host & X-Forwarded-Host validation
        raw_xfh = request.headers.get("x-forwarded-host", "").strip()
        xfh_parsed: tuple[str, int | None] | None = None
        if raw_xfh:
            xfh_parsed = _split_host_port(raw_xfh)
            if xfh_parsed is None or not _is_allowed_tailnet_host(xfh_parsed[0], xfh_parsed[1]):
                return "Forbidden: untrusted X-Forwarded-Host header."

        host_is_local = _is_local_host(host_only, allow_testserver=allow_testserver)
        host_is_tailnet = _is_allowed_tailnet_host(host_only, host_port)
        if not (host_is_local or host_is_tailnet):
            return "Forbidden: untrusted Host header."
        if host_is_local and xfh_parsed is None and _configured_tailscale_host() is None:
            # Proxied request with local Host and no X-Forwarded-Host or FOURSON_TAILSCALE_HOST:
            # still validate Origin strictly below if mutating.
            pass

        # 3. Block bulk admin imports over Tailscale by default
        if "/admin/import" in request.url.path and not _allow_remote_admin_import():
            return "Forbidden: admin import endpoints are restricted to plain localhost."

        # 4. Origin & Sec-Fetch-Site validation on state-changing / code-executing requests
        if request.method.upper() in _MUTATING_METHODS:
            sec_fetch_site = request.headers.get("sec-fetch-site", "").strip().lower()
            if sec_fetch_site and sec_fetch_site not in ("same-origin", "none"):
                return "Forbidden: cross-site request blocked by Sec-Fetch-Site policy."

            raw_origin = request.headers.get("origin")
            if not raw_origin:
                return (
                    "Forbidden: Origin header is required on tailnet requests that "
                    "change data or run code."
                )
            parsed_origin = _parse_origin(raw_origin)
            if parsed_origin is None:
                return "Forbidden: invalid Origin header."
            orig_scheme, orig_host, orig_port = parsed_origin
            if orig_scheme != "https":
                return "Forbidden: tailnet Origin must use HTTPS."
            if not _is_allowed_tailnet_host(orig_host, orig_port):
                return "Forbidden: Origin host is not an allowed Tailscale host."

            # Origin host/port must match the effective tailnet host of this request
            effective_tailnet: tuple[str, int | None] | None = None
            if xfh_parsed is not None:
                effective_tailnet = xfh_parsed
            elif host_is_tailnet:
                effective_tailnet = (host_only, host_port)
            elif _configured_tailscale_host() is not None:
                effective_tailnet = _configured_tailscale_host()

            if effective_tailnet is not None:
                expected_netloc = _canonical_netloc(
                    effective_tailnet[0], effective_tailnet[1], "https"
                )
                actual_netloc = _canonical_netloc(orig_host, orig_port, "https")
                if actual_netloc != expected_netloc:
                    return "Forbidden: Origin does not match request Host."

        return None

    # --- Plain localhost request ---
    if not _is_local_host(host_only, allow_testserver=allow_testserver):
        return "Forbidden: untrusted Host header."

    if request.method.upper() in _MUTATING_METHODS:
        sec_fetch_site = request.headers.get("sec-fetch-site", "").strip().lower()
        if sec_fetch_site and sec_fetch_site not in ("same-origin", "same-site", "none"):
            return "Forbidden: cross-site request blocked by Sec-Fetch-Site policy."

        allowed_origins = _allowed_local_origins(request, host_port)
        raw_origin = request.headers.get("origin")
        if raw_origin is not None:
            parsed_origin = _parse_origin(raw_origin)
            if parsed_origin is None:
                return "Forbidden: invalid Origin header."
            orig_scheme, orig_host, orig_port = parsed_origin
            origin_norm = f"{orig_scheme}://{_canonical_netloc(orig_host, orig_port, orig_scheme)}"
            if origin_norm not in allowed_origins:
                return "Forbidden: Origin is not allowed for local requests."
        else:
            raw_referer = request.headers.get("referer")
            if raw_referer:
                parsed_ref = _parse_referer_origin(raw_referer)
                if parsed_ref is None:
                    return "Forbidden: invalid Referer header."
                ref_scheme, ref_host, ref_port = parsed_ref
                ref_norm = f"{ref_scheme}://{_canonical_netloc(ref_host, ref_port, ref_scheme)}"
                if ref_norm not in allowed_origins:
                    return "Forbidden: Referer origin is not allowed for local requests."

    return None


class SecurityGuardMiddleware(BaseHTTPMiddleware):
    """Enforce Tailscale login, Host, and Origin checks plus baseline security headers."""

    async def dispatch(self, request: Request, call_next: Any):
        rejection = evaluate_request_security(request)
        if rejection is not None:
            return JSONResponse(status_code=403, content={"detail": rejection})

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response


def require_sandbox_for_request(request: Request) -> bool:
    """Enforce that bubblewrap is available for remote requests (and when forced by env).

    Returns whether sandboxing is strictly required for downstream runner calls.
    Raises HTTP 503 if a remote (or sandbox-required) execution request arrives while
    bubblewrap is unavailable.
    """
    must_sandbox = is_remote_request(request) or env_requires_sandbox()
    if must_sandbox and not is_bwrap_available():
        raise HTTPException(
            status_code=503,
            detail=(
                "Remote code execution refused: bubblewrap (bwrap) sandbox is unavailable "
                "on this host."
            ),
        )
    return must_sandbox
