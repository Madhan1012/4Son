"""Dedicated FastAPI router for 4Son's case-based local SQL section (/api/sql/*)."""

from __future__ import annotations

import json
import random
import sqlite3
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Body, HTTPException, Query, Request
from pydantic import BaseModel, Field

from backend.database import get_db
from backend.judge.sql_runner import (
    SqlCaseInput,
    execute_sql_query,
    preview_case_tables,
)
from backend.scripts.import_sql_problems import import_sql_problems_list
from backend.learning import record_srs_submission
from backend.security import require_sandbox_for_request
from backend.stats import record_submission_activity

SQL_TARGET_CAPACITY = 100

router = APIRouter(prefix="/api/sql", tags=["sql"])

SqlDifficulty = Literal["Easy", "Medium", "Hard"]
SqlQueryMode = Literal["select", "dml"]
SqlVerdict = Literal["Accepted", "Wrong Answer", "Time Limit Exceeded", "Runtime Error"]


class CustomSqlCase(BaseModel):
    case_name: str = "Custom Case"
    seed_sql: str
    expected_columns: list[str] | None = None
    expected_rows: list[list[Any]] | None = None


class SqlRunRequest(BaseModel):
    profile_id: int
    problem_id: int
    query_sql: str
    custom_cases: list[CustomSqlCase] | None = None


class SqlSubmitRequest(BaseModel):
    profile_id: int
    problem_id: int
    query_sql: str


class SqlDraftRequest(BaseModel):
    profile_id: int
    problem_id: int
    query_sql: str


class SqlNotesRequest(BaseModel):
    profile_id: int
    problem_id: int
    notes_md: str | None = None
    is_bookmarked: bool | None = None


class SqlImportTestCaseIn(BaseModel):
    case_name: str = ""
    seed_sql: str
    expected_columns: list[str] | None = None
    expected_rows: list[list[Any]] | None = None
    is_sample: bool = False


class SqlImportProblemIn(BaseModel):
    number: int
    slug: str
    title: str
    difficulty: SqlDifficulty
    source: str = Field(default="LeetCode", min_length=1, max_length=60)
    source_url: str | None = None
    topics: list[str] = Field(default_factory=list)
    description_md: str
    schema_sql: str
    schema_meta: list[dict[str, Any]] | None = None
    examples: list[dict[str, Any]] = Field(default_factory=list)
    hints: list[str] = Field(default_factory=list)
    starter_sql: str | None = None
    reference_sql: str | None = None
    order_sensitive: bool = False
    query_mode: SqlQueryMode = "select"
    verify_sql: str | None = None
    time_limit_ms: int = 2000
    test_cases: list[SqlImportTestCaseIn]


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


def _load_sql_status_maps(
    conn: sqlite3.Connection, profile_id: int
) -> tuple[set[int], set[int], set[int]]:
    solved = {
        int(r["problem_id"])
        for r in conn.execute(
            "SELECT DISTINCT problem_id FROM sql_submissions WHERE profile_id = ? AND status = 'Accepted'",
            (profile_id,),
        ).fetchall()
    }
    attempted = {
        int(r["problem_id"])
        for r in conn.execute(
            "SELECT DISTINCT problem_id FROM sql_submissions WHERE profile_id = ?",
            (profile_id,),
        ).fetchall()
    }
    bookmarked = {
        int(r["problem_id"])
        for r in conn.execute(
            "SELECT problem_id FROM sql_notes WHERE profile_id = ? AND is_bookmarked = 1",
            (profile_id,),
        ).fetchall()
    }
    return solved, attempted, bookmarked


def _serialize_case_outcome(c: Any) -> dict[str, Any]:
    return {
        "case_index": c.case_index,
        "case_name": c.case_name,
        "status": c.status,
        "runtime_ms": c.runtime_ms,
        "seed_sql": c.seed_sql,
        "input_tables": [
            {
                "table": t.table,
                "columns": t.columns,
                "rows": t.rows,
                "truncated": t.truncated,
            }
            for t in c.input_tables
        ],
        "expected_columns": c.expected_columns,
        "expected_rows": c.expected_rows,
        "actual_columns": c.actual_columns,
        "actual_rows": c.actual_rows,
        "error": c.error,
        "passed": c.passed,
        "is_custom": c.is_custom,
        "truncated": c.truncated,
    }


