"""End-to-end REST API integration tests for 4Son's Bash & Git tracks (/api/shell/*)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.database import get_db, init_db
from backend.main import app
from backend.scripts.import_shell_problems import import_shell_file_with_conn

DSA_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sample.json"
SQL_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sql_sample.json"
SD_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "4son_system_design_20.json"
SHELL_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_shell_sample.json"


@pytest.fixture()
def shell_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "test_shell_4son.db"
    monkeypatch.setenv("FOURSON_DB_PATH", str(db_file))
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


def test_shell_idempotent_import_and_list_filters(shell_client: TestClient) -> None:
    # Re-importing the exact same file creates 0 duplicates
    with get_db() as conn:
        res = import_shell_file_with_conn(conn, SHELL_SEED_PATH)
        assert res["total"] == 4
        assert res["created"] == 0
        assert res["updated"] == 4

    # Toolchains include shell & sandbox_mode without breaking DSA/SQL keys
    tc = shell_client.get("/api/system/toolchains").json()
    assert tc["supported_languages"] == ["python", "c", "rust", "java"]
    assert tc["shell"]["bash"]["available"] is True
    assert tc["shell"]["git"]["available"] is True
    assert tc["shell"]["sandbox_mode"] in ("bubblewrap", "rlimit_fallback")

    # Bash & Git list views
    bash_list = shell_client.get("/api/shell/problems?track=bash&profile_id=1").json()
    assert bash_list["total_count"] == 2
    assert bash_list["targets"] == {"Easy": 50, "Medium": 30, "Hard": 20, "Total": 100}

    git_list = shell_client.get("/api/shell/problems?track=git&profile_id=1").json()
    assert git_list["total_count"] == 2
    assert git_list["targets"]["Total"] == 40

    # Detail includes initial workspace file tree + Git commit graph snapshot
    git_detail = shell_client.get(
        "/api/shell/problems/resolve-feature-merge-conflict?profile_id=1"
    ).json()
    assert git_detail["track"] == "git"
    assert git_detail["initial_workspace"]["git"]["initialized"] is True
    assert "feature/cache" in git_detail["initial_workspace"]["git"]["branches"]
    assert any(f["path"] == "config.env" for f in git_detail["initial_workspace"]["files"])

    # Draft & Notes persistence
    pid = git_detail["id"]
    assert shell_client.put(
        "/api/shell/drafts",
        json={"profile_id": 1, "problem_id": pid, "code": "git status\n"},
    ).status_code == 200
    assert shell_client.put(
        "/api/shell/notes",
        json={"profile_id": 1, "problem_id": pid, "notes_md": "2-parent merge", "is_bookmarked": True},
    ).status_code == 200

    reloaded = shell_client.get(
        "/api/shell/problems/resolve-feature-merge-conflict?profile_id=1"
    ).json()
    assert reloaded["draft_code"] == "git status\n"
    assert reloaded["notes_md"] == "2-parent merge"
    assert reloaded["is_bookmarked"] is True


def test_shell_submit_all_seed_solutions_verdicts_and_heatmap(
    shell_client: TestClient,
) -> None:
    seed = json.loads(SHELL_SEED_PATH.read_text(encoding="utf-8"))

    # Submit all 4 seed reference solutions and verify Accepted + streak/heatmap update
    for prob in seed:
        detail = shell_client.get(
            f"/api/shell/problems/{prob['slug']}?profile_id=1"
        ).json()
        pid = detail["id"]

        # Run does not create a submission
        run_res = shell_client.post(
            "/api/shell/execute/run",
            json={"profile_id": 1, "problem_id": pid, "code": prob["reference_solution"]},
        )
        assert run_res.status_code == 200
        assert run_res.json()["status"] == "Accepted"

        # Submit grades all sample + hidden cases
        sub_res = shell_client.post(
            "/api/shell/execute/submit",
            json={"profile_id": 1, "problem_id": pid, "code": prob["reference_solution"]},
        )
        assert sub_res.status_code == 200
        sub_body = sub_res.json()
        assert sub_body["status"] == "Accepted", f"{prob['slug']}: {sub_body}"
        assert sub_body["passed_cases"] == len(prob["test_cases"])
        assert sub_body["current_streak"] >= 1

    # Verify Constraint Violation via API on Bash #1
    bash1 = shell_client.get("/api/shell/problems/top-error-ips?profile_id=1").json()
    cv_res = shell_client.post(
        "/api/shell/execute/submit",
        json={"profile_id": 1, "problem_id": bash1["id"], "code": "python3 -c 'print(1)'"},
    ).json()
    assert cv_res["status"] == "Constraint Violation"

    # Profile stats reflect Bash & Git solves + shared heatmap activity
    stats = shell_client.get("/api/profiles/1/stats").json()
    assert stats["bash"]["total_solved"] == 2
    assert stats["bash"]["total_target"] == 100
    assert stats["git"]["total_solved"] == 2
    assert stats["git"]["total_target"] == 40
    assert stats["activity"]["total_accepted"] >= 4
    assert stats["activity"]["solved_today"] is True


def test_shell_sandbox_explorer_and_isolation(
    shell_client: TestClient, tmp_path: Path
) -> None:
    host_canary = tmp_path / "outside_sandbox.txt"
    host_canary.write_text("SHOULD_NOT_BE_READ", encoding="utf-8")

    detail = shell_client.get(
        "/api/shell/problems/resolve-feature-merge-conflict?profile_id=1"
    ).json()
    pid = detail["id"]

    # Reset sandbox from Sample Case 1
    reset_res = shell_client.post(
        "/api/shell/sandbox/reset",
        json={"profile_id": 1, "problem_id": pid},
    )
    assert reset_res.status_code == 200
    assert reset_res.json()["git_snapshot"]["initialized"] is True

    # Run ad-hoc git log & ls commands
    ex1 = shell_client.post(
        "/api/shell/sandbox/exec",
        json={"profile_id": 1, "problem_id": pid, "command": "git log --oneline --all"},
    ).json()
    assert ex1["exit_code"] == 0
    assert "Base config" in ex1["stdout"]
    assert ex1["commands_history"] == ["git log --oneline --all"]

    ex2 = shell_client.post(
        "/api/shell/sandbox/exec",
        json={"profile_id": 1, "problem_id": pid, "command": "ls -1"},
    ).json()
    assert ex2["exit_code"] == 0
    assert "config.env" in ex2["stdout"]
    assert len(ex2["commands_history"]) == 2

    # Verify bwrap blocks accessing files outside <case_root>
    tc = shell_client.get("/api/system/toolchains").json()
    if tc["shell"]["sandbox_mode"] == "bubblewrap":
        ex_escape = shell_client.post(
            "/api/shell/sandbox/exec",
            json={"profile_id": 1, "problem_id": pid, "command": f"cat {host_canary}"},
        ).json()
        assert ex_escape["exit_code"] != 0
        assert "SHOULD_NOT_BE_READ" not in ex_escape["stdout"]


def test_full_100_bash_and_40_git_banks_import(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bash_full = Path(__file__).resolve().parent.parent.parent / "data" / "4son_100_bash_problems.json"
    git_full = Path(__file__).resolve().parent.parent.parent / "data" / "4son_40_git_problems.json"
    if not (bash_full.exists() and git_full.exists()):
        pytest.skip("Full Bash/Git bank JSON files not present")

    db_file = tmp_path / "test_full_shell.db"
    monkeypatch.setenv("FOURSON_DB_PATH", str(db_file))
    init_db(
        db_path=db_file,
        seed_if_empty=False,
        seed_sql_if_empty=False,
        seed_sd_if_empty=False,
        seed_shell_if_empty=True,
    )
    with TestClient(app) as tc:
        bash = tc.get("/api/shell/problems?track=bash&profile_id=1").json()
        assert bash["total_count"] == 100
        assert bash["counts"] == {"Total": 100, "Easy": 50, "Medium": 30, "Hard": 20}

        git = tc.get("/api/shell/problems?track=git&profile_id=1").json()
        assert git["total_count"] == 40
        assert git["counts"] == {"Total": 40, "Easy": 15, "Medium": 15, "Hard": 10}
