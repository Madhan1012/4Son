"""Phase 4 tests: Spaced repetition, weak-topics analytics, and timed DSA+SQL mock tests."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

from backend.database import get_db, init_db
from backend.learning import apply_sm2_step
from backend.main import app

DSA_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sample.json"
SQL_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sql_sample.json"
SD_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "4son_system_design_20.json"
SHELL_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_shell_sample.json"

LOCAL_HEADERS = {"Host": "127.0.0.1:6000", "Origin": "http://127.0.0.1:6000"}


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    db_file = tmp_path / "learning_test_4son.db"
    monkeypatch.setenv("FOURSON_DB_PATH", str(db_file))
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


# ---------------------------------------------------------------------------
# 1. Spaced Repetition (SM-2 math, history backfill, live submits, manual rating)
# ---------------------------------------------------------------------------


def test_sm2_step_intervals_and_lapses() -> None:
    d0 = date(2026, 6, 1)

    # First clean solve (Good) -> 2 days
    reps, ivl, ef, lapses, due = apply_sm2_step(
        repetitions=0, interval_days=1, ease_factor=2.5, lapses=0, quality=4, review_date=d0
    )
    assert (reps, ivl, lapses, due) == (1, 2, 0, "2026-06-03")

    # Second clean solve -> 6 days
    reps, ivl, ef, lapses, due = apply_sm2_step(
        repetitions=reps, interval_days=ivl, ease_factor=ef, lapses=lapses, quality=4, review_date=date(2026, 6, 3)
    )
    assert (reps, ivl, lapses, due) == (2, 6, 0, "2026-06-09")

    # Third solve rated Easy -> larger jump & ease increase
    reps, ivl, ef_easy, lapses, due = apply_sm2_step(
        repetitions=reps, interval_days=ivl, ease_factor=ef, lapses=lapses, quality=5, review_date=date(2026, 6, 9)
    )
    assert reps == 3
    assert ivl > 12
    assert ef_easy > ef

    # Lapse (Again) resets repetitions & lowers ease (clamped at 1.3)
    reps, ivl, ef_low, lapses, due = apply_sm2_step(
        repetitions=reps,
        interval_days=ivl,
        ease_factor=1.4,
        lapses=0,
        quality=1,
        review_date=date(2026, 6, 20),
        immediate_on_fail=True,
    )
    assert (reps, ivl, ef_low, lapses, due) == (0, 1, 1.3, 1, "2026-06-20")


def test_srs_backfill_from_history_manual_rating_and_suspend(client: TestClient) -> None:
    today = date.today()
    five_days_ago = (today - timedelta(days=5)).isoformat()
    yesterday = (today - timedelta(days=1)).isoformat()

    with get_db() as conn:
        dsa_probs = conn.execute("SELECT id, slug FROM problems ORDER BY number ASC LIMIT 2").fetchall()
        sql_prob = conn.execute("SELECT id, slug FROM sql_problems ORDER BY number ASC LIMIT 1").fetchone()
        dsa_id_1, dsa_id_2 = int(dsa_probs[0]["id"]), int(dsa_probs[1]["id"])
        sql_id_1 = int(sql_prob["id"])

        # Problem 1 (DSA): solved cleanly 5 days ago -> 2d interval -> 3 days overdue today!
        conn.execute(
            """
            INSERT INTO submissions (profile_id, problem_id, language, code, status, runtime_ms, passed_cases, total_cases, submitted_at)
            VALUES (1, ?, 'python', 'ok', 'Accepted', 10, 5, 5, ?)
            """,
            (dsa_id_1, f"{five_days_ago} 10:00:00"),
        )
        # Problem 2 (DSA): failed yesterday with no accept -> due & unresolved failure first!
        conn.execute(
            """
            INSERT INTO submissions (profile_id, problem_id, language, code, status, runtime_ms, passed_cases, total_cases, submitted_at)
            VALUES (1, ?, 'python', 'bad', 'Wrong Answer', 12, 1, 5, ?)
            """,
            (dsa_id_2, f"{yesterday} 11:00:00"),
        )
        # Problem 3 (SQL): solved cleanly today -> interval 2d -> upcoming, not due today
        conn.execute(
            """
            INSERT INTO sql_submissions (profile_id, problem_id, query_sql, status, runtime_ms, passed_cases, total_cases, submitted_at)
            VALUES (1, ?, 'SELECT 1', 'Accepted', 3, 2, 2, ?)
            """,
            (sql_id_1, f"{today.isoformat()} 09:00:00"),
        )

    res = client.get("/api/learning/reviews?profile_id=1", headers=LOCAL_HEADERS)
    assert res.status_code == 200
    body = res.json()
    assert body["summary"]["total_tracked"] == 3
    assert body["summary"]["due_now"] == 2
    assert len(body["due_cards"]) == 2
    assert len(body["upcoming_cards"]) == 1

    # Unresolved failed problem must be prioritized first in due_cards
    assert body["due_cards"][0]["problem_id"] == dsa_id_2
    assert body["due_cards"][0]["last_verdict"] == "Wrong Answer"
    assert body["due_cards"][1]["problem_id"] == dsa_id_1
    assert body["due_cards"][1]["days_overdue"] == 3

    # Manual Good rating on dsa_id_1 reschedules it out of today's due queue
    rate_res = client.post(
        "/api/learning/reviews/rate",
        json={"profile_id": 1, "track": "dsa", "problem_id": dsa_id_1, "quality": 4},
        headers=LOCAL_HEADERS,
    )
    assert rate_res.status_code == 200
    assert rate_res.json()["card"]["interval_days"] == 6
    assert rate_res.json()["card"]["due_date"] == (today + timedelta(days=6)).isoformat()

    after_rate = client.get("/api/learning/reviews?profile_id=1", headers=LOCAL_HEADERS).json()
    assert after_rate["summary"]["due_now"] == 1

    # Suspending hides card from due queue
    susp_res = client.post(
        "/api/learning/reviews/suspend",
        json={"profile_id": 1, "track": "dsa", "problem_id": dsa_id_2, "suspended": True},
        headers=LOCAL_HEADERS,
    )
    assert susp_res.status_code == 200
    after_susp = client.get("/api/learning/reviews?profile_id=1", headers=LOCAL_HEADERS).json()
    assert after_susp["summary"]["due_now"] == 0


def test_live_submission_updates_srs_same_day_upgrade(client: TestClient) -> None:
    # Find two-sum and its reference solution
    with get_db() as conn:
        prob = conn.execute("SELECT id FROM problems WHERE slug = 'two-sum'").fetchone()
        prob_id = int(prob["id"])
        ref = conn.execute(
            "SELECT reference_solution FROM problem_templates WHERE problem_id = ? AND language = 'python'",
            (prob_id,),
        ).fetchone()
        ref_code = str(ref["reference_solution"])

    # 1. Fail first -> appears immediately in due queue
    fail_res = client.post(
        "/api/execute/submit",
        json={"profile_id": 1, "problem_id": prob_id, "language": "python", "code": "print('wrong')"},
        headers=LOCAL_HEADERS,
    )
    assert fail_res.status_code == 200
    assert fail_res.json()["status"] == "Wrong Answer"

    q1 = client.get("/api/learning/reviews?profile_id=1&track=dsa", headers=LOCAL_HEADERS).json()
    assert q1["summary"]["due_now"] == 1
    assert q1["due_cards"][0]["problem_id"] == prob_id

    # 2. Submit working solution same day -> upgrades to Hard (1d interval, due tomorrow)
    ok_res = client.post(
        "/api/execute/submit",
        json={"profile_id": 1, "problem_id": prob_id, "language": "python", "code": ref_code},
        headers=LOCAL_HEADERS,
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["status"] == "Accepted"

    q2 = client.get("/api/learning/reviews?profile_id=1&track=dsa", headers=LOCAL_HEADERS).json()
    assert q2["summary"]["due_now"] == 0
    assert len(q2["upcoming_cards"]) == 1
    assert q2["upcoming_cards"][0]["interval_days"] == 1
    assert q2["upcoming_cards"][0]["repetitions"] == 1

    # 3. Second Accepted same day should NOT artificially bump repetitions to 2
    ok_res2 = client.post(
        "/api/execute/submit",
        json={"profile_id": 1, "problem_id": prob_id, "language": "python", "code": ref_code},
        headers=LOCAL_HEADERS,
    )
    assert ok_res2.status_code == 200
    q3 = client.get("/api/learning/reviews?profile_id=1&track=dsa", headers=LOCAL_HEADERS).json()
    assert q3["upcoming_cards"][0]["repetitions"] == 1


# ---------------------------------------------------------------------------
# 2. Weak-Topics View
# ---------------------------------------------------------------------------


def test_weak_topics_ranks_failures_rusty_and_strong(client: TestClient) -> None:
    today = date.today()
    week_ago = (today - timedelta(days=7)).isoformat()

    with get_db() as conn:
        probs = conn.execute("SELECT id, slug FROM problems ORDER BY number ASC LIMIT 3").fetchall()
        p_fail, p_rusty, p_strong = int(probs[0]["id"]), int(probs[1]["id"]), int(probs[2]["id"])

        # p_fail: 2 failed attempts, 0 accepted -> its topics should be "Needs Work"
        for i in range(2):
            conn.execute(
                """
                INSERT INTO submissions (profile_id, problem_id, language, code, status, passed_cases, total_cases, submitted_at)
                VALUES (1, ?, 'python', 'x', 'Wrong Answer', 0, 5, ?)
                """,
                (p_fail, f"{today.isoformat()} 10:0{i}:00"),
            )
        # p_rusty: solved cleanly 7 days ago -> overdue SRS -> "Rusty" (unless sharing a failed topic)
        conn.execute(
            """
            INSERT INTO submissions (profile_id, problem_id, language, code, status, passed_cases, total_cases, submitted_at)
            VALUES (1, ?, 'python', 'ok', 'Accepted', 5, 5, ?)
            """,
            (p_rusty, f"{week_ago} 10:00:00"),
        )
        # p_strong: solved cleanly today
        conn.execute(
            """
            INSERT INTO submissions (profile_id, problem_id, language, code, status, passed_cases, total_cases, submitted_at)
            VALUES (1, ?, 'python', 'ok', 'Accepted', 5, 5, ?)
            """,
            (p_strong, f"{today.isoformat()} 12:00:00"),
        )

    res = client.get("/api/learning/weak-topics?profile_id=1&track=dsa", headers=LOCAL_HEADERS)
    assert res.status_code == 200
    data = res.json()
    assert data["summary"]["needs_work_count"] >= 1
    assert data["topics"][0]["status"] == "Needs Work"
    assert data["topics"][0]["failed_only_problems"] >= 1
    # Top recommended problem for the weakest topic should be the unresolved failed problem
    recs = data["topics"][0]["recommended_problems"]
    assert len(recs) >= 1
    assert recs[0]["problem_id"] == p_fail
    assert recs[0]["reason"] == "Unresolved failure"

    # Also works across all tracks (DSA + SQL + Bash + Git + SD)
    all_res = client.get("/api/learning/weak-topics?profile_id=1&track=all", headers=LOCAL_HEADERS)
    assert all_res.status_code == 200
    tracks_seen = {t["track"] for t in all_res.json()["topics"]}
    assert {"dsa", "sql"}.issubset(tracks_seen)


# ---------------------------------------------------------------------------
# 3. Timed Mock Tests Mixing DSA & SQL
# ---------------------------------------------------------------------------


def test_timed_mixed_dsa_sql_mock_full_lifecycle(client: TestClient) -> None:
    # 1. Start a mixed mock (1 DSA + 1 SQL, 30 min)
    create_res = client.post(
        "/api/learning/mocks",
        json={
            "profile_id": 1,
            "dsa_count": 1,
            "sql_count": 1,
            "duration_min": 30,
            "difficulty_mix": "balanced",
            "selection_mode": "smart",
        },
        headers=LOCAL_HEADERS,
    )
    assert create_res.status_code == 200
    session = create_res.json()
    sid = session["id"]
    assert session["status"] == "in_progress"
    assert session["total_questions"] == 2
    assert session["remaining_sec"] > 0
    assert [it["track"] for it in session["items"]] == ["dsa", "sql"]

    dsa_item = session["items"][0]
    sql_item = session["items"][1]

    # Fetch reference solutions from DB for deterministic verification
    with get_db() as conn:
        dsa_ref = str(
            conn.execute(
                "SELECT reference_solution FROM problem_templates WHERE problem_id = ? AND language = 'python'",
                (dsa_item["problem_id"],),
            ).fetchone()["reference_solution"]
        )
        sql_ref = str(
            conn.execute(
                "SELECT reference_sql FROM sql_problems WHERE id = ?",
                (sql_item["problem_id"],),
            ).fetchone()["reference_sql"]
        )

    # 2. Save draft on DSA item
    draft_res = client.put(
        f"/api/learning/mocks/{sid}/items/{dsa_item['id']}/draft",
        json={"code": dsa_ref, "language": "python", "time_spent_sec": 45},
        headers=LOCAL_HEADERS,
    )
    assert draft_res.status_code == 200
    assert draft_res.json()["saved"] is True

    # 3. Run sample cases for both DSA and SQL items
    dsa_run = client.post(
        f"/api/learning/mocks/{sid}/items/{dsa_item['id']}/run",
        json={"code": dsa_ref, "language": "python"},
        headers=LOCAL_HEADERS,
    )
    assert dsa_run.status_code == 200
    assert dsa_run.json()["status"] == "Accepted"

    sql_run = client.post(
        f"/api/learning/mocks/{sid}/items/{sql_item['id']}/run",
        json={"code": sql_ref},
        headers=LOCAL_HEADERS,
    )
    assert sql_run.status_code == 200
    assert sql_run.json()["status"] == "Accepted"

    # 4. Submit a failing DSA attempt first, then Accepted
    dsa_fail = client.post(
        f"/api/learning/mocks/{sid}/items/{dsa_item['id']}/submit",
        json={"code": "print('nope')", "language": "python", "time_spent_sec": 60},
        headers=LOCAL_HEADERS,
    )
    assert dsa_fail.status_code == 200
    assert dsa_fail.json()["status"] == "Wrong Answer"
    assert dsa_fail.json()["item_attempts"] == 1

    dsa_pass = client.post(
        f"/api/learning/mocks/{sid}/items/{dsa_item['id']}/submit",
        json={"code": dsa_ref, "language": "python", "time_spent_sec": 95},
        headers=LOCAL_HEADERS,
    )
    assert dsa_pass.status_code == 200
    assert dsa_pass.json()["status"] == "Accepted"
    assert dsa_pass.json()["item_attempts"] == 2
    assert dsa_pass.json()["session_metrics"]["solved_count"] == 1

    # 5. Submit passing SQL item
    sql_pass = client.post(
        f"/api/learning/mocks/{sid}/items/{sql_item['id']}/submit",
        json={"code": sql_ref, "time_spent_sec": 80},
        headers=LOCAL_HEADERS,
    )
    assert sql_pass.status_code == 200
    assert sql_pass.json()["status"] == "Accepted"
    assert sql_pass.json()["session_metrics"]["solved_count"] == 2

    # 6. Finish mock -> full Result Summary
    fin = client.post(f"/api/learning/mocks/{sid}/finish", headers=LOCAL_HEADERS)
    assert fin.status_code == 200
    finished = fin.json()
    assert finished["status"] == "completed"
    assert finished["solved_count"] == 2
    assert finished["score_pct"] == 100.0
    assert finished["summary"]["by_track"]["dsa"]["solved"] == 1
    assert finished["summary"]["by_track"]["sql"]["solved"] == 1
    assert finished["summary"]["total_attempts"] == 3
    assert finished["summary"]["case_pass_rate"] == 100.0

    # 7. Late submit after completion is rejected with 409
    late = client.post(
        f"/api/learning/mocks/{sid}/items/{sql_item['id']}/submit",
        json={"code": sql_ref},
        headers=LOCAL_HEADERS,
    )
    assert late.status_code == 409

    # 8. History list shows completed mock
    hist = client.get("/api/learning/mocks?profile_id=1", headers=LOCAL_HEADERS)
    assert hist.status_code == 200
    assert len(hist.json()["sessions"]) == 1
    assert hist.json()["sessions"][0]["status"] == "completed"
    assert hist.json()["sessions"][0]["dsa_solved"] == 1
    assert hist.json()["sessions"][0]["sql_solved"] == 1


def test_mock_auto_expires_and_enforces_remote_sandbox(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    create_res = client.post(
        "/api/learning/mocks",
        json={"profile_id": 1, "dsa_count": 1, "sql_count": 1, "duration_min": 10},
        headers=LOCAL_HEADERS,
    )
    assert create_res.status_code == 200
    sess = create_res.json()
    sid = sess["id"]
    dsa_item = sess["items"][0]
    sql_item = sess["items"][1]

    # Remote execution over Tailscale MUST refuse with 503 if bwrap is unavailable
    monkeypatch.setenv("FOURSON_ALLOWED_TAILSCALE_LOGIN", "madhan@example.com")
    monkeypatch.setenv("FOURSON_TAILSCALE_HOST", "zenbook.tail123.ts.net")
    monkeypatch.setattr("backend.judge.runner.is_bwrap_available", lambda refresh=False: False)
    monkeypatch.setattr("backend.judge.sql_runner.is_bwrap_available", lambda refresh=False: False)

    ts_headers = {
        "Host": "127.0.0.1:6000",
        "X-Forwarded-For": "100.64.0.10",
        "X-Forwarded-Proto": "https",
        "X-Forwarded-Host": "zenbook.tail123.ts.net",
        "Tailscale-User-Login": "madhan@example.com",
        "Origin": "https://zenbook.tail123.ts.net",
    }
    assert (
        client.post(
            f"/api/learning/mocks/{sid}/items/{dsa_item['id']}/run",
            json={"code": "print(1)", "language": "python"},
            headers=ts_headers,
        ).status_code
        == 503
    )
    assert (
        client.post(
            f"/api/learning/mocks/{sid}/items/{sql_item['id']}/run",
            json={"code": "SELECT 1"},
            headers=ts_headers,
        ).status_code
        == 503
    )

    # Backdate started_at past duration -> auto-finalizes and rejects submit with 409
    old_start = (datetime.now() - timedelta(minutes=20)).strftime("%Y-%m-%d %H:%M:%S")
    with get_db() as conn:
        conn.execute("UPDATE mock_sessions SET started_at = ? WHERE id = ?", (old_start, sid))

    detail = client.get(f"/api/learning/mocks/{sid}", headers=LOCAL_HEADERS).json()
    assert detail["status"] == "completed"
    assert detail["remaining_sec"] == 0
    assert (
        client.post(
            f"/api/learning/mocks/{sid}/items/{dsa_item['id']}/submit",
            json={"code": "print(1)", "language": "python"},
            headers=LOCAL_HEADERS,
        ).status_code
        == 409
    )