@router.get("/problems")
def list_sql_problems(
    difficulty: str | None = None,
    source: str | None = None,
    topic: str | None = None,
    status: str | None = None,
    search: str | None = None,
    profile_id: int | None = None,
    bookmarked: bool | None = None,
) -> dict[str, Any]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        solved_set, attempted_set, bookmarked_set = _load_sql_status_maps(conn, pid)

        prob_rows = conn.execute(
            """
            SELECT id, number, slug, title, difficulty, source, source_url, order_sensitive, query_mode
            FROM sql_problems
            ORDER BY number ASC
            """
        ).fetchall()

        topic_links = conn.execute(
            """
            SELECT pt.problem_id, t.name
            FROM sql_problem_topics pt
            JOIN sql_topics t ON t.id = pt.topic_id
            ORDER BY t.name ASC
            """
        ).fetchall()

        topics_by_prob: dict[int, list[str]] = {}
        topic_counts: dict[str, dict[str, int]] = {}
        for r in topic_links:
            prob_id = int(r["problem_id"])
            tname = str(r["name"])
            topics_by_prob.setdefault(prob_id, []).append(tname)
            entry = topic_counts.setdefault(tname, {"count": 0, "solved": 0})
            entry["count"] += 1
            if prob_id in solved_set:
                entry["solved"] += 1

        counts = {"Total": 0, "Easy": 0, "Medium": 0, "Hard": 0}
        solved_counts = {"Total": 0, "Easy": 0, "Medium": 0, "Hard": 0}
        filtered: list[dict[str, Any]] = []
        search_lower = search.strip().lower() if search else None

        for row in prob_rows:
            prob_id = int(row["id"])
            diff = str(row["difficulty"])
            src = str(row["source"])
            p_topics = topics_by_prob.get(prob_id, [])
            if prob_id in solved_set:
                p_status = "Solved"
            elif prob_id in attempted_set:
                p_status = "Attempted"
            else:
                p_status = "Todo"
            is_bm = prob_id in bookmarked_set

            counts["Total"] += 1
            counts[diff] = counts.get(diff, 0) + 1
            if p_status == "Solved":
                solved_counts["Total"] += 1
                solved_counts[diff] = solved_counts.get(diff, 0) + 1

            if difficulty and diff.lower() != difficulty.lower():
                continue
            if source and src.lower() != source.lower():
                continue
            if topic and topic not in p_topics:
                continue
            if status and p_status.lower() != status.lower():
                continue
            if bookmarked is True and not is_bm:
                continue
            if bookmarked is False and is_bm:
                continue
            if search_lower:
                haystack = f"{row['number']} {row['title']} {row['slug']} {' '.join(p_topics)}".lower()
                if search_lower not in haystack:
                    continue

            filtered.append(
                {
                    "id": prob_id,
                    "number": int(row["number"]),
                    "slug": str(row["slug"]),
                    "title": str(row["title"]),
                    "difficulty": diff,
                    "source": src,
                    "source_url": row["source_url"],
                    "topics": p_topics,
                    "status": p_status,
                    "is_bookmarked": is_bm,
                    "order_sensitive": bool(row["order_sensitive"]),
                    "query_mode": str(row["query_mode"]),
                }
            )

        topic_summary = [
            {"name": name, "count": info["count"], "solved": info["solved"]}
            for name, info in sorted(
                topic_counts.items(), key=lambda kv: (-kv[1]["count"], kv[0])
            )
        ]

        return {
            "problems": filtered,
            "total_count": len(filtered),
            "counts": counts,
            "solved_counts": solved_counts,
            "total_target": SQL_TARGET_CAPACITY,
            "topics": topic_summary,
        }


