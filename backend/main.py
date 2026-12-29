"""FastAPI REST API for 4Son — Local Offline-First DSA Practice Platform."""

from __future__ import annotations

import json
import os
import random
import sqlite3
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse

from backend.database import PROJECT_ROOT, SUPPORTED_LANGUAGES, get_db, init_db
from backend.judge import (
    CaseInput,
    SandboxUnavailableError,
    detect_shell_toolchains,
    detect_sqlite_engine,
    detect_toolchains,
    execute_code,
    sandbox_status,
)
from backend.security import SecurityGuardMiddleware, require_sandbox_for_request
from backend.models import (
    CaseResultOut,
    DraftSaveRequest,
    FailedCaseDetail,
    ImportProblemIn,
    NotesSaveRequest,
    ProfileCreate,
    ProfileOut,
    ProfileUpdate,
    RunRequest,
    RunResponse,
    SubmissionOut,
    SubmitRequest,
    SubmitResponse,
)
from backend.routers.learning import router as learning_router
from backend.routers.shell import admin_import_shell_problems, router as shell_router
from backend.routers.sql import router as sql_router
from backend.routers.system_design import router as sd_router
from backend.learning import record_srs_submission
from backend.scripts.import_problems import import_problems_list
from backend.stats import (
    TARGETS,
    build_profile_stats,
    record_submission_activity,
    refresh_profile_streaks,
)

_TOOLCHAIN_CACHE: dict[str, dict[str, Any]] | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _TOOLCHAIN_CACHE
    init_db(seed_if_empty=True)
    _TOOLCHAIN_CACHE = detect_toolchains()
    yield


app = FastAPI(
    title="4Son Local DSA Engine",
    version="1.0.0",
    description="100% local, offline-first LeetCode clone for Python, C, Rust, and Java.",
    lifespan=lifespan,
)

def _local_cors_origins() -> list[str]:
    ports = {"6000", "6001"}
    for key in ("FOURSON_BACKEND_PORT", "FOURSON_FRONTEND_PORT"):
        val = os.environ.get(key, "").strip()
        if val.isdigit():
            ports.add(val)
    origins: list[str] = []
    for p in sorted(ports):
        origins.append(f"http://localhost:{p}")
        origins.append(f"http://127.0.0.1:{p}")
    return origins


app.add_middleware(GZipMiddleware, minimum_size=512)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_local_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Outermost middleware: validates Tailscale-User-Login, Host, and Origin before any route
app.add_middleware(SecurityGuardMiddleware)


app.include_router(sql_router)
app.include_router(sd_router)
app.include_router(shell_router)
app.include_router(learning_router)


@app.exception_handler(SandboxUnavailableError)
async def _sandbox_unavailable_handler(
    _request: Request, exc: SandboxUnavailableError
) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc)})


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


def _row_to_profile(row: sqlite3.Row) -> ProfileOut:
    return ProfileOut(
        id=int(row["id"]),
        username=str(row["username"]),
        display_name=str(row["display_name"]),
        avatar_color=str(row["avatar_color"]),
        preferred_lang=str(row["preferred_lang"]),  # type: ignore[arg-type]
        current_streak=int(row["current_streak"]),
        longest_streak=int(row["longest_streak"]),
        last_solved_date=row["last_solved_date"],
        created_at=str(row["created_at"]),
    )


# ---------------------------------------------------------------------------
# System / Toolchains
# ---------------------------------------------------------------------------


@app.get("/api/system/toolchains")
def get_toolchains(refresh: bool = False) -> dict[str, Any]:
    global _TOOLCHAIN_CACHE
    if _TOOLCHAIN_CACHE is None or refresh:
        _TOOLCHAIN_CACHE = detect_toolchains()
    return {
        "toolchains": _TOOLCHAIN_CACHE,
        "supported_languages": list(SUPPORTED_LANGUAGES),
        "sqlite": detect_sqlite_engine(),
        "shell": detect_shell_toolchains(refresh=refresh),
        "sandbox": sandbox_status(refresh=refresh),
    }


# ---------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------


