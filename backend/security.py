"""Request classification and sandbox-enforcement guards for 4Son."""

from __future__ import annotations

from fastapi import HTTPException, Request

from backend.judge.sandbox import env_requires_sandbox, is_bwrap_available

_LOCAL_CLIENT_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})
_LOCAL_HOST_HEADERS = frozenset({"127.0.0.1", "localhost", "::1", "[::1]", "testserver"})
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


def _strip_host_port(raw_host: str) -> str:
    host = raw_host.strip().lower()
    if not host:
        return ""
    if host.startswith("["):
        end = host.find("]")
        return host[: end + 1] if end != -1 else host
    if ":" in host:
        return host.split(":", 1)[0]
    return host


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
    host_only = _strip_host_port(raw_host)
    if host_only and host_only not in _LOCAL_HOST_HEADERS:
        return True

    return False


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