@router.get("/problems/random")
def get_random_sql_problem(
    profile_id: int | None = None,
    difficulty: str | None = None,
    source: str | None = None,
    topic: str | None = None,
    prefer_unsolved: bool = True,
) -> dict[str, Any]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        solved_set, _, _ = _load_sql_status_maps(conn, pid)

        clauses: list[str] = []
        params: list[Any] = []
        if difficulty:
            clauses.append("p.difficulty = ?")
            params.append(difficulty)
        if source:
            clauses.append("p.source = ?")
            params.append(source)
        if topic:
            clauses.append(
                """
                EXISTS (
                    SELECT 1 FROM sql_problem_topics pt
                    JOIN sql_topics t ON t.id = pt.topic_id
                    WHERE pt.problem_id = p.id AND t.name = ?
                )
                """
            )
            params.append(topic)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = conn.execute(
            f"SELECT p.id, p.number, p.slug, p.title, p.difficulty, p.source FROM sql_problems p {where_sql}",
            params,
        ).fetchall()

        if not rows:
            raise HTTPException(
                status_code=404, detail="No SQL problems match the selected filters."
            )

        candidates = list(rows)
        if prefer_unsolved:
            unsolved = [r for r in candidates if int(r["id"]) not in solved_set]
            if unsolved:
                candidates = unsolved

        chosen = random.choice(candidates)
        return {
            "id": int(chosen["id"]),
            "number": int(chosen["number"]),
            "slug": str(chosen["slug"]),
            "title": str(chosen["title"]),
            "difficulty": str(chosen["difficulty"]),
            "source": str(chosen["source"]),
        }