@app.get("/api/profiles", response_model=list[ProfileOut])
def list_profiles() -> list[ProfileOut]:
    with get_db() as conn:
        ids = [
            int(r["id"])
            for r in conn.execute("SELECT id FROM profiles ORDER BY id ASC").fetchall()
        ]
        for pid in ids:
            refresh_profile_streaks(conn, pid)
        rows = conn.execute("SELECT * FROM profiles ORDER BY id ASC").fetchall()
        return [_row_to_profile(r) for r in rows]


@app.post("/api/profiles", response_model=ProfileOut, status_code=201)
def create_profile(payload: ProfileCreate) -> ProfileOut:
    with get_db() as conn:
        existing = conn.execute(
            "SELECT id FROM profiles WHERE LOWER(username) = LOWER(?)",
            (payload.username,),
        ).fetchone()
        if existing:
            raise HTTPException(
                status_code=409,
                detail=f"Username '{payload.username}' already exists.",
            )
        cur = conn.execute(
            """
            INSERT INTO profiles (username, display_name, avatar_color, preferred_lang)
            VALUES (?, ?, ?, ?)
            """,
            (
                payload.username.strip(),
                payload.display_name.strip(),
                payload.avatar_color,
                payload.preferred_lang,
            ),
        )
        row = conn.execute(
            "SELECT * FROM profiles WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return _row_to_profile(row)


@app.patch("/api/profiles/{profile_id}", response_model=ProfileOut)
def update_profile(profile_id: int, payload: ProfileUpdate) -> ProfileOut:
    with get_db() as conn:
        existing = conn.execute(
            "SELECT * FROM profiles WHERE id = ?", (profile_id,)
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Profile not found")

        display_name = (
            payload.display_name.strip()
            if payload.display_name is not None
            else existing["display_name"]
        )
        avatar_color = (
            payload.avatar_color
            if payload.avatar_color is not None
            else existing["avatar_color"]
        )
        preferred_lang = (
            payload.preferred_lang
            if payload.preferred_lang is not None
            else existing["preferred_lang"]
        )

        conn.execute(
            """
            UPDATE profiles
            SET display_name = ?, avatar_color = ?, preferred_lang = ?
            WHERE id = ?
            """,
            (display_name, avatar_color, preferred_lang, profile_id),
        )
        row = conn.execute(
            "SELECT * FROM profiles WHERE id = ?", (profile_id,)
        ).fetchone()
        return _row_to_profile(row)


@app.get("/api/profiles/{profile_id}/stats")
def get_profile_stats(
    profile_id: int,
    year: int | None = Query(default=None, ge=2000, le=2100),
) -> dict[str, Any]:
    with get_db() as conn:
        _resolve_profile_id(conn, profile_id)
        return build_profile_stats(conn, profile_id, year=year)


# ---------------------------------------------------------------------------
# Problems
# ---------------------------------------------------------------------------


def _load_problem_status_maps(
    conn: sqlite3.Connection, profile_id: int
) -> tuple[dict[int, list[str]], set[int], set[int]]:
    """Return (solved_langs_by_problem, attempted_problem_ids, bookmarked_problem_ids)."""
    solved_langs: dict[int, list[str]] = {}
    for r in conn.execute(
        """
        SELECT DISTINCT problem_id, language
        FROM submissions
        WHERE profile_id = ? AND status = 'Accepted'
        """,
        (profile_id,),
    ).fetchall():
        pid = int(r["problem_id"])
        solved_langs.setdefault(pid, []).append(str(r["language"]))

    # Keep canonical language order
    lang_order = {lang: i for i, lang in enumerate(SUPPORTED_LANGUAGES)}
    for pid in solved_langs:
        solved_langs[pid].sort(key=lambda l: lang_order.get(l, 99))

    attempted: set[int] = {
        int(r["problem_id"])
        for r in conn.execute(
            "SELECT DISTINCT problem_id FROM submissions WHERE profile_id = ?",
            (profile_id,),
        ).fetchall()
    }

    bookmarked: set[int] = {
        int(r["problem_id"])
        for r in conn.execute(
            "SELECT problem_id FROM user_notes WHERE profile_id = ? AND is_bookmarked = 1",
            (profile_id,),
        ).fetchall()
    }
    return solved_langs, attempted, bookmarked


@app.get("/api/problems")
def list_problems(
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
        solved_langs_map, attempted_set, bookmarked_set = _load_problem_status_maps(
            conn, pid
        )

        # Fetch all problems + topics in two compact queries
        prob_rows = conn.execute(
            """
            SELECT id, number, slug, title, difficulty, source, source_url
            FROM problems
            ORDER BY number ASC
            """
        ).fetchall()

        topic_links = conn.execute(
            """
            SELECT pt.problem_id, t.name
            FROM problem_topics pt
            JOIN topics t ON t.id = pt.topic_id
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
            if prob_id in solved_langs_map:
                entry["solved"] += 1

        # Global counts for top progress bar
        counts = {"Total": 0, "Easy": 0, "Medium": 0, "Hard": 0}
        solved_counts = {"Total": 0, "Easy": 0, "Medium": 0, "Hard": 0}

        filtered: list[dict[str, Any]] = []
        search_lower = search.strip().lower() if search else None

        for row in prob_rows:
            prob_id = int(row["id"])
            diff = str(row["difficulty"])
            src = str(row["source"])
            p_topics = topics_by_prob.get(prob_id, [])
            s_langs = solved_langs_map.get(prob_id, [])
            if s_langs:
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

            # Apply filters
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
                    "solved_languages": s_langs,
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
            "problems": filtered,
            "total_count": len(filtered),
            "counts": counts,
            "solved_counts": solved_counts,
            "targets": TARGETS,
            "topics": topic_summary,
        }


@app.get("/api/problems/random")
def get_random_problem(
    profile_id: int | None = None,
    difficulty: str | None = None,
    source: str | None = None,
    topic: str | None = None,
    prefer_unsolved: bool = True,
) -> dict[str, Any]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        solved_langs_map, _, _ = _load_problem_status_maps(conn, pid)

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
                    SELECT 1 FROM problem_topics pt
                    JOIN topics t ON t.id = pt.topic_id
                    WHERE pt.problem_id = p.id AND t.name = ?
                )
                """
            )
            params.append(topic)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = conn.execute(
            f"SELECT p.id, p.number, p.slug, p.title, p.difficulty, p.source FROM problems p {where_sql}",
            params,
        ).fetchall()

        if not rows:
            raise HTTPException(
                status_code=404, detail="No problems match the selected filters."
            )

        candidates = list(rows)
        if prefer_unsolved:
            unsolved = [r for r in candidates if int(r["id"]) not in solved_langs_map]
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


@app.get("/api/problems/{slug}")
def get_problem_detail(
    slug: str,
    profile_id: int | None = None,
) -> dict[str, Any]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        row = conn.execute(
            "SELECT * FROM problems WHERE slug = ?", (slug,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Problem '{slug}' not found")

        prob_id = int(row["id"])
        prob_num = int(row["number"])

        topics = [
            str(r["name"])
            for r in conn.execute(
                """
                SELECT t.name
                FROM problem_topics pt
                JOIN topics t ON t.id = pt.topic_id
                WHERE pt.problem_id = ?
                ORDER BY t.name ASC
                """,
                (prob_id,),
            ).fetchall()
        ]

        templates: dict[str, Any] = {}
        for r in conn.execute(
            """
            SELECT language, starter_code, driver_code
            FROM problem_templates
            WHERE problem_id = ?
            """,
            (prob_id,),
        ).fetchall():
            lang = str(r["language"])
            templates[lang] = {
                "language": lang,
                "starter_code": str(r["starter_code"]),
                "has_driver": bool(r["driver_code"]),
            }

        sample_rows = conn.execute(
            """
            SELECT id, input_data, expected_output, is_sample, order_index
            FROM test_cases
            WHERE problem_id = ? AND is_sample = 1
            ORDER BY order_index ASC, id ASC
            """,
            (prob_id,),
        ).fetchall()
        sample_cases = [
            {
                "id": int(r["id"]),
                "input_data": str(r["input_data"]),
                "expected_output": str(r["expected_output"]),
                "is_sample": bool(r["is_sample"]),
                "order_index": int(r["order_index"]),
            }
            for r in sample_rows
        ]
        total_cases = int(
            conn.execute(
                "SELECT COUNT(*) FROM test_cases WHERE problem_id = ?", (prob_id,)
            ).fetchone()[0]
        )

        drafts = {
            str(r["language"]): str(r["code"])
            for r in conn.execute(
                """
                SELECT language, code
                FROM user_drafts
                WHERE profile_id = ? AND problem_id = ?
                """,
                (pid, prob_id),
            ).fetchall()
        }

        note_row = conn.execute(
            """
            SELECT notes_md, is_bookmarked
            FROM user_notes
            WHERE profile_id = ? AND problem_id = ?
            """,
            (pid, prob_id),
        ).fetchone()
        notes_md = str(note_row["notes_md"]) if note_row else ""
        is_bookmarked = bool(note_row["is_bookmarked"]) if note_row else False

        solved_langs_map, attempted_set, _ = _load_problem_status_maps(conn, pid)
        s_langs = solved_langs_map.get(prob_id, [])
        if s_langs:
            p_status = "Solved"
        elif prob_id in attempted_set:
            p_status = "Attempted"
        else:
            p_status = "Todo"

        prev_row = conn.execute(
            "SELECT slug FROM problems WHERE number < ? ORDER BY number DESC LIMIT 1",
            (prob_num,),
        ).fetchone()
        next_row = conn.execute(
            "SELECT slug FROM problems WHERE number > ? ORDER BY number ASC LIMIT 1",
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
            "constraints_md": str(row["constraints_md"]),
            "examples": json.loads(row["examples_json"] or "[]"),
            "hints": json.loads(row["hints_json"] or "[]"),
            "io_mode": str(row["io_mode"]),
            "time_limit_ms": int(row["time_limit_ms"]),
            "memory_limit_mb": int(row["memory_limit_mb"]),
            "topics": topics,
            "templates": templates,
            "sample_cases": sample_cases,
            "drafts": drafts,
            "notes_md": notes_md,
            "is_bookmarked": is_bookmarked,
            "status": p_status,
            "solved_languages": s_langs,
            "total_test_cases": total_cases,
            "prev_slug": str(prev_row["slug"]) if prev_row else None,
            "next_slug": str(next_row["slug"]) if next_row else None,
        }


# ---------------------------------------------------------------------------
# Code Execution: Run & Submit
# ---------------------------------------------------------------------------


@app.post("/api/execute/run", response_model=RunResponse)
def run_code(payload: RunRequest, request: Request) -> RunResponse:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        prob = conn.execute(
            "SELECT id, time_limit_ms, memory_limit_mb FROM problems WHERE id = ?",
            (payload.problem_id,),
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="Problem not found")

        tpl = conn.execute(
            "SELECT driver_code FROM problem_templates WHERE problem_id = ? AND language = ?",
            (payload.problem_id, payload.language),
        ).fetchone()
        driver_code = str(tpl["driver_code"]) if (tpl and tpl["driver_code"]) else None
        time_limit_ms = int(prob["time_limit_ms"])
        memory_limit_mb = int(prob["memory_limit_mb"] or 256)

        if payload.custom_cases is not None and len(payload.custom_cases) > 0:
            cases = [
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
                (payload.problem_id,),
            ).fetchall()
            cases = [
                CaseInput(
                    input_data=str(r["input_data"]),
                    expected_output=str(r["expected_output"]),
                    is_custom=False,
                )
                for r in sample_rows
            ]

    if not cases:
        raise HTTPException(status_code=400, detail="No test cases available to run.")

    summary = execute_code(
        language=payload.language,
        user_code=payload.code,
        cases=cases,
        driver_code=driver_code,
        time_limit_ms=time_limit_ms,
        stop_on_first_failure=False,
        memory_limit_mb=memory_limit_mb,
        require_sandbox=require_sandbox,
    )

    return RunResponse(
        status=summary.status,  # type: ignore[arg-type]
        runtime_ms=summary.runtime_ms,
        passed_cases=summary.passed_cases,
        total_cases=summary.total_cases,
        compile_error=summary.compile_error,
        cases=[
            CaseResultOut(
                case_index=c.case_index,
                status=c.status,  # type: ignore[arg-type]
                runtime_ms=c.runtime_ms,
                input_data=c.input_data,
                expected_output=c.expected_output,
                actual_output=c.actual_output,
                stderr=c.stderr,
                passed=c.passed,
                is_custom=c.is_custom,
            )
            for c in summary.cases
        ],
    )


@app.post("/api/execute/submit", response_model=SubmitResponse)
def submit_code(payload: SubmitRequest, request: Request) -> SubmitResponse:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        prob = conn.execute(
            "SELECT id, time_limit_ms, memory_limit_mb FROM problems WHERE id = ?",
            (payload.problem_id,),
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="Problem not found")

        tpl = conn.execute(
            "SELECT driver_code FROM problem_templates WHERE problem_id = ? AND language = ?",
            (payload.problem_id, payload.language),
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
            (payload.problem_id,),
        ).fetchall()

    if not tc_rows:
        raise HTTPException(
            status_code=400, detail="Problem has no test cases configured."
        )

    cases = [
        CaseInput(
            input_data=str(r["input_data"]),
            expected_output=str(r["expected_output"]),
            is_custom=False,
        )
        for r in tc_rows
    ]

    summary = execute_code(
        language=payload.language,
        user_code=payload.code,
        cases=cases,
        driver_code=driver_code,
        time_limit_ms=time_limit_ms,
        stop_on_first_failure=True,
        memory_limit_mb=memory_limit_mb,
        require_sandbox=require_sandbox,
    )

    failed_detail: FailedCaseDetail | None = None
    failed_case_json: str | None = None
    if summary.first_failed_case is not None:
        fc = summary.first_failed_case
        failed_detail = FailedCaseDetail(
            case_index=fc.case_index,
            input=fc.input_data,
            expected=fc.expected_output or "",
            actual=fc.actual_output,
            stdout=fc.actual_output,
            stderr=fc.stderr,
        )
        failed_case_json = json.dumps(failed_detail.model_dump(), ensure_ascii=False)

    now_local = datetime.now()
    today_local = now_local.date()
    today_iso = today_local.isoformat()
    submitted_at_str = now_local.strftime("%Y-%m-%d %H:%M:%S")

    with get_db() as conn:
        prior_accepted = conn.execute(
            """
            SELECT 1 FROM submissions
            WHERE profile_id = ? AND problem_id = ? AND status = 'Accepted'
            LIMIT 1
            """,
            (payload.profile_id, payload.problem_id),
        ).fetchone()
        prior_accepted_today = conn.execute(
            """
            SELECT 1 FROM submissions
            WHERE profile_id = ? AND problem_id = ? AND status = 'Accepted'
              AND substr(submitted_at, 1, 10) = ?
            LIMIT 1
            """,
            (payload.profile_id, payload.problem_id, today_iso),
        ).fetchone()

        cur = conn.execute(
            """
            INSERT INTO submissions (
                profile_id, problem_id, language, code, status,
                runtime_ms, passed_cases, total_cases, error_output,
                failed_case_json, submitted_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.profile_id,
                payload.problem_id,
                payload.language,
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
            track="dsa",
            problem_id=payload.problem_id,
            verdict=summary.status,
            submitted_at=submitted_at_str,
        )

    return SubmitResponse(
        submission_id=submission_id,
        status=summary.status,  # type: ignore[arg-type]
        runtime_ms=summary.runtime_ms,
        passed_cases=summary.passed_cases,
        total_cases=summary.total_cases,
        error_output=summary.error_output,
        failed_case=failed_detail,
        submitted_at=submitted_at_str,
        current_streak=current_streak,
        longest_streak=longest_streak,
        newly_solved=is_accepted and prior_accepted is None,
    )


# ---------------------------------------------------------------------------
# Drafts, Notes, Submissions
# ---------------------------------------------------------------------------


@app.put("/api/drafts")
def save_draft(payload: DraftSaveRequest) -> dict[str, Any]:
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            INSERT INTO user_drafts (profile_id, problem_id, language, code, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(profile_id, problem_id, language) DO UPDATE SET
                code = excluded.code,
                updated_at = excluded.updated_at
            """,
            (
                payload.profile_id,
                payload.problem_id,
                payload.language,
                payload.code,
                now_str,
            ),
        )
    return {"saved": True, "updated_at": now_str}


@app.put("/api/notes")
def save_notes(payload: NotesSaveRequest) -> dict[str, Any]:
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        existing = conn.execute(
            """
            SELECT notes_md, is_bookmarked
            FROM user_notes
            WHERE profile_id = ? AND problem_id = ?
            """,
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
            INSERT INTO user_notes (profile_id, problem_id, notes_md, is_bookmarked, updated_at)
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


@app.get("/api/submissions", response_model=list[SubmissionOut])
def list_submissions(
    profile_id: int | None = None,
    problem_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=500),
) -> list[SubmissionOut]:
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
            FROM submissions s
            JOIN problems p ON p.id = s.problem_id
            WHERE s.profile_id = ? {prob_clause}
            ORDER BY s.submitted_at DESC, s.id DESC
            LIMIT ?
            """,
            params,
        ).fetchall()

        results: list[SubmissionOut] = []
        for r in rows:
            failed = (
                json.loads(r["failed_case_json"]) if r["failed_case_json"] else None
            )
            results.append(
                SubmissionOut(
                    id=int(r["id"]),
                    profile_id=int(r["profile_id"]),
                    problem_id=int(r["problem_id"]),
                    problem_number=int(r["problem_number"]),
                    problem_slug=str(r["problem_slug"]),
                    problem_title=str(r["problem_title"]),
                    problem_difficulty=str(r["problem_difficulty"]),  # type: ignore[arg-type]
                    language=str(r["language"]),  # type: ignore[arg-type]
                    code=str(r["code"]),
                    status=str(r["status"]),  # type: ignore[arg-type]
                    runtime_ms=int(r["runtime_ms"]) if r["runtime_ms"] is not None else None,
                    passed_cases=int(r["passed_cases"]),
                    total_cases=int(r["total_cases"]),
                    error_output=r["error_output"],
                    failed_case=failed,
                    submitted_at=str(r["submitted_at"]),
                )
            )
        return results


# ---------------------------------------------------------------------------
# Admin Bulk Import
# ---------------------------------------------------------------------------


@app.post("/api/admin/import")
def admin_import_problems(
    payload: list[ImportProblemIn] | dict[str, Any] = Body(...),
) -> dict[str, Any]:
    if isinstance(payload, dict):
        raw_items = payload.get("problems")
        if not isinstance(raw_items, list):
            raise HTTPException(
                status_code=422,
                detail="Expected JSON array of problems or object with 'problems' list.",
            )
        validated = [ImportProblemIn.model_validate(item) for item in raw_items]
    else:
        validated = payload

    serialized = [item.model_dump() for item in validated]
    with get_db() as conn:
        result = import_problems_list(conn, serialized)
    return {"status": "ok", **result}


@app.post("/api/admin/import-shell")
def admin_import_shell_alias(
    payload: list[dict[str, Any]] | dict[str, Any] = Body(...),
    replace: bool = False,
) -> dict[str, Any]:
    return admin_import_shell_problems(payload=payload, replace=replace)


# ---------------------------------------------------------------------------
# Built Frontend SPA Serving (Single-Port Mode on 127.0.0.1)
# ---------------------------------------------------------------------------


def _get_frontend_dist_dir() -> Path:
    env_dist = os.environ.get("FOURSON_FRONTEND_DIST", "").strip()
    if env_dist:
        return Path(env_dist).expanduser().resolve()
    return (PROJECT_ROOT / "frontend" / "dist").resolve()


@app.get("/", include_in_schema=False)
@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend_spa(full_path: str = ""):
    """Serve built Vite static assets and React Router SPA fallback from the same port."""
    normalized = full_path.lstrip("/")
    if normalized == "api" or normalized.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found")

    dist_root = _get_frontend_dist_dir()
    index_file = dist_root / "index.html"
    if not index_file.is_file():
        return JSONResponse(
            status_code=503,
            content={
                "detail": (
                    "Frontend bundle not built yet. Run `make build` to serve the UI "
                    "from this port, or use `make start` for Vite dev mode."
                )
            },
        )

    if normalized:
        try:
            candidate = (dist_root / normalized).resolve()
            if candidate.is_relative_to(dist_root) and candidate.is_file():
                headers = (
                    {"Cache-Control": "public, max-age=31536000, immutable"}
                    if normalized.startswith("assets/")
                    else {"Cache-Control": "no-cache"}
                )
                media_type = (
                    "application/manifest+json"
                    if candidate.suffix == ".webmanifest"
                    else None
                )
                return FileResponse(candidate, headers=headers, media_type=media_type)
        except OSError:
            pass

        # Return real 404 for missing static asset requests rather than HTML
        if normalized.startswith("assets/"):
            raise HTTPException(status_code=404, detail="Static asset not found")

    return FileResponse(index_file, headers={"Cache-Control": "no-cache"})
