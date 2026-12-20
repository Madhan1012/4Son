"""Integration tests for 4Son's dedicated /api/sql/* REST endpoints."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.database import init_db
from backend.main import app

DSA_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sample.json"
SQL_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sql_sample.json"


@pytest.fixture()
def sql_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "test_sql_4son.db"
    monkeypatch.setenv("FOURSON_DB_PATH", str(db_file))
    init_db(
        db_path=db_file,
        seed_if_empty=True,
        seed_path=DSA_SEED_PATH,
        seed_sql_if_empty=True,
        sql_seed_path=SQL_SEED_PATH,
    )
    with TestClient(app) as tc:
        yield tc


def test_sql_list_filters_random_drafts_and_notes(sql_client: TestClient) -> None:
    tc_resp = sql_client.get("/api/system/toolchains").json()
    assert tc_resp["sqlite"]["available"] is True

    res = sql_client.get("/api/sql/problems?profile_id=1")
    assert res.status_code == 200
    body = res.json()
    assert body["total_count"] == 6
    assert body["total_target"] == 100
    assert body["counts"] == {"Total": 6, "Easy": 2, "Medium": 2, "Hard": 2}

    assert sql_client.get("/api/sql/problems?difficulty=Hard").json()["total_count"] == 2
    assert sql_client.get("/api/sql/problems?topic=Window%20Functions").json()["total_count"] == 4
    assert sql_client.get("/api/sql/problems?search=streak").json()["total_count"] == 1

    rnd = sql_client.get("/api/sql/problems/random?profile_id=1&difficulty=Easy")
    assert rnd.status_code == 200
    assert rnd.json()["difficulty"] == "Easy"

    detail = sql_client.get("/api/sql/problems/combine-two-tables?profile_id=1").json()
    assert detail["number"] == 1
    assert len(detail["schema_meta"]) == 2
    assert len(detail["sample_cases"]) == 2
    assert len(detail["sample_cases"][0]["input_tables"]) == 2
    assert detail["next_slug"] == "loyal-customer-spend"

    pid = detail["id"]
    assert sql_client.put(
        "/api/sql/drafts",
        json={"profile_id": 1, "problem_id": pid, "query_sql": "SELECT 1;"},
    ).status_code == 200
    assert sql_client.put(
        "/api/sql/notes",
        json={"profile_id": 1, "problem_id": pid, "notes_md": "LEFT JOIN keeps unmatched rows", "is_bookmarked": True},
    ).status_code == 200

    detail2 = sql_client.get("/api/sql/problems/combine-two-tables?profile_id=1").json()
    assert detail2["draft_sql"] == "SELECT 1;"
    assert detail2["notes_md"] == "LEFT JOIN keeps unmatched rows"
    assert detail2["is_bookmarked"] is True

    bm = sql_client.get("/api/sql/problems?profile_id=1&bookmarked=true").json()
    assert bm["total_count"] == 1
    assert bm["problems"][0]["slug"] == "combine-two-tables"


def test_sql_run_submit_verdicts_and_shared_streak(sql_client: TestClient) -> None:
    seed = json.loads(SQL_SEED_PATH.read_text(encoding="utf-8"))
    combine = next(p for p in seed if p["slug"] == "combine-two-tables")
    detail = sql_client.get("/api/sql/problems/combine-two-tables?profile_id=1").json()
    pid = detail["id"]

    # 1. Run does NOT record a submission
    run_res = sql_client.post(
        "/api/sql/execute/run",
        json={"profile_id": 1, "problem_id": pid, "query_sql": combine["reference_sql"]},
    )
    assert run_res.status_code == 200
    assert run_res.json()["status"] == "Accepted"
    assert len(sql_client.get("/api/sql/submissions?profile_id=1").json()) == 0

    # Custom case run
    custom_res = sql_client.post(
        "/api/sql/execute/run",
        json={
            "profile_id": 1,
            "problem_id": pid,
            "query_sql": combine["reference_sql"],
            "custom_cases": [
                {
                    "case_name": "Single person",
                    "seed_sql": "INSERT INTO Person VALUES (7, 'Turing', 'Alan');",
                }
            ],
        },
    ).json()
    assert custom_res["cases"][0]["actual_rows"] == [["Alan", "Turing", None, None]]

    # 2. Submit Accepted -> updates SQL submissions, daily_activity, streak, and stats!
    acc = sql_client.post(
        "/api/sql/execute/submit",
        json={"profile_id": 1, "problem_id": pid, "query_sql": combine["reference_sql"]},
    )
    assert acc.status_code == 200
    acc_body = acc.json()
    assert acc_body["status"] == "Accepted"
    assert acc_body["passed_cases"] == len(combine["test_cases"])
    assert acc_body["current_streak"] == 1
    assert acc_body["newly_solved"] is True

    # 3. Submit Wrong Answer & Runtime Error
    wa = sql_client.post(
        "/api/sql/execute/submit",
        json={
            "profile_id": 1,
            "problem_id": pid,
            "query_sql": "SELECT firstName, lastName, city, state FROM Person INNER JOIN Address USING(personId);",
        },
    ).json()
    assert wa["status"] == "Wrong Answer"
    assert wa["failed_case"] is not None
    assert len(wa["failed_case"]["expected_rows"]) == 2
    assert len(wa["failed_case"]["actual_rows"]) == 1

    re_res = sql_client.post(
        "/api/sql/execute/submit",
        json={"profile_id": 1, "problem_id": pid, "query_sql": "SELECT * FROM NonExistentTable;"},
    ).json()
    assert re_res["status"] == "Runtime Error"
    assert "NonExistentTable" in (re_res["error_output"] or "")

    # 4. Verify shared Profile stats include SQL block + heatmap + streak, while DSA remains clean!
    stats = sql_client.get("/api/profiles/1/stats").json()
    assert stats["difficulty"]["total_solved"] == 0  # DSA untouched
    assert stats["sql"]["total_solved"] == 1
    assert stats["sql"]["total_target"] == 100
    assert stats["sql"]["difficulty"]["Easy"]["solved"] == 1
    assert stats["sql"]["total_submissions"] == 3
    assert stats["activity"]["current_streak"] == 1
    assert stats["activity"]["solved_today"] is True

    today_iso = date.today().isoformat()
    today_cell = next(d for d in stats["heatmap"] if d["date"] == today_iso)
    assert today_cell["submissions_count"] == 3
    assert today_cell["accepted_count"] == 1

    # 5. Bulk SQL admin import endpoint
    imp = sql_client.post("/api/sql/admin/import", json=seed[:2])
    assert imp.status_code == 200
    assert imp.json()["updated"] == 2


def test_full_100_sql_problems_bank(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    full_sql = Path(__file__).resolve().parent.parent.parent / "data" / "4son_100_sql_problems.json"
    if not full_sql.exists():
        pytest.skip("data/4son_100_sql_problems.json not present")
    db_file = tmp_path / "full_100_sql.db"
    monkeypatch.setenv("FOURSON_DB_PATH", str(db_file))
    init_db(db_path=db_file, seed_if_empty=False, seed_sql_if_empty=True)
    with TestClient(app) as tc:
        res = tc.get("/api/sql/problems?profile_id=1").json()
        assert res["total_count"] == 100
        assert res["counts"] == {"Total": 100, "Easy": 50, "Medium": 30, "Hard": 20}
        assert tc.get("/api/sql/problems?source=DataLemur").json()["total_count"] == 24
        assert tc.get("/api/sql/problems?source=8%20Week%20SQL%20Challenge").json()["total_count"] == 16