@router.get("/problems/{slug}")
def get_sql_problem_detail(
    slug: str,
    profile_id: int | None = None,
) -> dict[str, Any]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        row = conn.execute(
            "SELECT * FROM sql_problems WHERE slug = ?", (slug,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"SQL problem '{slug}' not found")

        prob_id = int(row["id"])
        prob_num = int(row["number"])
        schema_sql = str(row["schema_sql"])

        topics = [
            str(r["name"])
            for r in conn.execute(
                """
                SELECT t.name
                FROM sql_problem_topics pt
                JOIN sql_topics t ON t.id = pt.topic_id
                WHERE pt.problem_id = ?
                ORDER BY t.name ASC
                """,
                (prob_id,),
            ).fetchall()
        ]

        sample_rows = conn.execute(
            """
            SELECT id, case_name, seed_sql, expected_columns_json, expected_rows_json, is_sample, order_index
            FROM sql_test_cases
            WHERE problem_id = ? AND is_sample = 1
            ORDER BY order_index ASC, id ASC
            """,
            (prob_id,),
        ).fetchall()

        sample_cases = [
            {
                "id": int(r["id"]),
                "case_name": str(r["case_name"]) or f"Case {idx + 1}",
                "seed_sql": str(r["seed_sql"]),
                "input_tables": preview_case_tables(schema_sql, str(r["seed_sql"])),
                "expected_columns": json.loads(r["expected_columns_json"]),
                "expected_rows": json.loads(r["expected_rows_json"]),
                "is_sample": True,
                "order_index": int(r["order_index"]),
            }
            for idx, r in enumerate(sample_rows)
        ]

        total_cases = int(
            conn.execute(
                "SELECT COUNT(*) FROM sql_test_cases WHERE problem_id = ?", (prob_id,)
            ).fetchone()[0]
        )

        draft_row = conn.execute(
            "SELECT query_sql FROM sql_drafts WHERE profile_id = ? AND problem_id = ?",
            (pid, prob_id),
        ).fetchone()
        draft_sql = str(draft_row["query_sql"]) if draft_row else None

        note_row = conn.execute(
            "SELECT notes_md, is_bookmarked FROM sql_notes WHERE profile_id = ? AND problem_id = ?",
            (pid, prob_id),
        ).fetchone()
        notes_md = str(note_row["notes_md"]) if note_row else ""
        is_bookmarked = bool(note_row["is_bookmarked"]) if note_row else False

        solved_set, attempted_set, _ = _load_sql_status_maps(conn, pid)
        if prob_id in solved_set:
            p_status = "Solved"
        elif prob_id in attempted_set:
            p_status = "Attempted"
        else:
            p_status = "Todo"

        prev_row = conn.execute(
            "SELECT slug FROM sql_problems WHERE number < ? ORDER BY number DESC LIMIT 1",
            (prob_num,),
        ).fetchone()
        next_row = conn.execute(
            "SELECT slug FROM sql_problems WHERE number > ? ORDER BY number ASC LIMIT 1",
            (prob_num,),
        ).fetchone()

        return {
            "id": prob_id,
            "number": prob_num,
            "slug": str(row["slug"]),
            "title": str(row["title"]),
            "difficulty": str(row["difficulty"]),
            "source": str(row["source"]),
            "source_url": row["source_url"],
            "description_md": str(row["description_md"]),
            "schema_sql": schema_sql,
            "schema_meta": json.loads(row["schema_meta_json"] or "[]"),
            "examples": json.loads(row["examples_json"] or "[]"),
            "hints": json.loads(row["hints_json"] or "[]"),
            "starter_sql": str(row["starter_sql"]),
            "order_sensitive": bool(row["order_sensitive"]),
            "query_mode": str(row["query_mode"]),
            "time_limit_ms": int(row["time_limit_ms"]),
            "topics": topics,
            "sample_cases": sample_cases,
            "draft_sql": draft_sql,
            "notes_md": notes_md,
            "is_bookmarked": is_bookmarked,
            "status": p_status,
            "total_test_cases": total_cases,
            "prev_slug": str(prev_row["slug"]) if prev_row else None,
            "next_slug": str(next_row["slug"]) if next_row else None,
        }


@router.post("/execute/run")
def run_sql_query(payload: SqlRunRequest, request: Request) -> dict[str, Any]:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        prob = conn.execute(
            """
            SELECT id, schema_sql, order_sensitive, query_mode, verify_sql, time_limit_ms
            FROM sql_problems WHERE id = ?
            """,
            (payload.problem_id,),
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="SQL problem not found")

        schema_sql = str(prob["schema_sql"])
        order_sensitive = bool(prob["order_sensitive"])
        query_mode = str(prob["query_mode"])
        verify_sql = prob["verify_sql"]
        time_limit_ms = int(prob["time_limit_ms"])

        if payload.custom_cases is not None and len(payload.custom_cases) > 0:
            cases = [
                SqlCaseInput(
                    case_name=c.case_name or f"Case {i + 1}",
                    seed_sql=c.seed_sql,
                    expected_columns=c.expected_columns,
                    expected_rows=c.expected_rows,
                    is_custom=c.expected_columns is None or c.expected_rows is None,
                )
                for i, c in enumerate(payload.custom_cases)
            ]
        else:
            sample_rows = conn.execute(
                """
                SELECT case_name, seed_sql, expected_columns_json, expected_rows_json
                FROM sql_test_cases
                WHERE problem_id = ? AND is_sample = 1
                ORDER BY order_index ASC, id ASC
                """,
                (payload.problem_id,),
            ).fetchall()
            cases = [
                SqlCaseInput(
                    case_name=str(r["case_name"]) or f"Case {i + 1}",
                    seed_sql=str(r["seed_sql"]),
                    expected_columns=json.loads(r["expected_columns_json"]),
                    expected_rows=json.loads(r["expected_rows_json"]),
                    is_custom=False,
                )
                for i, r in enumerate(sample_rows)
            ]

    if not cases:
        raise HTTPException(status_code=400, detail="No test cases available to run.")

    summary = execute_sql_query(
        schema_sql=schema_sql,
        user_sql=payload.query_sql,
        cases=cases,
        order_sensitive=order_sensitive,
        query_mode=query_mode,
        verify_sql=verify_sql,
        time_limit_ms=time_limit_ms,
        stop_on_first_failure=False,
        require_sandbox=require_sandbox,
    )

    return {
        "status": summary.status,
        "runtime_ms": summary.runtime_ms,
        "passed_cases": summary.passed_cases,
        "total_cases": summary.total_cases,
        "error_output": summary.error_output,
        "cases": [_serialize_case_outcome(c) for c in summary.cases],
    }


@router.post("/execute/submit")
def submit_sql_query(payload: SqlSubmitRequest, request: Request) -> dict[str, Any]:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        prob = conn.execute(
            """
            SELECT id, schema_sql, order_sensitive, query_mode, verify_sql, time_limit_ms
            FROM sql_problems WHERE id = ?
            """,
            (payload.problem_id,),
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="SQL problem not found")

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
            (payload.problem_id,),
        ).fetchall()

    if not tc_rows:
        raise HTTPException(status_code=400, detail="SQL problem has no test cases configured.")

    cases = [
        SqlCaseInput(
            case_name=str(r["case_name"]) or f"Case {i + 1}",
            seed_sql=str(r["seed_sql"]),
            expected_columns=json.loads(r["expected_columns_json"]),
            expected_rows=json.loads(r["expected_rows_json"]),
            is_custom=False,
        )
        for i, r in enumerate(tc_rows)
    ]

    summary = execute_sql_query(
        schema_sql=schema_sql,
        user_sql=payload.query_sql,
        cases=cases,
        order_sensitive=order_sensitive,
        query_mode=query_mode,
        verify_sql=verify_sql,
        time_limit_ms=time_limit_ms,
        stop_on_first_failure=True,
        require_sandbox=require_sandbox,
    )

    failed_payload: dict[str, Any] | None = None
    failed_case_json: str | None = None
    if summary.first_failed_case is not None:
        failed_payload = _serialize_case_outcome(summary.first_failed_case)
        failed_case_json = json.dumps(failed_payload, ensure_ascii=False)

    now_local = datetime.now()
    today_local = now_local.date()
    today_iso = today_local.isoformat()
    submitted_at_str = now_local.strftime("%Y-%m-%d %H:%M:%S")

    with get_db() as conn:
        prior_accepted = conn.execute(
            """
            SELECT 1 FROM sql_submissions
            WHERE profile_id = ? AND problem_id = ? AND status = 'Accepted'
            LIMIT 1
            """,
            (payload.profile_id, payload.problem_id),
        ).fetchone()
        prior_accepted_today = conn.execute(
            """
            SELECT 1 FROM sql_submissions
            WHERE profile_id = ? AND problem_id = ? AND status = 'Accepted'
              AND substr(submitted_at, 1, 10) = ?
            LIMIT 1
            """,
            (payload.profile_id, payload.problem_id, today_iso),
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
                payload.profile_id,
                payload.problem_id,
                payload.query_sql,
                summary.status,
                summary.runtime_ms,
                summary.passed_cases,
                summary.total_cases,
                summary.error_output,
                failed_case_json,
                submitted_at_str,
            ),
        )
        submission_id = int(cur.lastrowid)

        is_accepted = summary.status == "Accepted"
        current_streak, longest_streak = record_submission_activity(
            conn=conn,
            profile_id=payload.profile_id,
            problem_id=payload.problem_id,
            is_accepted=is_accepted,
            solved_today_already=bool(prior_accepted_today),
            today=today_local,
        )
        record_srs_submission(
            conn,
            profile_id=payload.profile_id,
            track="sql",
            problem_id=payload.problem_id,
            verdict=summary.status,
            submitted_at=submitted_at_str,
        )

    return {
        "submission_id": submission_id,
        "status": summary.status,
        "runtime_ms": summary.runtime_ms,
        "passed_cases": summary.passed_cases,
        "total_cases": summary.total_cases,
        "error_output": summary.error_output,
        "failed_case": failed_payload,
        "submitted_at": submitted_at_str,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "newly_solved": is_accepted and prior_accepted is None,
    }


