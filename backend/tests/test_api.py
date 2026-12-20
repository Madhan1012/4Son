"""End-to-end REST API integration tests for 4Son."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.database import init_db
from backend.main import app

SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sample.json"
FULL_BANK_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "4son_200_problems.json"


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "test_4son.db"
    monkeypatch.setenv("FOURSON_DB_PATH", str(db_file))
    init_db(db_path=db_file, seed_if_empty=True, seed_path=SEED_PATH)
    with TestClient(app) as tc:
        yield tc


def test_toolchains_and_profiles(client: TestClient) -> None:
    tc_resp = client.get("/api/system/toolchains")
    assert tc_resp.status_code == 200
    body = tc_resp.json()
    assert body["supported_languages"] == ["python", "c", "rust", "java"]
    for lang in ("python", "c", "rust", "java"):
        assert body["toolchains"][lang]["available"] is True

    profiles = client.get("/api/profiles").json()
    assert len(profiles) == 1
    assert profiles[0]["username"] == "default"

    created = client.post(
        "/api/profiles",
        json={
            "username": "algo_master",
            "display_name": "Algo Master",
            "avatar_color": "#00b8a3",
            "preferred_lang": "rust",
        },
    )
    assert created.status_code == 201
    new_id = created.json()["id"]

    # Duplicate username rejected
    dup = client.post(
        "/api/profiles",
        json={"username": "algo_master", "display_name": "Dup"},
    )
    assert dup.status_code == 409

    patched = client.patch(
        f"/api/profiles/{new_id}",
        json={"display_name": "Rustacean", "preferred_lang": "java"},
    )
    assert patched.status_code == 200
    assert patched.json()["display_name"] == "Rustacean"
    assert patched.json()["preferred_lang"] == "java"


def test_problems_filters_notes_drafts_and_random(client: TestClient) -> None:
    res = client.get("/api/problems?profile_id=1")
    assert res.status_code == 200
    data = res.json()
    assert data["total_count"] == 6
    assert data["counts"] == {"Total": 6, "Easy": 2, "Medium": 2, "Hard": 2}
    assert data["targets"] == {"Easy": 100, "Medium": 75, "Hard": 25, "Total": 200}

    # Filter by difficulty, source, topic, search
    assert client.get("/api/problems?difficulty=Hard").json()["total_count"] == 2
    assert client.get("/api/problems?source=CodeChef").json()["total_count"] == 2
    assert client.get("/api/problems?topic=BST").json()["total_count"] == 1
    assert client.get("/api/problems?search=palindrome").json()["total_count"] == 1

    # Random problem
    rnd = client.get("/api/problems/random?profile_id=1&difficulty=Easy")
    assert rnd.status_code == 200
    assert rnd.json()["difficulty"] == "Easy"

    # Problem detail
    detail = client.get("/api/problems/two-sum?profile_id=1").json()
    assert detail["number"] == 1
    assert len(detail["sample_cases"]) == 2
    assert set(detail["templates"].keys()) == {"python", "c", "rust", "java"}
    assert detail["next_slug"] == "valid-palindrome"

    # Save draft & notes + bookmark
    pid = detail["id"]
    assert client.put(
        "/api/drafts",
        json={"profile_id": 1, "problem_id": pid, "language": "python", "code": "# my draft"},
    ).status_code == 200
    assert client.put(
        "/api/notes",
        json={"profile_id": 1, "problem_id": pid, "notes_md": "## O(n) hash map", "is_bookmarked": True},
    ).status_code == 200

    detail2 = client.get("/api/problems/two-sum?profile_id=1").json()
    assert detail2["drafts"]["python"] == "# my draft"
    assert detail2["notes_md"] == "## O(n) hash map"
    assert detail2["is_bookmarked"] is True

    # Filter bookmarked
    bm = client.get("/api/problems?profile_id=1&bookmarked=true").json()
    assert bm["total_count"] == 1
    assert bm["problems"][0]["slug"] == "two-sum"


def test_execute_run_submit_all_4_languages_verdicts_and_heatmap(client: TestClient) -> None:
    seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    two_sum = next(p for p in seed if p["slug"] == "two-sum")
    palindrome = next(p for p in seed if p["slug"] == "valid-palindrome")

    two_sum_id = client.get("/api/problems/two-sum").json()["id"]
    pal_id = client.get("/api/problems/valid-palindrome").json()["id"]

    # 1. Run endpoint does NOT record a submission
    run_res = client.post(
        "/api/execute/run",
        json={
            "profile_id": 1,
            "problem_id": two_sum_id,
            "language": "python",
            "code": two_sum["templates"]["python"]["reference_solution"],
        },
    )
    assert run_res.status_code == 200
    assert run_res.json()["status"] == "Accepted"
    assert len(client.get("/api/submissions?profile_id=1").json()) == 0

    # Custom test case run
    custom_run = client.post(
        "/api/execute/run",
        json={
            "profile_id": 1,
            "problem_id": two_sum_id,
            "language": "python",
            "code": two_sum["templates"]["python"]["reference_solution"],
            "custom_cases": [{"input_data": "3 10\n1 4 6"}],
        },
    )
    assert custom_run.status_code == 200
    assert custom_run.json()["cases"][0]["actual_output"] == "1 2"

    # 2. Submit Accepted in ALL 4 languages (Python, C, Rust, Java)
    for lang in ("python", "c", "rust", "java"):
        resp = client.post(
            "/api/execute/submit",
            json={
                "profile_id": 1,
                "problem_id": two_sum_id,
                "language": lang,
                "code": two_sum["templates"][lang]["reference_solution"],
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "Accepted", f"{lang} failed: {body}"
        assert body["passed_cases"] == len(two_sum["test_cases"])
        assert body["current_streak"] == 1
        assert body["longest_streak"] == 1

    # Also test driver-mode Accepted in Java
    pal_resp = client.post(
        "/api/execute/submit",
        json={
            "profile_id": 1,
            "problem_id": pal_id,
            "language": "java",
            "code": palindrome["templates"]["java"]["reference_solution"],
        },
    )
    assert pal_resp.status_code == 200
    assert pal_resp.json()["status"] == "Accepted"

    # 3. Verify Wrong Answer, Compilation Error, Time Limit Exceeded
    wa = client.post(
        "/api/execute/submit",
        json={"profile_id": 1, "problem_id": two_sum_id, "language": "python", "code": "print('99 99')"},
    ).json()
    assert wa["status"] == "Wrong Answer"
    assert wa["failed_case"] is not None
    assert wa["failed_case"]["expected"] == "0 1"
    assert wa["failed_case"]["actual"] == "99 99"

    ce = client.post(
        "/api/execute/submit",
        json={"profile_id": 1, "problem_id": two_sum_id, "language": "c", "code": "int main( {"},
    ).json()
    assert ce["status"] == "Compilation Error"
    assert ce["error_output"]

    tle = client.post(
        "/api/execute/submit",
        json={"profile_id": 1, "problem_id": two_sum_id, "language": "python", "code": "while True: pass"},
    ).json()
    assert tle["status"] == "Time Limit Exceeded"

    # 4. Verify stats, solved_languages, daily_activity, streak, and heatmap!
    stats = client.get("/api/profiles/1/stats").json()
    assert stats["difficulty"]["Easy"]["solved"] == 2
    assert stats["difficulty"]["total_solved"] == 2
    assert stats["languages"] == {"python": 1, "c": 1, "rust": 1, "java": 2}
    assert stats["activity"]["current_streak"] == 1
    assert stats["activity"]["longest_streak"] == 1
    assert stats["activity"]["solved_today"] is True
    assert stats["activity"]["total_submissions"] == 8  # 4 + 1 + 3
    assert stats["activity"]["total_accepted"] == 5

    today_iso = date.today().isoformat()
    today_cell = next(d for d in stats["heatmap"] if d["date"] == today_iso)
    assert today_cell["submissions_count"] == 8
    assert today_cell["accepted_count"] == 5
    assert today_cell["unique_solved_count"] == 2
    assert today_cell["level"] >= 3


def test_admin_bulk_import(client: TestClient) -> None:
    seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    resp = client.post("/api/admin/import", json=seed[:2])
    assert resp.status_code == 200
    assert resp.json()["updated"] == 2


def test_full_200_problems_bank(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    if not FULL_BANK_PATH.exists():
        pytest.skip("data/4son_200_problems.json not present")
    db_file = tmp_path / "full_200.db"
    monkeypatch.setenv("FOURSON_DB_PATH", str(db_file))
    init_db(db_path=db_file, seed_if_empty=True)
    with TestClient(app) as tc:
        probs = tc.get("/api/problems?profile_id=1").json()
        assert probs["total_count"] == 200
        assert probs["counts"] == {"Total": 200, "Easy": 100, "Medium": 75, "Hard": 25}

        first_slug = probs["problems"][0]["slug"]
        detail = tc.get(f"/api/problems/{first_slug}?profile_id=1").json()
        assert detail["number"] == 1
        assert set(detail["templates"].keys()) == {"python", "c", "rust", "java"}
        assert len(detail["sample_cases"]) >= 1

