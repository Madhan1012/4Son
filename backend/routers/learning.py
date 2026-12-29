"""FastAPI router for Phase 4 Learning features: Spaced Repetition, Weak Topics, and Timed Mock Tests."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from backend.database import SUPPORTED_LANGUAGES, get_db
from backend.judge import (
    CaseInput,
    SqlCaseInput,
    execute_code,
    execute_sql_query,
)
from backend.learning import (
    ALL_TRACKS,
    build_mock_session_detail,
    build_review_queue,
    build_weak_topics,
    create_mock_session,
    list_mock_sessions,
    rate_srs_card,
    recompute_mock_session_metrics,
    record_srs_submission,
)
from backend.models import CustomTestCase, FailedCaseDetail, Language
from backend.routers.sql import CustomSqlCase, _serialize_case_outcome as _serialize_sql_case
from backend.security import require_sandbox_for_request
from backend.stats import record_submission_activity

router = APIRouter(prefix="/api/learning", tags=["learning"])


def _resolve_profile_id(conn: sqlite3.Connection, profile_id: int | None) -> int:
    if profile_id is not None:
        row = conn.execute(
            "SELECT id FROM profiles WHERE id = ?", (profile_id,)
        ).fetchone()
        if row:
            return int(row["id"])
        raise HTTPException(status_code=404, detail=f"Profile {profile_id} not found")
    first = conn.execute("SELECT id FROM profiles ORDER BY id ASC LIMIT 1").fetchone()
    if not first:
        raise HTTPException(status_code=500, detail="No local profile initialized")
    return int(first["id"])


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------


class SrsRateRequest(BaseModel):
    profile_id: int
    track: Literal["dsa", "sql", "bash", "git", "sd"]
    problem_id: int
    quality: Literal[1, 3, 4, 5]


class SrsSuspendRequest(BaseModel):
    profile_id: int
    track: Literal["dsa", "sql", "bash", "git", "sd"]
    problem_id: int
    suspended: bool


class MockCreateRequest(BaseModel):
    profile_id: int
    title: str | None = Field(default=None, max_length=120)
    dsa_count: int = Field(default=2, ge=0, le=5)
    sql_count: int = Field(default=2, ge=0, le=5)
    duration_min: int = Field(default=60, ge=5, le=180)
    difficulty_mix: Literal["balanced", "easy", "medium", "hard", "any"] = "balanced"
    selection_mode: Literal["smart", "unsolved", "weak_topics", "due_review", "random"] = "smart"
    focus_topics: list[str] | None = None


class MockDraftRequest(BaseModel):
    code: str
    language: Language | None = None
    time_spent_sec: int | None = Field(default=None, ge=0, le=86400)


class MockItemRunRequest(BaseModel):
    code: str
    language: Language | None = None
    custom_cases: list[CustomTestCase] | None = None
    custom_sql_cases: list[CustomSqlCase] | None = None


class MockItemSubmitRequest(BaseModel):
    code: str
    language: Language | None = None
    time_spent_sec: int | None = Field(default=None, ge=0, le=86400)


# ---------------------------------------------------------------------------
# 1. Spaced Repetition Endpoints
# ---------------------------------------------------------------------------


@router.get("/reviews")
def get_review_queue(
    profile_id: int | None = None,
    track: str = Query(default="all"),
    include_suspended: bool = False,
) -> dict[str, Any]:
    if track != "all" and track not in ALL_TRACKS:
        raise HTTPException(status_code=400, detail=f"Invalid track '{track}'")
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        return build_review_queue(
            conn,
            pid,
            track=track,
            include_suspended=include_suspended,
        )


@router.post("/reviews/rate")
def rate_review_card(payload: SrsRateRequest) -> dict[str, Any]:
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        try:
            card = rate_srs_card(
                conn,
                profile_id=payload.profile_id,
                track=payload.track,
                problem_id=payload.problem_id,
                quality=payload.quality,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "ok", "card": card}


@router.post("/reviews/suspend")
def toggle_suspend_review_card(payload: SrsSuspendRequest) -> dict[str, Any]:
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        cur = conn.execute(
            """
            UPDATE srs_cards
            SET suspended = ?
            WHERE profile_id = ? AND track = ? AND problem_id = ?
            """,
            (
                1 if payload.suspended else 0,
                payload.profile_id,
                payload.track,
                payload.problem_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Review card not found")
    return {"status": "ok", "suspended": payload.suspended}


# ---------------------------------------------------------------------------
# 2. Weak-Topics View Endpoint
# ---------------------------------------------------------------------------


@router.get("/weak-topics")
def get_weak_topics(
    profile_id: int | None = None,
    track: str = Query(default="all"),
) -> dict[str, Any]:
    if track != "all" and track not in ALL_TRACKS:
        raise HTTPException(status_code=400, detail=f"Invalid track '{track}'")
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        return build_weak_topics(conn, pid, track=track)


# ---------------------------------------------------------------------------
# 3. Timed Mock Tests (DSA + SQL)
# ---------------------------------------------------------------------------


@router.get("/mocks")
def get_mock_sessions(
    profile_id: int | None = None,
    limit: int = Query(default=25, ge=1, le=100),
) -> dict[str, Any]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        sessions = list_mock_sessions(conn, pid, limit=limit)
        return {"sessions": sessions}


@router.post("/mocks")
def start_mock_session(payload: MockCreateRequest) -> dict[str, Any]:
    if payload.dsa_count + payload.sql_count < 1:
        raise HTTPException(
            status_code=400, detail="Select at least 1 DSA or SQL question."
        )
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        try:
            session_id = create_mock_session(
                conn,
                profile_id=payload.profile_id,
                title=payload.title,
                dsa_count=payload.dsa_count,
                sql_count=payload.sql_count,
                duration_min=payload.duration_min,
                difficulty_mix=payload.difficulty_mix,
                selection_mode=payload.selection_mode,
                focus_topics=payload.focus_topics,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return build_mock_session_detail(conn, session_id)


@router.get("/mocks/{session_id}")
def get_mock_session(session_id: int) -> dict[str, Any]:
    with get_db() as conn:
        try:
            return build_mock_session_detail(conn, session_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Mock session not found") from exc


@router.put("/mocks/{session_id}/items/{item_id}/draft")
def save_mock_item_draft(
    session_id: int, item_id: int, payload: MockDraftRequest
) -> dict[str, Any]:
    with get_db() as conn:
        sess = conn.execute(
            "SELECT status FROM mock_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if not sess:
            raise HTTPException(status_code=404, detail="Mock session not found")
        if str(sess["status"]) != "in_progress":
            return {"saved": False, "status": str(sess["status"])}

        item = conn.execute(
            "SELECT id, track, language, time_spent_sec FROM mock_session_items WHERE id = ? AND session_id = ?",
            (item_id, session_id),
        ).fetchone()
        if not item:
            raise HTTPException(status_code=404, detail="Mock question item not found")

        next_lang = (
            payload.language
            if (str(item["track"]) == "dsa" and payload.language in SUPPORTED_LANGUAGES)
            else item["language"]
        )
        next_time = (
            max(int(item["time_spent_sec"] or 0), int(payload.time_spent_sec))
            if payload.time_spent_sec is not None
            else int(item["time_spent_sec"] or 0)
        )
        conn.execute(
            """
            UPDATE mock_session_items
            SET code = ?, language = ?, time_spent_sec = ?
            WHERE id = ? AND session_id = ?
            """,
            (payload.code, next_lang, next_time, item_id, session_id),
        )
    return {"saved": True}


@router.post("/mocks/{session_id}/items/{item_id}/run")
def run_mock_item(
    session_id: int,
    item_id: int,
    payload: MockItemRunRequest,
    request: Request,
) -> dict[str, Any]:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        sess = conn.execute(
            "SELECT id, profile_id FROM mock_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if not sess:
            raise HTTPException(status_code=404, detail="Mock session not found")

        item = conn.execute(
            "SELECT * FROM mock_session_items WHERE id = ? AND session_id = ?",
            (item_id, session_id),
        ).fetchone()
        if not item:
            raise HTTPException(status_code=404, detail="Mock question item not found")

        track = str(item["track"])
        problem_id = int(item["problem_id"])

        if track == "dsa":
            language = payload.language or str(item["language"] or "python")
            if language not in SUPPORTED_LANGUAGES:
                raise HTTPException(status_code=400, detail=f"Unsupported language '{language}'")
            prob = conn.execute(
                "SELECT id, time_limit_ms, memory_limit_mb FROM problems WHERE id = ?",
                (problem_id,),
            ).fetchone()
            tpl = conn.execute(
                "SELECT driver_code FROM problem_templates WHERE problem_id = ? AND language = ?",
                (problem_id, language),
            ).fetchone()
            driver_code = str(tpl["driver_code"]) if (tpl and tpl["driver_code"]) else None
            time_limit_ms = int(prob["time_limit_ms"])
            memory_limit_mb = int(prob["memory_limit_mb"] or 256)

            if payload.custom_cases:
                dsa_cases = [
                    CaseInput(
                        input_data=c.input_data,
                        expected_output=c.expected_output,
                        is_custom=c.expected_output is None,
                    )
                    for c in payload.custom_cases
                ]
            else:
                sample_rows = conn.execute(
                    """
                    SELECT input_data, expected_output
                    FROM test_cases
                    WHERE problem_id = ? AND is_sample = 1
                    ORDER BY order_index ASC, id ASC
                    """,
                    (problem_id,),
                ).fetchall()
                dsa_cases = [
                    CaseInput(
                        input_data=str(r["input_data"]),
                        expected_output=str(r["expected_output"]),
                        is_custom=False,
                    )
                    for r in sample_rows
                ]
        else:
            prob = conn.execute(
                """
                SELECT id, schema_sql, order_sensitive, query_mode, verify_sql, time_limit_ms
                FROM sql_problems WHERE id = ?
                """,
                (problem_id,),
            ).fetchone()
            schema_sql = str(prob["schema_sql"])
            order_sensitive = bool(prob["order_sensitive"])
            query_mode = str(prob["query_mode"])
            verify_sql = prob["verify_sql"]
            time_limit_ms = int(prob["time_limit_ms"])

            if payload.custom_sql_cases:
                sql_cases = [
                    SqlCaseInput(
                        case_name=c.case_name or f"Case {i + 1}",
                        seed_sql=c.seed_sql,
                        expected_columns=c.expected_columns,
                        expected_rows=c.expected_rows,
                        is_custom=c.expected_columns is None or c.expected_rows is None,
                    )
                    for i, c in enumerate(payload.custom_sql_cases)
                ]
            else:
                sample_rows = conn.execute(
                    """
                    SELECT case_name, seed_sql, expected_columns_json, expected_rows_json
                    FROM sql_test_cases
                    WHERE problem_id = ? AND is_sample = 1
                    ORDER BY order_index ASC, id ASC
                    """,
                    (problem_id,),
                ).fetchall()
                sql_cases = [
                    SqlCaseInput(
                        case_name=str(r["case_name"]) or f"Case {i + 1}",
                        seed_sql=str(r["seed_sql"]),
                        expected_columns=json.loads(r["expected_columns_json"]),
                        expected_rows=json.loads(r["expected_rows_json"]),
                        is_custom=False,
                    )
                    for i, r in enumerate(sample_rows)
                ]

    if track == "dsa":
        if not dsa_cases:
            raise HTTPException(status_code=400, detail="No test cases available to run.")
        summary = execute_code(
            language=language,
            user_code=payload.code,
            cases=dsa_cases,
            driver_code=driver_code,
            time_limit_ms=time_limit_ms,
            stop_on_first_failure=False,
            memory_limit_mb=memory_limit_mb,
            require_sandbox=require_sandbox,
        )
        return {
            "track": "dsa",
            "status": summary.status,
            "runtime_ms": summary.runtime_ms,
            "passed_cases": summary.passed_cases,
            "total_cases": summary.total_cases,
            "compile_error": summary.compile_error,
            "cases": [
                {
                    "case_index": c.case_index,
                    "status": c.status,
                    "runtime_ms": c.runtime_ms,
                    "input_data": c.input_data,
                    "expected_output": c.expected_output,
                    "actual_output": c.actual_output,
                    "stderr": c.stderr,
                    "passed": c.passed,
                    "is_custom": c.is_custom,
                }
                for c in summary.cases
            ],
        }

    if not sql_cases:
        raise HTTPException(status_code=400, detail="No SQL test cases available to run.")
    sql_summary = execute_sql_query(
        schema_sql=schema_sql,
        user_sql=payload.code,
        cases=sql_cases,
        order_sensitive=order_sensitive,
        query_mode=query_mode,
        verify_sql=verify_sql,
        time_limit_ms=time_limit_ms,
        stop_on_first_failure=False,
        require_sandbox=require_sandbox,
    )
    return {
        "track": "sql",
        "status": sql_summary.status,
        "runtime_ms": sql_summary.runtime_ms,
        "passed_cases": sql_summary.passed_cases,
        "total_cases": sql_summary.total_cases,
        "error_output": sql_summary.error_output,
        "cases": [_serialize_sql_case(c) for c in sql_summary.cases],
    }


@router.post("/mocks/{session_id}/items/{item_id}/submit")
def submit_mock_item(
    session_id: int,
    item_id: int,
    payload: MockItemSubmitRequest,
    request: Request,
) -> dict[str, Any]:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        try:
            metrics = recompute_mock_session_metrics(conn, session_id, finalize=False)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Mock session not found") from exc

        if metrics["status"] != "in_progress":
            raise HTTPException(
                status_code=409,
                detail="This mock test has already finished or its time limit expired.",
            )

        sess = conn.execute(
            "SELECT profile_id FROM mock_sessions WHERE id = ?", (session_id,)
        ).fetchone()
        profile_id = int(sess["profile_id"])

        item = conn.execute(
            "SELECT * FROM mock_session_items WHERE id = ? AND session_id = ?",
            (item_id, session_id),
        ).fetchone()
        if not item:
            raise HTTPException(status_code=404, detail="Mock question item not found")

        track = str(item["track"])
        problem_id = int(item["problem_id"])
        prev_best_status = str(item["best_status"])
        prev_passed = int(item["passed_cases"] or 0)
        prev_attempts = int(item["attempts"] or 0)
        prev_time = int(item["time_spent_sec"] or 0)
        prev_solved_at = item["solved_at"]

        if track == "dsa":
            language = payload.language or str(item["language"] or "python")
            if language not in SUPPORTED_LANGUAGES:
                raise HTTPException(status_code=400, detail=f"Unsupported language '{language}'")
            prob = conn.execute(
                "SELECT id, time_limit_ms, memory_limit_mb FROM problems WHERE id = ?",
                (problem_id,),
            ).fetchone()
            tpl = conn.execute(
                "SELECT driver_code FROM problem_templates WHERE problem_id = ? AND language = ?",
                (problem_id, language),
            ).fetchone()
            driver_code = str(tpl["driver_code"]) if (tpl and tpl["driver_code"]) else None
            time_limit_ms = int(prob["time_limit_ms"])
            memory_limit_mb = int(prob["memory_limit_mb"] or 256)
            tc_rows = conn.execute(
                """
                SELECT input_data, expected_output
                FROM test_cases
                WHERE problem_id = ?
                ORDER BY order_index ASC, id ASC
                """,
                (problem_id,),
            ).fetchall()
            dsa_cases = [
                CaseInput(
                    input_data=str(r["input_data"]),
                    expected_output=str(r["expected_output"]),
                    is_custom=False,
                )
                for r in tc_rows
            ]
        else:
            language = None
            prob = conn.execute(
                """
                SELECT id, schema_sql, order_sensitive, query_mode, verify_sql, time_limit_ms
                FROM sql_problems WHERE id = ?
                """,
                (problem_id,),
            ).fetchone()
            schema_sql = str(prob["schema_sql"])
            order_sensitive = bool(prob["order_sensitive"])
            query_mode = str(prob["query_mode"])
            verify_sql = prob["verify_sql"]
            time_limit_ms = int(prob["time_limit_ms"])
            tc_rows = conn.execute(
                """
                SELECT case_name, seed_sql, expected_columns_json, expected_rows_json
                FROM sql_test_cases
                WHERE problem_id = ?
                ORDER BY order_index ASC, id ASC
                """,
                (problem_id,),
            ).fetchall()
            sql_cases = [
                SqlCaseInput(
                    case_name=str(r["case_name"]) or f"Case {i + 1}",
                    seed_sql=str(r["seed_sql"]),
                    expected_columns=json.loads(r["expected_columns_json"]),
                    expected_rows=json.loads(r["expected_rows_json"]),
                    is_custom=False,
                )
                for i, r in enumerate(tc_rows)
            ]

    now_local = datetime.now()
    today_local = now_local.date()
    today_iso = today_local.isoformat()
    submitted_at_str = now_local.strftime("%Y-%m-%d %H:%M:%S")

    if track == "dsa":
        if not dsa_cases:
            raise HTTPException(status_code=400, detail="Problem has no test cases configured.")
        summary = execute_code(
            language=language,
            user_code=payload.code,
            cases=dsa_cases,
            driver_code=driver_code,
            time_limit_ms=time_limit_ms,
            stop_on_first_failure=True,
            memory_limit_mb=memory_limit_mb,
            require_sandbox=require_sandbox,
        )
        verdict = summary.status
        runtime_ms = summary.runtime_ms
        passed_cases = summary.passed_cases
        total_cases = summary.total_cases
        error_output = summary.error_output
        failed_payload: Any = None
        failed_case_json: str | None = None
        if summary.first_failed_case is not None:
            fc = summary.first_failed_case
            fd = FailedCaseDetail(
                case_index=fc.case_index,
                input=fc.input_data,
                expected=fc.expected_output or "",
                actual=fc.actual_output,
                stdout=fc.actual_output,
                stderr=fc.stderr,
            )
            failed_payload = fd.model_dump()
            failed_case_json = json.dumps(failed_payload, ensure_ascii=False)
    else:
        if not sql_cases:
            raise HTTPException(status_code=400, detail="SQL problem has no test cases configured.")
        sql_summary = execute_sql_query(
            schema_sql=schema_sql,
            user_sql=payload.code,
            cases=sql_cases,
            order_sensitive=order_sensitive,
            query_mode=query_mode,
            verify_sql=verify_sql,
            time_limit_ms=time_limit_ms,
            stop_on_first_failure=True,
            require_sandbox=require_sandbox,
        )
        verdict = sql_summary.status
        runtime_ms = sql_summary.runtime_ms
        passed_cases = sql_summary.passed_cases
        total_cases = sql_summary.total_cases
        error_output = sql_summary.error_output
        failed_payload = (
            _serialize_sql_case(sql_summary.first_failed_case)
            if sql_summary.first_failed_case is not None
            else None
        )
        failed_case_json = (
            json.dumps(failed_payload, ensure_ascii=False) if failed_payload else None
        )

    is_accepted = verdict == "Accepted"

    with get_db() as conn:
        if track == "dsa":
            prior_accepted_today = conn.execute(
                """
                SELECT 1 FROM submissions
                WHERE profile_id = ? AND problem_id = ? AND status = 'Accepted'
                  AND substr(submitted_at, 1, 10) = ?
                LIMIT 1
                """,
                (profile_id, problem_id, today_iso),
            ).fetchone()
            cur = conn.execute(
                """
                INSERT INTO submissions (
                    profile_id, problem_id, language, code, status, runtime_ms,
                    passed_cases, total_cases, error_output, failed_case_json, submitted_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    profile_id,
                    problem_id,
                    language,
                    payload.code,
                    verdict,
                    runtime_ms,
                    passed_cases,
                    total_cases,
                    error_output,
                    failed_case_json,
                    submitted_at_str,
                ),
            )
            submission_id = int(cur.lastrowid)
        else:
            prior_accepted_today = conn.execute(
                """
                SELECT 1 FROM sql_submissions
                WHERE profile_id = ? AND problem_id = ? AND status = 'Accepted'
                  AND substr(submitted_at, 1, 10) = ?
                LIMIT 1
                """,
                (profile_id, problem_id, today_iso),
            ).fetchone()
            cur = conn.execute(
                """
                INSERT INTO sql_submissions (
                    profile_id, problem_id, query_sql, status, runtime_ms,
                    passed_cases, total_cases, error_output, failed_case_json, submitted_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    profile_id,
                    problem_id,
                    payload.code,
                    verdict,
                    runtime_ms,
                    passed_cases,
                    total_cases,
                    error_output,
                    failed_case_json,
                    submitted_at_str,
                ),
            )
            submission_id = int(cur.lastrowid)

        current_streak, longest_streak = record_submission_activity(
            conn=conn,
            profile_id=profile_id,
            problem_id=problem_id,
            is_accepted=is_accepted,
            solved_today_already=bool(prior_accepted_today),
            today=today_local,
        )
        record_srs_submission(
            conn,
            profile_id=profile_id,
            track=track,
            problem_id=problem_id,
            verdict=verdict,
            submitted_at=submitted_at_str,
        )

        # Preserve Accepted status if already passed earlier in the mock
        if prev_best_status == "Accepted":
            next_best_status = "Accepted"
            next_passed = max(prev_passed, passed_cases)
            next_solved_at = prev_solved_at
        elif is_accepted:
            next_best_status = "Accepted"
            next_passed = passed_cases
            next_solved_at = submitted_at_str
        else:
            next_best_status = verdict
            next_passed = max(prev_passed, passed_cases)
            next_solved_at = prev_solved_at

        next_time = (
            max(prev_time, int(payload.time_spent_sec))
            if payload.time_spent_sec is not None
            else prev_time
        )

        conn.execute(
            """
            UPDATE mock_session_items
            SET code = ?, language = ?, attempts = ?, best_status = ?,
                passed_cases = ?, total_cases = ?, runtime_ms = ?,
                solved_at = ?, time_spent_sec = ?, submission_id = ?
            WHERE id = ? AND session_id = ?
            """,
            (
                payload.code,
                language,
                prev_attempts + 1,
                next_best_status,
                next_passed,
                total_cases,
                runtime_ms,
                next_solved_at,
                next_time,
                submission_id,
                item_id,
                session_id,
            ),
        )
        updated_metrics = recompute_mock_session_metrics(conn, session_id, finalize=False)

    return {
        "track": track,
        "submission_id": submission_id,
        "status": verdict,
        "runtime_ms": runtime_ms,
        "passed_cases": passed_cases,
        "total_cases": total_cases,
        "error_output": error_output,
        "failed_case": failed_payload,
        "submitted_at": submitted_at_str,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "item_best_status": next_best_status,
        "item_attempts": prev_attempts + 1,
        "session_metrics": updated_metrics,
    }


@router.post("/mocks/{session_id}/finish")
def finish_mock_session(session_id: int) -> dict[str, Any]:
    with get_db() as conn:
        try:
            recompute_mock_session_metrics(conn, session_id, finalize=True)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Mock session not found") from exc
        return build_mock_session_detail(conn, session_id)