@router.put("/drafts")
def save_sql_draft(payload: SqlDraftRequest) -> dict[str, Any]:
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            INSERT INTO sql_drafts (profile_id, problem_id, query_sql, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(profile_id, problem_id) DO UPDATE SET
                query_sql = excluded.query_sql,
                updated_at = excluded.updated_at
            """,
            (payload.profile_id, payload.problem_id, payload.query_sql, now_str),
        )
    return {"saved": True, "updated_at": now_str}


@router.put("/notes")
def save_sql_notes(payload: SqlNotesRequest) -> dict[str, Any]:
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        existing = conn.execute(
            "SELECT notes_md, is_bookmarked FROM sql_notes WHERE profile_id = ? AND problem_id = ?",
            (payload.profile_id, payload.problem_id),
        ).fetchone()
        notes_md = (
            payload.notes_md
            if payload.notes_md is not None
            else (str(existing["notes_md"]) if existing else "")
        )
        is_bookmarked = (
            (1 if payload.is_bookmarked else 0)
            if payload.is_bookmarked is not None
            else (int(existing["is_bookmarked"]) if existing else 0)
        )
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            INSERT INTO sql_notes (profile_id, problem_id, notes_md, is_bookmarked, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(profile_id, problem_id) DO UPDATE SET
                notes_md = excluded.notes_md,
                is_bookmarked = excluded.is_bookmarked,
                updated_at = excluded.updated_at
            """,
            (payload.profile_id, payload.problem_id, notes_md, is_bookmarked, now_str),
        )
    return {
        "saved": True,
        "notes_md": notes_md,
        "is_bookmarked": bool(is_bookmarked),
        "updated_at": now_str,
    }


