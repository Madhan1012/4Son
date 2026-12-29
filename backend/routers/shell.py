"""Dedicated FastAPI router for 4Son's Bash & Git tracks (/api/shell/*)."""

from __future__ import annotations

import json
import random
import sqlite3
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Body, HTTPException, Query, Request
from pydantic import BaseModel, Field

from backend.database import get_db
from backend.judge.workspace_runner import (
    SANDBOX_MANAGER,
    ShellCaseInput,
    execute_shell_submission,
    preview_shell_case,
)
from backend.scripts.import_shell_problems import import_shell_problems_list
from backend.learning import record_srs_submission
from backend.security import require_sandbox_for_request
from backend.stats import record_submission_activity

SHELL_TARGETS: dict[str, dict[str, int]] = {
    "bash": {"Easy": 50, "Medium": 30, "Hard": 20, "Total": 100},
    "git": {"Easy": 15, "Medium": 15, "Hard": 10, "Total": 40},
}

router = APIRouter(prefix="/api/shell", tags=["shell"])

ShellTrack = Literal["bash", "git"]


class ShellCustomCaseIn(BaseModel):
    case_name: str = "Custom Case"
    sample_case_id: int | None = None
    stdin_data: str | None = None


class ShellRunRequest(BaseModel):
    profile_id: int
    problem_id: int
    code: str
    custom_cases: list[ShellCustomCaseIn] | None = None


class ShellSubmitRequest(BaseModel):
    profile_id: int
    problem_id: int
    code: str


class ShellDraftRequest(BaseModel):
    profile_id: int
    problem_id: int
    code: str


class ShellNotesRequest(BaseModel):
    profile_id: int
    problem_id: int
    notes_md: str | None = None
    is_bookmarked: bool | None = None


class SandboxResetRequest(BaseModel):
    profile_id: int
    problem_id: int


class SandboxExecRequest(BaseModel):
    profile_id: int
    problem_id: int
    command: str = Field(..., max_length=2000)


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


