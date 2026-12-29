"""Phase 2 tests: single-port frontend serving, Tailscale auth, and Host/Origin checks."""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from backend.database import init_db
from backend.main import app

DSA_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sample.json"
SQL_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sql_sample.json"
SD_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "4son_system_design_20.json"
SHELL_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_shell_sample.json"


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    db_file = tmp_path / "tailscale_test_4son.db"
    dist_dir = tmp_path / "dist"
    (dist_dir / "assets").mkdir(parents=True)
    (dist_dir / "index.html").write_text(
        "<!doctype html><html><body><div id='root'>4SON_SPA</div></body></html>",
        encoding="utf-8",
    )
    (dist_dir / "assets" / "app-abc123.js").write_text(
        "console.log('4son');\n", encoding="utf-8"
    )
    (tmp_path / "outside_secret.txt").write_text("DO_NOT_SERVE", encoding="utf-8")

    monkeypatch.setenv("FOURSON_DB_PATH", str(db_file))
    monkeypatch.setenv("FOURSON_FRONTEND_DIST", str(dist_dir))
    monkeypatch.delenv("FOURSON_ALLOWED_TAILSCALE_LOGIN", raising=False)
    monkeypatch.delenv("FOURSON_TAILSCALE_HOST", raising=False)
    monkeypatch.delenv("FOURSON_REQUIRE_SANDBOX", raising=False)

    init_db(
        db_path=db_file,
        seed_if_empty=True,
        seed_path=DSA_SEED_PATH,
        seed_sql_if_empty=True,
        sql_seed_path=SQL_SEED_PATH,
        seed_sd_if_empty=True,
        sd_seed_path=SD_SEED_PATH,
        seed_shell_if_empty=True,
        shell_seed_path=SHELL_SEED_PATH,
    )
    with TestClient(app) as tc:
        yield tc


def _tailnet_headers(
    *,
    login: str | None = "madhan@example.com",
    xfh: str | None = "zenbook.tail123.ts.net",
    host: str = "127.0.0.1:6000",
    origin: str | None = "https://zenbook.tail123.ts.net",
    extra: dict[str, str] | None = None,
) -> dict[str, str]:
    hdrs: dict[str, str] = {
        "Host": host,
        "X-Forwarded-For": "100.64.0.10",
        "X-Forwarded-Proto": "https",
    }
    if xfh is not None:
        hdrs["X-Forwarded-Host"] = xfh
    if login is not None:
        hdrs["Tailscale-User-Login"] = login
    if origin is not None:
        hdrs["Origin"] = origin
    if extra:
        hdrs.update(extra)
    return hdrs


# ---------------------------------------------------------------------------
# 1. Single-Port Built Frontend + API Serving
# ---------------------------------------------------------------------------