@router.get("/submissions")
def list_sql_submissions(
    profile_id: int | None = None,
    problem_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=500),
) -> list[dict[str, Any]]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        params: list[Any] = [pid]
        prob_clause = ""
        if problem_id is not None:
            prob_clause = "AND s.problem_id = ?"
            params.append(problem_id)
        params.append(limit)

        rows = conn.execute(
            f"""
            SELECT
                s.*,
                p.number AS problem_number,
                p.slug AS problem_slug,
                p.title AS problem_title,
                p.difficulty AS problem_difficulty
            FROM sql_submissions s
            JOIN sql_problems p ON p.id = s.problem_id
            WHERE s.profile_id = ? {prob_clause}
            ORDER BY s.submitted_at DESC, s.id DESC
            LIMIT ?
            """,
            params,
        ).fetchall()

        return [
            {
                "id": int(r["id"]),
                "profile_id": int(r["profile_id"]),
                "problem_id": int(r["problem_id"]),
                "problem_number": int(r["problem_number"]),
                "problem_slug": str(r["problem_slug"]),
                "problem_title": str(r["problem_title"]),
                "problem_difficulty": str(r["problem_difficulty"]),
                "query_sql": str(r["query_sql"]),
                "status": str(r["status"]),
                "runtime_ms": int(r["runtime_ms"]) if r["runtime_ms"] is not None else None,
                "passed_cases": int(r["passed_cases"]),
                "total_cases": int(r["total_cases"]),
                "error_output": r["error_output"],
                "failed_case": json.loads(r["failed_case_json"])
                if r["failed_case_json"]
                else None,
                "submitted_at": str(r["submitted_at"]),
            }
            for r in rows
        ]


@router.post("/admin/import")
def admin_import_sql_problems(
    payload: list[SqlImportProblemIn] | dict[str, Any] = Body(...),
    replace: bool = False,
) -> dict[str, Any]:
    if isinstance(payload, dict):
        raw_items = payload.get("problems")
        if not isinstance(raw_items, list):
            raise HTTPException(
                status_code=422,
                detail="Expected JSON array of SQL problems or object with 'problems' list.",
            )
        validated = [SqlImportProblemIn.model_validate(item) for item in raw_items]
    else:
        validated = payload

    serialized = [item.model_dump() for item in validated]
    with get_db() as conn:
        result = import_sql_problems_list(conn, serialized, replace=replace)
    return {"status": "ok", **result}