def _load_shell_status_maps(
    conn: sqlite3.Connection, profile_id: int, track: str | None = None
) -> tuple[set[int], set[int], set[int]]:
    track_clause = "AND track = ?" if track else ""
    params: list[Any] = [profile_id] + ([track] if track else [])

    solved = {
        int(r["problem_id"])
        for r in conn.execute(
            f"SELECT DISTINCT problem_id FROM shell_submissions WHERE profile_id = ? AND status = 'Accepted' {track_clause}",
            params,
        ).fetchall()
    }
    attempted = {
        int(r["problem_id"])
        for r in conn.execute(
            f"SELECT DISTINCT problem_id FROM shell_submissions WHERE profile_id = ? {track_clause}",
            params,
        ).fetchall()
    }
    bookmarked = {
        int(r["problem_id"])
        for r in conn.execute(
            "SELECT problem_id FROM shell_notes WHERE profile_id = ? AND is_bookmarked = 1",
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
        "exit_code": c.exit_code,
        "stdin_data": c.stdin_data,
        "expected_stdout": c.expected_stdout,
        "actual_stdout": c.actual_stdout,
        "stderr": c.stderr,
        "verify_message": c.verify_message,
        "files_before": c.files_before,
        "files_after": c.files_after,
        "git_before": c.git_before,
        "git_after": c.git_after,
        "passed": c.passed,
        "is_custom": c.is_custom,
    }


def _get_sample_case_1(conn: sqlite3.Connection, problem_id: int) -> tuple[str, str]:
    row = conn.execute(
        """
        SELECT p.track, COALESCE(tc.setup_sh, '') AS setup_sh
        FROM shell_problems p
        LEFT JOIN shell_test_cases tc
          ON tc.problem_id = p.id
        WHERE p.id = ?
        ORDER BY tc.is_sample DESC, tc.order_index ASC, tc.id ASC
        LIMIT 1
        """,
        (problem_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Shell problem not found")
    return str(row["track"]), str(row["setup_sh"])


@router.get("/problems")
def list_shell_problems(
    track: ShellTrack = Query(default="bash"),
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
        solved_set, attempted_set, bookmarked_set = _load_shell_status_maps(
            conn, pid, track=track
        )

        prob_rows = conn.execute(
            """
            SELECT id, track, number, slug, title, difficulty, source, source_url,
                   grade_mode, stdout_order_sensitive
            FROM shell_problems
            WHERE track = ?
            ORDER BY number ASC
            """,
            (track,),
        ).fetchall()

        topic_links = conn.execute(
            """
            SELECT pt.problem_id, t.name
            FROM shell_problem_topics pt
            JOIN shell_topics t ON t.id = pt.topic_id
            WHERE t.track = ?
            ORDER BY t.name ASC
            """,
            (track,),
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
                haystack = f"{row['number']} {row['title']} {row['slug']} {src} {' '.join(p_topics)}".lower()
                if search_lower not in haystack:
                    continue

            filtered.append(
                {
                    "id": prob_id,
                    "track": str(row["track"]),
                    "number": int(row["number"]),
                    "slug": str(row["slug"]),
                    "title": str(row["title"]),
                    "difficulty": diff,
                    "source": src,
                    "source_url": row["source_url"],
                    "grade_mode": str(row["grade_mode"]),
                    "stdout_order_sensitive": bool(row["stdout_order_sensitive"]),
                    "topics": p_topics,
                    "status": p_status,
                    "is_bookmarked": is_bm,
                }
            )

        topic_summary = [
            {"name": name, "count": info["count"], "solved": info["solved"]}
            for name, info in sorted(
                topic_counts.items(), key=lambda kv: (-kv[1]["count"], kv[0])
            )
        ]

        return {
            "track": track,
            "problems": filtered,
            "total_count": len(filtered),
            "counts": counts,
            "solved_counts": solved_counts,
            "targets": SHELL_TARGETS[track],
            "topics": topic_summary,
        }


@router.get("/problems/random")
def get_random_shell_problem(
    track: ShellTrack = Query(default="bash"),
    profile_id: int | None = None,
    difficulty: str | None = None,
    source: str | None = None,
    topic: str | None = None,
    prefer_unsolved: bool = True,
) -> dict[str, Any]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        solved_set, _, _ = _load_shell_status_maps(conn, pid, track=track)

        clauses: list[str] = ["p.track = ?"]
        params: list[Any] = [track]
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
                    SELECT 1 FROM shell_problem_topics pt
                    JOIN shell_topics t ON t.id = pt.topic_id
                    WHERE pt.problem_id = p.id AND t.name = ?
                )
                """
            )
            params.append(topic)

        where_sql = f"WHERE {' AND '.join(clauses)}"
        rows = conn.execute(
            f"SELECT p.id, p.track, p.number, p.slug, p.title, p.difficulty, p.source FROM shell_problems p {where_sql}",
            params,
        ).fetchall()

        if not rows:
            raise HTTPException(
                status_code=404,
                detail=f"No {track} problems match the selected filters.",
            )

        candidates = list(rows)
        if prefer_unsolved:
            unsolved = [r for r in candidates if int(r["id"]) not in solved_set]
            if unsolved:
                candidates = unsolved

        chosen = random.choice(candidates)
        return {
            "id": int(chosen["id"]),
            "track": str(chosen["track"]),
            "number": int(chosen["number"]),
            "slug": str(chosen["slug"]),
            "title": str(chosen["title"]),
            "difficulty": str(chosen["difficulty"]),
            "source": str(chosen["source"]),
        }


@router.get("/problems/{slug}")
def get_shell_problem_detail(
    slug: str,
    request: Request,
    profile_id: int | None = None,
) -> dict[str, Any]:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        row = conn.execute(
            "SELECT * FROM shell_problems WHERE slug = ?", (slug,)
        ).fetchone()
        if not row:
            raise HTTPException(
                status_code=404, detail=f"Shell problem '{slug}' not found"
            )

        prob_id = int(row["id"])
        track = str(row["track"])
        prob_num = int(row["number"])

        topics = [
            str(r["name"])
            for r in conn.execute(
                """
                SELECT t.name
                FROM shell_problem_topics pt
                JOIN shell_topics t ON t.id = pt.topic_id
                WHERE pt.problem_id = ?
                ORDER BY t.name ASC
                """,
                (prob_id,),
            ).fetchall()
        ]

        sample_rows = conn.execute(
            """
            SELECT id, case_name, setup_sh, stdin_data, expected_stdout, is_sample, order_index
            FROM shell_test_cases
            WHERE problem_id = ? AND is_sample = 1
            ORDER BY order_index ASC, id ASC
            """,
            (prob_id,),
        ).fetchall()

        sample_cases: list[dict[str, Any]] = []
        for idx, r in enumerate(sample_rows):
            snap = preview_shell_case(
                str(r["setup_sh"]), track, require_sandbox=require_sandbox
            )
            sample_cases.append(
                {
                    "id": int(r["id"]),
                    "case_name": str(r["case_name"]) or f"Case {idx + 1}",
                    "stdin_data": r["stdin_data"],
                    "expected_stdout": r["expected_stdout"],
                    "files": snap["files"],
                    "git": snap["git"],
                    "is_sample": True,
                    "order_index": int(r["order_index"]),
                }
            )

        total_cases = int(
            conn.execute(
                "SELECT COUNT(*) FROM shell_test_cases WHERE problem_id = ?",
                (prob_id,),
            ).fetchone()[0]
        )

        draft_row = conn.execute(
            "SELECT code FROM shell_drafts WHERE profile_id = ? AND problem_id = ?",
            (pid, prob_id),
        ).fetchone()
        draft_code = str(draft_row["code"]) if draft_row else None

        note_row = conn.execute(
            "SELECT notes_md, is_bookmarked FROM shell_notes WHERE profile_id = ? AND problem_id = ?",
            (pid, prob_id),
        ).fetchone()
        notes_md = str(note_row["notes_md"]) if note_row else ""
        is_bookmarked = bool(note_row["is_bookmarked"]) if note_row else False

        solved_set, attempted_set, _ = _load_shell_status_maps(conn, pid, track=track)
        if prob_id in solved_set:
            p_status = "Solved"
        elif prob_id in attempted_set:
            p_status = "Attempted"
        else:
            p_status = "Todo"

        prev_row = conn.execute(
            "SELECT slug FROM shell_problems WHERE track = ? AND number < ? ORDER BY number DESC LIMIT 1",
            (track, prob_num),
        ).fetchone()
        next_row = conn.execute(
            "SELECT slug FROM shell_problems WHERE track = ? AND number > ? ORDER BY number ASC LIMIT 1",
            (track, prob_num),
        ).fetchone()

        initial_workspace = (
            {"files": sample_cases[0]["files"], "git": sample_cases[0]["git"]}
            if sample_cases
            else {"files": [], "git": None}
        )

        return {
            "id": prob_id,
            "track": track,
            "number": prob_num,
            "slug": str(row["slug"]),
            "title": str(row["title"]),
            "difficulty": str(row["difficulty"]),
            "source": str(row["source"]),
            "source_url": row["source_url"],
            "grade_mode": str(row["grade_mode"]),
            "stdout_order_sensitive": bool(row["stdout_order_sensitive"]),
            "expected_exit_code": int(row["expected_exit_code"]),
            "allow_nonzero_user_exit": bool(row["allow_nonzero_user_exit"]),
            "time_limit_ms": int(row["time_limit_ms"]),
            "description_md": str(row["description_md"]),
            "constraints_md": str(row["constraints_md"]),
            "constraints": json.loads(row["constraints_json"] or "{}"),
            "examples": json.loads(row["examples_json"] or "[]"),
            "hints": json.loads(row["hints_json"] or "[]"),
            "starter_code": str(row["starter_code"]),
            "topics": topics,
            "sample_cases": sample_cases,
            "initial_workspace": initial_workspace,
            "draft_code": draft_code,
            "notes_md": notes_md,
            "is_bookmarked": is_bookmarked,
            "status": p_status,
            "total_test_cases": total_cases,
            "prev_slug": str(prev_row["slug"]) if prev_row else None,
            "next_slug": str(next_row["slug"]) if next_row else None,
        }


@router.post("/execute/run")
def run_shell_code(payload: ShellRunRequest, request: Request) -> dict[str, Any]:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        prob = conn.execute(
            """
            SELECT id, track, grade_mode, stdout_order_sensitive, expected_exit_code,
                   allow_nonzero_user_exit, time_limit_ms, constraints_json
            FROM shell_problems WHERE id = ?
            """,
            (payload.problem_id,),
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="Shell problem not found")

        sample_rows = conn.execute(
            """
            SELECT id, case_name, setup_sh, stdin_data, expected_stdout, verify_sh
            FROM shell_test_cases
            WHERE problem_id = ? AND is_sample = 1
            ORDER BY order_index ASC, id ASC
            """,
            (payload.problem_id,),
        ).fetchall()

    if not sample_rows:
        raise HTTPException(status_code=400, detail="No sample test cases configured.")

    if payload.custom_cases:
        sample_by_id = {int(r["id"]): r for r in sample_rows}
        default_setup = str(sample_rows[0]["setup_sh"])
        cases = []
        for idx, cc in enumerate(payload.custom_cases):
            base = sample_by_id.get(cc.sample_case_id or -1)
            if base is not None and cc.stdin_data == base["stdin_data"]:
                cases.append(
                    ShellCaseInput(
                        case_name=str(base["case_name"]),
                        setup_sh=str(base["setup_sh"]),
                        stdin_data=base["stdin_data"],
                        expected_stdout=base["expected_stdout"],
                        verify_sh=base["verify_sh"],
                        is_sample=True,
                        is_custom=False,
                    )
                )
            else:
                cases.append(
                    ShellCaseInput(
                        case_name=cc.case_name or f"Custom {idx + 1}",
                        setup_sh=str(base["setup_sh"]) if base is not None else default_setup,
                        stdin_data=cc.stdin_data,
                        expected_stdout=None,
                        verify_sh=None,
                        is_sample=True,
                        is_custom=True,
                    )
                )
    else:
        cases = [
            ShellCaseInput(
                case_name=str(r["case_name"]) or f"Case {i + 1}",
                setup_sh=str(r["setup_sh"]),
                stdin_data=r["stdin_data"],
                expected_stdout=r["expected_stdout"],
                verify_sh=r["verify_sh"],
                is_sample=True,
                is_custom=False,
            )
            for i, r in enumerate(sample_rows)
        ]

    summary = execute_shell_submission(
        track=str(prob["track"]),
        user_code=payload.code,
        cases=cases,
        grade_mode=str(prob["grade_mode"]),
        stdout_order_sensitive=bool(prob["stdout_order_sensitive"]),
        expected_exit_code=int(prob["expected_exit_code"]),
        allow_nonzero_user_exit=bool(prob["allow_nonzero_user_exit"]),
        time_limit_ms=int(prob["time_limit_ms"]),
        constraints=json.loads(prob["constraints_json"] or "{}"),
        stop_on_first_failure=False,
        capture_all_snapshots=True,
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
def submit_shell_code(payload: ShellSubmitRequest, request: Request) -> dict[str, Any]:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        prob = conn.execute(
            """
            SELECT id, track, grade_mode, stdout_order_sensitive, expected_exit_code,
                   allow_nonzero_user_exit, time_limit_ms, constraints_json
            FROM shell_problems WHERE id = ?
            """,
            (payload.problem_id,),
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="Shell problem not found")

        tc_rows = conn.execute(
            """
            SELECT case_name, setup_sh, stdin_data, expected_stdout, verify_sh, is_sample
            FROM shell_test_cases
            WHERE problem_id = ?
            ORDER BY order_index ASC, id ASC
            """,
            (payload.problem_id,),
        ).fetchall()

    if not tc_rows:
        raise HTTPException(
            status_code=400, detail="Shell problem has no test cases configured."
        )

    track = str(prob["track"])
    cases = [
        ShellCaseInput(
            case_name=str(r["case_name"]) or f"Case {i + 1}",
            setup_sh=str(r["setup_sh"]),
            stdin_data=r["stdin_data"],
            expected_stdout=r["expected_stdout"],
            verify_sh=r["verify_sh"],
            is_sample=bool(r["is_sample"]),
            is_custom=False,
        )
        for i, r in enumerate(tc_rows)
    ]

    summary = execute_shell_submission(
        track=track,
        user_code=payload.code,
        cases=cases,
        grade_mode=str(prob["grade_mode"]),
        stdout_order_sensitive=bool(prob["stdout_order_sensitive"]),
        expected_exit_code=int(prob["expected_exit_code"]),
        allow_nonzero_user_exit=bool(prob["allow_nonzero_user_exit"]),
        time_limit_ms=int(prob["time_limit_ms"]),
        constraints=json.loads(prob["constraints_json"] or "{}"),
        stop_on_first_failure=True,
        capture_all_snapshots=False,
        require_sandbox=require_sandbox,
    )

    failed_payload: dict[str, Any] | None = None
    failed_case_json: str | None = None
    if summary.first_failed_case is not None:
        fc = summary.first_failed_case
        # Ensure failing hidden case also includes before-state snapshot for clear Git/workspace diff
        if fc.files_before is None and 0 <= fc.case_index < len(cases):
            snap = preview_shell_case(
                cases[fc.case_index].setup_sh,
                track,
                require_sandbox=require_sandbox,
            )
            fc.files_before = snap["files"]
            fc.git_before = snap["git"]
        failed_payload = _serialize_case_outcome(fc)
        failed_case_json = json.dumps(failed_payload, ensure_ascii=False)

    now_local = datetime.now()
    today_local = now_local.date()
    today_iso = today_local.isoformat()
    submitted_at_str = now_local.strftime("%Y-%m-%d %H:%M:%S")

    with get_db() as conn:
        prior_accepted = conn.execute(
            """
            SELECT 1 FROM shell_submissions
            WHERE profile_id = ? AND problem_id = ? AND status = 'Accepted'
            LIMIT 1
            """,
            (payload.profile_id, payload.problem_id),
        ).fetchone()
        prior_accepted_today = conn.execute(
            """
            SELECT 1 FROM shell_submissions
            WHERE profile_id = ? AND problem_id = ? AND status = 'Accepted'
              AND substr(submitted_at, 1, 10) = ?
            LIMIT 1
            """,
            (payload.profile_id, payload.problem_id, today_iso),
        ).fetchone()

        cur = conn.execute(
            """
            INSERT INTO shell_submissions (
                profile_id, problem_id, track, code, status, runtime_ms,
                passed_cases, total_cases, error_output, failed_case_json, submitted_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.profile_id,
                payload.problem_id,
                track,
                payload.code,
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
            track=track,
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
def save_shell_draft(payload: ShellDraftRequest) -> dict[str, Any]:
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            INSERT INTO shell_drafts (profile_id, problem_id, code, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(profile_id, problem_id) DO UPDATE SET
                code = excluded.code,
                updated_at = excluded.updated_at
            """,
            (payload.profile_id, payload.problem_id, payload.code, now_str),
        )
    return {"saved": True, "updated_at": now_str}


@router.put("/notes")
def save_shell_notes(payload: ShellNotesRequest) -> dict[str, Any]:
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        existing = conn.execute(
            "SELECT notes_md, is_bookmarked FROM shell_notes WHERE profile_id = ? AND problem_id = ?",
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
            INSERT INTO shell_notes (profile_id, problem_id, notes_md, is_bookmarked, updated_at)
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
def list_shell_submissions(
    profile_id: int | None = None,
    problem_id: int | None = None,
    track: ShellTrack | None = None,
    limit: int = Query(default=50, ge=1, le=500),
) -> list[dict[str, Any]]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        params: list[Any] = [pid]
        clauses: list[str] = ["s.profile_id = ?"]
        if problem_id is not None:
            clauses.append("s.problem_id = ?")
            params.append(problem_id)
        if track is not None:
            clauses.append("s.track = ?")
            params.append(track)
        params.append(limit)

        rows = conn.execute(
            f"""
            SELECT
                s.*,
                p.number AS problem_number,
                p.slug AS problem_slug,
                p.title AS problem_title,
                p.difficulty AS problem_difficulty
            FROM shell_submissions s
            JOIN shell_problems p ON p.id = s.problem_id
            WHERE {' AND '.join(clauses)}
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
                "track": str(r["track"]),
                "problem_number": int(r["problem_number"]),
                "problem_slug": str(r["problem_slug"]),
                "problem_title": str(r["problem_title"]),
                "problem_difficulty": str(r["problem_difficulty"]),
                "code": str(r["code"]),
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


@router.post("/sandbox/reset")
def reset_shell_sandbox(
    payload: SandboxResetRequest, request: Request
) -> dict[str, Any]:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        track, setup_sh = _get_sample_case_1(conn, payload.problem_id)
    return SANDBOX_MANAGER.reset(
        payload.profile_id,
        payload.problem_id,
        setup_sh,
        track,
        require_sandbox=require_sandbox,
    )


@router.post("/sandbox/exec")
def exec_shell_sandbox(
    payload: SandboxExecRequest, request: Request
) -> dict[str, Any]:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        track, setup_sh = _get_sample_case_1(conn, payload.problem_id)
    return SANDBOX_MANAGER.exec_command(
        payload.profile_id,
        payload.problem_id,
        payload.command,
        setup_sh,
        track,
        require_sandbox=require_sandbox,
    )


@router.post("/admin/import")
def admin_import_shell_problems(
    payload: list[dict[str, Any]] | dict[str, Any] = Body(...),
    replace: bool = False,
) -> dict[str, Any]:
    if isinstance(payload, dict):
        raw_items = payload.get("problems")
        if not isinstance(raw_items, list):
            raise HTTPException(
                status_code=422,
                detail="Expected JSON array of shell problems or object with 'problems' list.",
            )
        items = raw_items
    else:
        items = payload

    with get_db() as conn:
        result = import_shell_problems_list(conn, items, replace=replace)
    return {"status": "ok", **result}