def test_single_port_serves_spa_assets_and_api_404(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Root and SPA client-side routes serve index.html with security headers
    for path in ("/", "/problems", "/problems/two-sum", "/sql", "/bash", "/git", "/system-design", "/study", "/study/mock/1", "/profile"):
        resp = client.get(path, headers={"Host": "127.0.0.1:6000"})
        assert resp.status_code == 200
        assert "4SON_SPA" in resp.text
        assert resp.headers["cache-control"] == "no-cache"
        assert resp.headers["x-content-type-options"] == "nosniff"
        assert resp.headers["x-frame-options"] == "DENY"
        assert resp.headers["referrer-policy"] == "same-origin"

    # Hashed static asset served with immutable cache header
    asset = client.get("/assets/app-abc123.js", headers={"Host": "127.0.0.1:6000"})
    assert asset.status_code == 200
    assert "console.log('4son')" in asset.text
    assert "immutable" in asset.headers["cache-control"]

    # Missing asset returns 404 (not index.html)
    missing_asset = client.get("/assets/does-not-exist.js", headers={"Host": "127.0.0.1:6000"})
    assert missing_asset.status_code == 404

    # Unknown /api/* path returns JSON 404 (not index.html)
    missing_api = client.get("/api/not-a-real-endpoint", headers={"Host": "127.0.0.1:6000"})
    assert missing_api.status_code == 404
    assert "4SON_SPA" not in missing_api.text

    # Path traversal cannot escape frontend/dist
    trav = client.get("/..%2foutside_secret.txt", headers={"Host": "127.0.0.1:6000"})
    assert "DO_NOT_SERVE" not in trav.text

    # Helpful 503 when dist/index.html is missing
    empty_dist = tmp_path / "empty_dist"
    empty_dist.mkdir()
    monkeypatch.setenv("FOURSON_FRONTEND_DIST", str(empty_dist))
    unbuilt = client.get("/", headers={"Host": "127.0.0.1:6000"})
    assert unbuilt.status_code == 503
    assert "make build" in unbuilt.json()["detail"]


# ---------------------------------------------------------------------------
# 2. Tailscale-User-Login Allowlist & Plain Localhost Compatibility
# ---------------------------------------------------------------------------


def test_tailnet_auth_rejects_missing_unconfigured_or_wrong_login(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1. Plain localhost works even with no Tailscale config
    assert client.get("/api/problems", headers={"Host": "127.0.0.1:6000"}).status_code == 200
    assert client.get("/", headers={"Host": "localhost:6000"}).status_code == 200

    # 2. Tailnet request rejected when FOURSON_ALLOWED_TAILSCALE_LOGIN is not set
    hdrs = _tailnet_headers(login="madhan@example.com")
    assert client.get("/api/problems", headers=hdrs).status_code == 403
    assert client.get("/", headers=hdrs).status_code == 403

    # Configure allowed login + tailnet host
    monkeypatch.setenv("FOURSON_ALLOWED_TAILSCALE_LOGIN", "madhan@example.com")
    monkeypatch.setenv("FOURSON_TAILSCALE_HOST", "zenbook.tail123.ts.net")

    # 3. Tailnet request WITHOUT Tailscale-User-Login (e.g. tagged device / misconfigured proxy) -> 403
    no_login = _tailnet_headers(login=None)
    res_no_login = client.get("/api/problems", headers=no_login)
    assert res_no_login.status_code == 403
    assert "Tailscale-User-Login" in res_no_login.json()["detail"]
    assert client.get("/", headers=no_login).status_code == 403

    # 4. Tailnet request with WRONG Tailscale-User-Login -> 403
    wrong_login = _tailnet_headers(login="other@example.com")
    res_wrong = client.get("/api/problems", headers=wrong_login)
    assert res_wrong.status_code == 403

    # 5. Tailnet request with MATCHING login (case-insensitive) -> 200
    ok_proxied = _tailnet_headers(login="Madhan@Example.COM")
    assert client.get("/", headers=ok_proxied).status_code == 200
    assert client.get("/api/problems", headers=ok_proxied).status_code == 200

    # Also works when tailscale serve preserves Host directly as *.ts.net
    ok_direct_host = _tailnet_headers(
        login="madhan@example.com",
        host="zenbook.tail123.ts.net",
        xfh=None,
    )
    assert client.get("/api/problems", headers=ok_direct_host).status_code == 200

    # 6. Plain localhost STILL works alongside tailnet configuration
    assert client.get("/api/problems", headers={"Host": "127.0.0.1:6000"}).status_code == 200
    assert client.get("/", headers={"Host": "localhost:6000"}).status_code == 200


# ---------------------------------------------------------------------------
# 3. Host & Origin Checks on Data-Mutating and Code-Executing Requests
# ---------------------------------------------------------------------------


def test_host_and_origin_checks_tailnet_and_localhost(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FOURSON_ALLOWED_TAILSCALE_LOGIN", "madhan@example.com")
    monkeypatch.setenv("FOURSON_TAILSCALE_HOST", "zenbook.tail123.ts.net")

    dsa_id = client.get("/api/problems/two-sum", headers={"Host": "127.0.0.1:6000"}).json()["id"]
    run_payload = {
        "profile_id": 1,
        "problem_id": dsa_id,
        "language": "python",
        "code": "print('0 1')",
    }
    draft_payload = {
        "profile_id": 1,
        "problem_id": dsa_id,
        "language": "python",
        "code": "# draft",
    }

    # --- DNS rebinding (bad Host) blocked on both GET and POST ---
    assert client.get("/api/problems", headers={"Host": "evil.example:6000"}).status_code == 403
    assert (
        client.post(
            "/api/execute/run",
            json=run_payload,
            headers={"Host": "evil.example:6000", "Origin": "http://evil.example:6000"},
        ).status_code
        == 403
    )

    # --- Tailnet Host mismatch (different *.ts.net when FOURSON_TAILSCALE_HOST is pinned) ---
    wrong_ts_host = _tailnet_headers(
        xfh="otherbox.tail999.ts.net",
        origin="https://otherbox.tail999.ts.net",
    )
    assert client.get("/api/problems", headers=wrong_ts_host).status_code == 403
    assert client.post("/api/execute/run", json=run_payload, headers=wrong_ts_host).status_code == 403

    # --- Tailnet Origin checks on mutating & code-executing requests ---
    # Missing Origin -> 403
    assert (
        client.post(
            "/api/execute/run",
            json=run_payload,
            headers=_tailnet_headers(origin=None),
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/api/drafts",
            json=draft_payload,
            headers=_tailnet_headers(origin=None),
        ).status_code
        == 403
    )

    # Origin: null -> 403
    assert (
        client.post(
            "/api/execute/run",
            json=run_payload,
            headers=_tailnet_headers(origin="null"),
        ).status_code
        == 403
    )

    # Non-HTTPS Origin -> 403
    assert (
        client.post(
            "/api/execute/run",
            json=run_payload,
            headers=_tailnet_headers(origin="http://zenbook.tail123.ts.net"),
        ).status_code
        == 403
    )

    # Cross-origin Origin -> 403
    assert (
        client.post(
            "/api/execute/run",
            json=run_payload,
            headers=_tailnet_headers(origin="https://attacker.example"),
        ).status_code
        == 403
    )

    # Cross-site Sec-Fetch-Site -> 403
    assert (
        client.put(
            "/api/drafts",
            json=draft_payload,
            headers=_tailnet_headers(extra={"Sec-Fetch-Site": "cross-site"}),
        ).status_code
        == 403
    )

    # Matching tailnet HTTPS Origin -> 200 OK (for both data save and code execution!)
    assert (
        client.put(
            "/api/drafts",
            json=draft_payload,
            headers=_tailnet_headers(),
        ).status_code
        == 200
    )
    run_ok = client.post(
        "/api/execute/run",
        json=run_payload,
        headers=_tailnet_headers(),
    )
    assert run_ok.status_code == 200

    # Custom Tailscale HTTPS port (e.g. :8443) matches when X-Forwarded-Host and Origin agree
    custom_port_hdrs = _tailnet_headers(
        xfh="zenbook.tail123.ts.net:8443",
        origin="https://zenbook.tail123.ts.net:8443",
    )
    assert client.put("/api/drafts", json=draft_payload, headers=custom_port_hdrs).status_code == 200

    # --- Localhost Origin & Referer CSRF protection ---
    assert (
        client.post(
            "/api/execute/run",
            json=run_payload,
            headers={"Host": "127.0.0.1:6000", "Origin": "https://evil.example"},
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/api/drafts",
            json=draft_payload,
            headers={"Host": "127.0.0.1:6000", "Origin": "null"},
        ).status_code
        == 403
    )
    assert (
        client.put(
            "/api/drafts",
            json=draft_payload,
            headers={"Host": "127.0.0.1:6000", "Referer": "https://evil.example/csrf"},
        ).status_code
        == 403
    )

    # Valid localhost & Vite dev origins succeed
    assert (
        client.put(
            "/api/drafts",
            json=draft_payload,
            headers={"Host": "127.0.0.1:6000", "Origin": "http://127.0.0.1:6000"},
        ).status_code
        == 200
    )
    assert (
        client.put(
            "/api/drafts",
            json=draft_payload,
            headers={"Host": "127.0.0.1:6000", "Origin": "http://localhost:6001"},
        ).status_code
        == 200
    )


# ---------------------------------------------------------------------------
# 4. Admin Import Endpoints Restricted to Plain Localhost
# ---------------------------------------------------------------------------


def test_admin_import_blocked_over_tailnet_allowed_on_localhost(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FOURSON_ALLOWED_TAILSCALE_LOGIN", "madhan@example.com")
    monkeypatch.setenv("FOURSON_TAILSCALE_HOST", "zenbook.tail123.ts.net")

    valid_tailnet = _tailnet_headers()
    for ep in (
        "/api/admin/import",
        "/api/admin/import-shell",
        "/api/sql/admin/import",
        "/api/shell/admin/import",
        "/api/system-design/admin/import",
    ):
        res = client.post(ep, json=[], headers=valid_tailnet)
        assert res.status_code == 403, f"Expected 403 for remote {ep}, got {res.status_code}"

    # Localhost still works
    local_res = client.post(
        "/api/admin/import",
        json=[],
        headers={"Host": "127.0.0.1:6000", "Origin": "http://127.0.0.1:6000"},
    )
    assert local_res.status_code == 200


# ---------------------------------------------------------------------------
# 5. Phase 3 PWA Manifest, Icons & Service Worker Serving
# ---------------------------------------------------------------------------


def test_pwa_manifest_and_service_worker_assets(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    public_dir = Path(__file__).resolve().parent.parent.parent / "frontend" / "public"
    manifest_path = public_dir / "manifest.webmanifest"
    sw_path = public_dir / "sw.js"
    assert manifest_path.is_file()
    assert sw_path.is_file()

    manifest_data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest_data["display"] == "standalone"
    assert manifest_data["start_url"] == "/problems"
    icon_sizes = {icon["sizes"] for icon in manifest_data["icons"]}
    assert {"192x192", "512x512"}.issubset(icon_sizes)
    for icon in manifest_data["icons"]:
        icon_file = public_dir / icon["src"].lstrip("/")
        assert icon_file.is_file(), f"Missing PWA icon: {icon_file}"

    sw_text = sw_path.read_text(encoding="utf-8")
    assert 'url.pathname.startsWith("/api/")' in sw_text

    # Serve directly from frontend/public (or built dist) via FastAPI single-port route
    dist_dir = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    if (dist_dir / "index.html").is_file():
        monkeypatch.setenv("FOURSON_FRONTEND_DIST", str(dist_dir))
        monkeypatch.setenv("FOURSON_ALLOWED_TAILSCALE_LOGIN", "madhan@example.com")
        monkeypatch.setenv("FOURSON_TAILSCALE_HOST", "zenbook.tail123.ts.net")

        # Localhost serves manifest + SW with no-cache and proper MIME types
        m_res = client.get("/manifest.webmanifest", headers={"Host": "127.0.0.1:6000"})
        assert m_res.status_code == 200
        assert "application/manifest+json" in m_res.headers["content-type"]
        assert m_res.headers["cache-control"] == "no-cache"
        assert m_res.json()["short_name"] == "4Son"

        sw_res = client.get("/sw.js", headers={"Host": "127.0.0.1:6000"})
        assert sw_res.status_code == 200
        assert sw_res.headers["cache-control"] == "no-cache"
        assert "4son-shell" in sw_res.text

        icon_res = client.get("/icon-192.png", headers={"Host": "127.0.0.1:6000"})
        assert icon_res.status_code == 200
        assert icon_res.headers["content-type"].startswith("image/png")

        # Valid tailnet user can install the PWA; unauthorized tailnet user is rejected
        assert client.get("/manifest.webmanifest", headers=_tailnet_headers()).status_code == 200
        assert (
            client.get("/manifest.webmanifest", headers=_tailnet_headers(login="other@example.com")).status_code
            == 403
        )
