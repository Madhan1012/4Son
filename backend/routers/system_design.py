"""Dedicated FastAPI router for 4Son's System Design section (/api/system-design/*)."""

from __future__ import annotations

import json
import random
import sqlite3
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Body, HTTPException, Query, Request
from pydantic import BaseModel, Field

from backend.database import SUPPORTED_LANGUAGES, get_db
from backend.judge import CaseInput, execute_code
from backend.models import CaseResultOut, CustomTestCase, FailedCaseDetail, Language, RunResponse, SubmitResponse
from backend.scripts.import_system_design import import_sd_problems_list
from backend.learning import record_srs_submission
from backend.security import require_sandbox_for_request
from backend.stats import record_submission_activity

SD_TARGET_CAPACITY = 20

router = APIRouter(prefix="/api/system-design", tags=["system-design"])

Readiness = Literal["Needs Review", "Solid", "Interview Ready"]


class SdDraftRequest(BaseModel):
    profile_id: int
    problem_id: int
    doc_md: str | None = None
    diagram_json: str | None = None
    whiteboard_json: str | None = None
    rubric_checks: list[str] | None = None


class SdCodeDraftRequest(BaseModel):
    profile_id: int
    problem_id: int
    language: Language
    code: str


class SdNotesRequest(BaseModel):
    profile_id: int
    problem_id: int
    notes_md: str | None = None
    is_bookmarked: bool | None = None


class SdAttemptRequest(BaseModel):
    profile_id: int
    problem_id: int
    doc_md: str = ""
    diagram_json: str = ""
    whiteboard_json: str = ""
    rubric_checks: list[str] = Field(default_factory=list)
    readiness: Readiness = "Solid"
    duration_sec: int = 0
    completed: bool = True


class SdRunRequest(BaseModel):
    profile_id: int
    problem_id: int
    language: Language
    code: str
    custom_cases: list[CustomTestCase] | None = None


class SdSubmitCodeRequest(BaseModel):
    profile_id: int
    problem_id: int
    language: Language
    code: str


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


def _load_sd_status_maps(
    conn: sqlite3.Connection, profile_id: int
) -> tuple[
    set[int],
    dict[int, list[str]],
    set[int],
    set[int],
    dict[int, list[str]],
    dict[int, str],
]:
    """Return (completed_design_ids, solved_langs, attempted_ids, bookmarked_ids, rubric_checks_map, latest_readiness_map)."""
    completed_design = {
        int(r["problem_id"])
        for r in conn.execute(
            "SELECT DISTINCT problem_id FROM sd_attempts WHERE profile_id = ? AND completed = 1",
            (profile_id,),
        ).fetchall()
    }

    solved_langs: dict[int, list[str]] = {}
    for r in conn.execute(
        """
        SELECT DISTINCT problem_id, language
        FROM sd_code_submissions
        WHERE profile_id = ? AND status = 'Accepted'
        """,
        (profile_id,),
    ).fetchall():
        pid = int(r["problem_id"])
        solved_langs.setdefault(pid, []).append(str(r["language"]))

    lang_order = {lang: i for i, lang in enumerate(SUPPORTED_LANGUAGES)}
    for pid in solved_langs:
        solved_langs[pid].sort(key=lambda l: lang_order.get(l, 99))

    attempted: set[int] = set(completed_design) | set(solved_langs.keys())
    for tbl in ("sd_attempts", "sd_code_submissions", "sd_drafts", "sd_code_drafts"):
        for r in conn.execute(
            f"SELECT DISTINCT problem_id FROM {tbl} WHERE profile_id = ?",
            (profile_id,),
        ).fetchall():
            attempted.add(int(r["problem_id"]))

    bookmarked = {
        int(r["problem_id"])
        for r in conn.execute(
            "SELECT problem_id FROM sd_notes WHERE profile_id = ? AND is_bookmarked = 1",
            (profile_id,),
        ).fetchall()
    }

    rubric_checks_map: dict[int, list[str]] = {}
    for r in conn.execute(
        "SELECT problem_id, rubric_checks_json FROM sd_drafts WHERE profile_id = ?",
        (profile_id,),
    ).fetchall():
        try:
            checks = json.loads(r["rubric_checks_json"] or "[]")
            if isinstance(checks, list):
                rubric_checks_map[int(r["problem_id"])] = [str(c) for c in checks]
        except Exception:
            pass

    latest_readiness: dict[int, str] = {}
    for r in conn.execute(
        """
        SELECT problem_id, readiness
        FROM sd_attempts
        WHERE profile_id = ?
        ORDER BY submitted_at DESC, id DESC
        """,
        (profile_id,),
    ).fetchall():
        pid = int(r["problem_id"])
        if pid not in latest_readiness:
            latest_readiness[pid] = str(r["readiness"])

    return (
        completed_design,
        solved_langs,
        attempted,
        bookmarked,
        rubric_checks_map,
        latest_readiness,
    )


@router.get("/problems")
def list_sd_problems(
    difficulty: str | None = None,
    domain: str | None = None,
    topic: str | None = None,
    status: str | None = None,
    search: str | None = None,
    profile_id: int | None = None,
    bookmarked: bool | None = None,
) -> dict[str, Any]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        (
            completed_design,
            solved_langs_map,
            attempted_set,
            bookmarked_set,
            rubric_checks_map,
            latest_readiness_map,
        ) = _load_sd_status_maps(conn, pid)

        prob_rows = conn.execute(
            """
            SELECT id, number, slug, title, difficulty, domains_json, summary,
                   scale_specs_json, rubric_json
            FROM sd_problems
            ORDER BY number ASC
            """
        ).fetchall()

        topic_links = conn.execute(
            """
            SELECT pt.problem_id, t.name
            FROM sd_problem_topics pt
            JOIN sd_topics t ON t.id = pt.topic_id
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
            if prob_id in completed_design or prob_id in solved_langs_map:
                entry["solved"] += 1

        domain_counts: dict[str, dict[str, int]] = {}
        counts = {"Total": 0, "Easy": 0, "Medium": 0, "Hard": 0}
        solved_counts = {"Total": 0, "Easy": 0, "Medium": 0, "Hard": 0}
        filtered: list[dict[str, Any]] = []
        search_lower = search.strip().lower() if search else None

        for row in prob_rows:
            prob_id = int(row["id"])
            diff = str(row["difficulty"])
            domains: list[str] = json.loads(row["domains_json"] or "[]")
            p_topics = topics_by_prob.get(prob_id, [])
            s_langs = solved_langs_map.get(prob_id, [])
            design_done = prob_id in completed_design
            is_solved = design_done or len(s_langs) > 0

            if is_solved:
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

            for dname in domains:
                d_entry = domain_counts.setdefault(dname, {"count": 0, "solved": 0})
                d_entry["count"] += 1
                if p_status == "Solved":
                    d_entry["solved"] += 1

            if difficulty and diff.lower() != difficulty.lower():
                continue
            if domain and domain.lower() not in [d.lower() for d in domains]:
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
                haystack = (
                    f"{row['number']} {row['title']} {row['slug']} {row['summary']} "
                    f"{' '.join(domains)} {' '.join(p_topics)}"
                ).lower()
                if search_lower not in haystack:
                    continue

            rubric_items = json.loads(row["rubric_json"] or "[]")
            checked_ids = set(rubric_checks_map.get(prob_id, []))
            valid_ids = {str(item.get("id", "")) for item in rubric_items}
            checked_cnt = len(checked_ids & valid_ids)

            filtered.append(
                {
                    "id": prob_id,
                    "number": int(row["number"]),
                    "slug": str(row["slug"]),
                    "title": str(row["title"]),
                    "difficulty": diff,
                    "domains": domains,
                    "summary": str(row["summary"]),
                    "scale_specs": json.loads(row["scale_specs_json"] or "[]"),
                    "topics": p_topics,
                    "status": p_status,
                    "design_completed": design_done,
                    "solved_languages": s_langs,
                    "rubric_checked": checked_cnt,
                    "rubric_total": len(rubric_items),
                    "readiness": latest_readiness_map.get(prob_id),
                    "is_bookmarked": is_bm,
                }
            )

        topic_summary = [
            {"name": name, "count": info["count"], "solved": info["solved"]}
            for name, info in sorted(
                topic_counts.items(), key=lambda kv: (-kv[1]["count"], kv[0])
            )
        ]
        domain_summary = [
            {"name": name, "count": info["count"], "solved": info["solved"]}
            for name, info in sorted(
                domain_counts.items(), key=lambda kv: (-kv[1]["count"], kv[0])
            )
        ]

        return {
            "problems": filtered,
            "total_count": len(filtered),
            "counts": counts,
            "solved_counts": solved_counts,
            "total_target": max(SD_TARGET_CAPACITY, counts["Total"]),
            "domains": domain_summary,
            "topics": topic_summary,
        }


@router.get("/problems/random")
def get_random_sd_problem(
    profile_id: int | None = None,
    difficulty: str | None = None,
    domain: str | None = None,
    topic: str | None = None,
    prefer_unsolved: bool = True,
) -> dict[str, Any]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        completed_design, solved_langs_map, *_ = _load_sd_status_maps(conn, pid)
        solved_ids = completed_design | set(solved_langs_map.keys())

        clauses: list[str] = []
        params: list[Any] = []
        if difficulty:
            clauses.append("p.difficulty = ?")
            params.append(difficulty)
        if topic:
            clauses.append(
                """
                EXISTS (
                    SELECT 1 FROM sd_problem_topics pt
                    JOIN sd_topics t ON t.id = pt.topic_id
                    WHERE pt.problem_id = p.id AND t.name = ?
                )
                """
            )
            params.append(topic)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = conn.execute(
            f"SELECT p.id, p.number, p.slug, p.title, p.difficulty, p.domains_json FROM sd_problems p {where_sql}",
            params,
        ).fetchall()

        candidates = list(rows)
        if domain:
            d_low = domain.lower()
            candidates = [
                r
                for r in candidates
                if d_low in [d.lower() for d in json.loads(r["domains_json"] or "[]")]
            ]

        if not candidates:
            raise HTTPException(
                status_code=404,
                detail="No system design problems match the selected filters.",
            )

        if prefer_unsolved:
            unsolved = [r for r in candidates if int(r["id"]) not in solved_ids]
            if unsolved:
                candidates = unsolved

        chosen = random.choice(candidates)
        return {
            "id": int(chosen["id"]),
            "number": int(chosen["number"]),
            "slug": str(chosen["slug"]),
            "title": str(chosen["title"]),
            "difficulty": str(chosen["difficulty"]),
        }


@router.get("/problems/{slug}")
def get_sd_problem_detail(
    slug: str,
    profile_id: int | None = None,
) -> dict[str, Any]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        row = conn.execute(
            "SELECT * FROM sd_problems WHERE slug = ?", (slug,)
        ).fetchone()
        if not row:
            raise HTTPException(
                status_code=404, detail=f"System design problem '{slug}' not found"
            )

        prob_id = int(row["id"])
        prob_num = int(row["number"])

        topics = [
            str(r["name"])
            for r in conn.execute(
                """
                SELECT t.name
                FROM sd_problem_topics pt
                JOIN sd_topics t ON t.id = pt.topic_id
                WHERE pt.problem_id = ?
                ORDER BY t.name ASC
                """,
                (prob_id,),
            ).fetchall()
        ]

        templates: dict[str, Any] = {}
        for r in conn.execute(
            "SELECT language, starter_code FROM sd_templates WHERE problem_id = ?",
            (prob_id,),
        ).fetchall():
            lang = str(r["language"])
            templates[lang] = {
                "language": lang,
                "starter_code": str(r["starter_code"]),
                "has_driver": False,
            }

        sample_rows = conn.execute(
            """
            SELECT id, case_name, input_data, expected_output, is_sample, order_index
            FROM sd_test_cases
            WHERE problem_id = ? AND is_sample = 1
            ORDER BY order_index ASC, id ASC
            """,
            (prob_id,),
        ).fetchall()
        sample_cases = [
            {
                "id": int(r["id"]),
                "case_name": str(r["case_name"]),
                "input_data": str(r["input_data"]),
                "expected_output": str(r["expected_output"]),
                "is_sample": True,
                "order_index": int(r["order_index"]),
            }
            for r in sample_rows
        ]
        total_cases = int(
            conn.execute(
                "SELECT COUNT(*) FROM sd_test_cases WHERE problem_id = ?", (prob_id,)
            ).fetchone()[0]
        )

        draft_row = conn.execute(
            """
            SELECT doc_md, diagram_json, whiteboard_json, rubric_checks_json
            FROM sd_drafts
            WHERE profile_id = ? AND problem_id = ?
            """,
            (pid, prob_id),
        ).fetchone()

        draft = {
            "doc_md": str(draft_row["doc_md"]) if draft_row else None,
            "diagram_json": str(draft_row["diagram_json"]) if draft_row else None,
            "whiteboard_json": str(draft_row["whiteboard_json"]) if draft_row else None,
            "rubric_checks": json.loads(draft_row["rubric_checks_json"] or "[]")
            if draft_row
            else [],
        }

        code_drafts = {
            str(r["language"]): str(r["code"])
            for r in conn.execute(
                """
                SELECT language, code
                FROM sd_code_drafts
                WHERE profile_id = ? AND problem_id = ?
                """,
                (pid, prob_id),
            ).fetchall()
        }

        note_row = conn.execute(
            "SELECT notes_md, is_bookmarked FROM sd_notes WHERE profile_id = ? AND problem_id = ?",
            (pid, prob_id),
        ).fetchone()
        notes_md = str(note_row["notes_md"]) if note_row else ""
        is_bookmarked = bool(note_row["is_bookmarked"]) if note_row else False

        (
            completed_design,
            solved_langs_map,
            attempted_set,
            _,
            _,
            latest_readiness_map,
        ) = _load_sd_status_maps(conn, pid)
        s_langs = solved_langs_map.get(prob_id, [])
        design_done = prob_id in completed_design
        if design_done or s_langs:
            p_status = "Solved"
        elif prob_id in attempted_set:
            p_status = "Attempted"
        else:
            p_status = "Todo"

        prev_row = conn.execute(
            "SELECT slug FROM sd_problems WHERE number < ? ORDER BY number DESC LIMIT 1",
            (prob_num,),
        ).fetchone()
        next_row = conn.execute(
            "SELECT slug FROM sd_problems WHERE number > ? ORDER BY number ASC LIMIT 1",
            (prob_num,),
        ).fetchone()

        return {
            "id": prob_id,
            "number": prob_num,
            "slug": str(row["slug"]),
            "title": str(row["title"]),
            "difficulty": str(row["difficulty"]),
            "domains": json.loads(row["domains_json"] or "[]"),
            "summary": str(row["summary"]),
            "scale_specs": json.loads(row["scale_specs_json"] or "[]"),
            "description_md": str(row["description_md"]),
            "requirements": json.loads(
                row["requirements_json"] or '{"functional":[],"non_functional":[]}'
            ),
            "core_focus": json.loads(row["core_focus_json"] or "[]"),
            "curveball_md": str(row["curveball_md"]),
            "mermaid_overview": str(row["mermaid_overview"]),
            "mermaid_reference": str(row["mermaid_reference"]),
            "reference_md": str(row["reference_md"]),
            "hints": json.loads(row["hints_json"] or "[]"),
            "rubric": json.loads(row["rubric_json"] or "[]"),
            "starter_doc_md": str(row["starter_doc_md"]),
            "starter_diagram": json.loads(row["starter_diagram_json"] or "{}"),
            "code_prompt_md": str(row["code_prompt_md"]),
            "time_limit_ms": int(row["time_limit_ms"]),
            "topics": topics,
            "templates": templates,
            "sample_cases": sample_cases,
            "total_test_cases": total_cases,
            "draft": draft,
            "code_drafts": code_drafts,
            "notes_md": notes_md,
            "is_bookmarked": is_bookmarked,
            "status": p_status,
            "design_completed": design_done,
            "solved_languages": s_langs,
            "latest_readiness": latest_readiness_map.get(prob_id),
            "prev_slug": str(prev_row["slug"]) if prev_row else None,
            "next_slug": str(next_row["slug"]) if next_row else None,
        }


@router.put("/drafts")
def save_sd_draft(payload: SdDraftRequest) -> dict[str, Any]:
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        existing = conn.execute(
            """
            SELECT doc_md, diagram_json, whiteboard_json, rubric_checks_json
            FROM sd_drafts
            WHERE profile_id = ? AND problem_id = ?
            """,
            (payload.profile_id, payload.problem_id),
        ).fetchone()

        doc_md = (
            payload.doc_md
            if payload.doc_md is not None
            else (str(existing["doc_md"]) if existing else "")
        )
        diagram_json = (
            payload.diagram_json
            if payload.diagram_json is not None
            else (str(existing["diagram_json"]) if existing else "")
        )
        whiteboard_json = (
            payload.whiteboard_json
            if payload.whiteboard_json is not None
            else (str(existing["whiteboard_json"]) if existing else "")
        )
        rubric_checks_json = (
            json.dumps(payload.rubric_checks, ensure_ascii=False)
            if payload.rubric_checks is not None
            else (str(existing["rubric_checks_json"]) if existing else "[]")
        )
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            INSERT INTO sd_drafts (
                profile_id, problem_id, doc_md, diagram_json, whiteboard_json,
                rubric_checks_json, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(profile_id, problem_id) DO UPDATE SET
                doc_md = excluded.doc_md,
                diagram_json = excluded.diagram_json,
                whiteboard_json = excluded.whiteboard_json,
                rubric_checks_json = excluded.rubric_checks_json,
                updated_at = excluded.updated_at
            """,
            (
                payload.profile_id,
                payload.problem_id,
                doc_md,
                diagram_json,
                whiteboard_json,
                rubric_checks_json,
                now_str,
            ),
        )
    return {"saved": True, "updated_at": now_str}


@router.put("/code-drafts")
def save_sd_code_draft(payload: SdCodeDraftRequest) -> dict[str, Any]:
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            INSERT INTO sd_code_drafts (profile_id, problem_id, language, code, updated_at)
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


@router.put("/notes")
def save_sd_notes(payload: SdNotesRequest) -> dict[str, Any]:
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        existing = conn.execute(
            "SELECT notes_md, is_bookmarked FROM sd_notes WHERE profile_id = ? AND problem_id = ?",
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
            INSERT INTO sd_notes (profile_id, problem_id, notes_md, is_bookmarked, updated_at)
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


@router.post("/attempts")
def record_sd_attempt(payload: SdAttemptRequest) -> dict[str, Any]:
    now_local = datetime.now()
    today_local = now_local.date()
    today_iso = today_local.isoformat()
    submitted_at_str = now_local.strftime("%Y-%m-%d %H:%M:%S")

    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        prob = conn.execute(
            "SELECT id, rubric_json FROM sd_problems WHERE id = ?",
            (payload.problem_id,),
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="System design problem not found")

        rubric_items = json.loads(prob["rubric_json"] or "[]")
        valid_ids = {str(r.get("id", "")) for r in rubric_items}
        checked_clean = [c for c in dict.fromkeys(payload.rubric_checks) if c in valid_ids]
        checked_count = len(checked_clean)
        total_checks = len(rubric_items)
        checks_json = json.dumps(checked_clean, ensure_ascii=False)

        prior_completed = conn.execute(
            """
            SELECT 1 FROM sd_attempts
            WHERE profile_id = ? AND problem_id = ? AND completed = 1
            LIMIT 1
            """,
            (payload.profile_id, payload.problem_id),
        ).fetchone()
        prior_completed_today = conn.execute(
            """
            SELECT 1 FROM sd_attempts
            WHERE profile_id = ? AND problem_id = ? AND completed = 1
              AND substr(submitted_at, 1, 10) = ?
            LIMIT 1
            """,
            (payload.profile_id, payload.problem_id, today_iso),
        ).fetchone()

        cur = conn.execute(
            """
            INSERT INTO sd_attempts (
                profile_id, problem_id, doc_md, diagram_json, whiteboard_json,
                rubric_checks_json, checked_count, total_checks, readiness,
                duration_sec, completed, submitted_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.profile_id,
                payload.problem_id,
                payload.doc_md,
                payload.diagram_json,
                payload.whiteboard_json,
                checks_json,
                checked_count,
                total_checks,
                payload.readiness,
                max(0, payload.duration_sec),
                1 if payload.completed else 0,
                submitted_at_str,
            ),
        )
        attempt_id = int(cur.lastrowid)

        # Keep latest draft synchronized with saved snapshot
        conn.execute(
            """
            INSERT INTO sd_drafts (
                profile_id, problem_id, doc_md, diagram_json, whiteboard_json,
                rubric_checks_json, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(profile_id, problem_id) DO UPDATE SET
                doc_md = excluded.doc_md,
                diagram_json = excluded.diagram_json,
                whiteboard_json = excluded.whiteboard_json,
                rubric_checks_json = excluded.rubric_checks_json,
                updated_at = excluded.updated_at
            """,
            (
                payload.profile_id,
                payload.problem_id,
                payload.doc_md,
                payload.diagram_json,
                payload.whiteboard_json,
                checks_json,
                submitted_at_str,
            ),
        )

        current_streak, longest_streak = record_submission_activity(
            conn=conn,
            profile_id=payload.profile_id,
            problem_id=payload.problem_id,
            is_accepted=payload.completed,
            solved_today_already=bool(prior_completed_today),
            today=today_local,
        )
        record_srs_submission(
            conn,
            profile_id=payload.profile_id,
            track="sd",
            problem_id=payload.problem_id,
            verdict="Accepted" if payload.completed else "Attempted",
            submitted_at=submitted_at_str,
        )

    return {
        "attempt_id": attempt_id,
        "checked_count": checked_count,
        "total_checks": total_checks,
        "readiness": payload.readiness,
        "completed": payload.completed,
        "submitted_at": submitted_at_str,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "newly_completed": payload.completed and prior_completed is None,
    }


@router.get("/attempts")
def list_sd_attempts(
    profile_id: int | None = None,
    problem_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=500),
) -> list[dict[str, Any]]:
    with get_db() as conn:
        pid = _resolve_profile_id(conn, profile_id)
        params: list[Any] = [pid]
        prob_clause = ""
        if problem_id is not None:
            prob_clause = "AND a.problem_id = ?"
            params.append(problem_id)
        params.append(limit)

        rows = conn.execute(
            f"""
            SELECT
                a.*,
                p.number AS problem_number,
                p.slug AS problem_slug,
                p.title AS problem_title,
                p.difficulty AS problem_difficulty,
                p.domains_json AS problem_domains_json
            FROM sd_attempts a
            JOIN sd_problems p ON p.id = a.problem_id
            WHERE a.profile_id = ? {prob_clause}
            ORDER BY a.submitted_at DESC, a.id DESC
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
                "problem_domains": json.loads(r["problem_domains_json"] or "[]"),
                "doc_md": str(r["doc_md"]),
                "diagram_json": str(r["diagram_json"]),
                "whiteboard_json": str(r["whiteboard_json"]),
                "rubric_checks": json.loads(r["rubric_checks_json"] or "[]"),
                "checked_count": int(r["checked_count"]),
                "total_checks": int(r["total_checks"]),
                "readiness": str(r["readiness"]),
                "duration_sec": int(r["duration_sec"]),
                "completed": bool(r["completed"]),
                "submitted_at": str(r["submitted_at"]),
            }
            for r in rows
        ]


# ---------------------------------------------------------------------------
# 4-Language Component Lab Execution (Python, C, Rust, Java)
# ---------------------------------------------------------------------------


@router.post("/execute/run", response_model=RunResponse)
def run_sd_code(payload: SdRunRequest, request: Request) -> RunResponse:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        prob = conn.execute(
            "SELECT id, time_limit_ms FROM sd_problems WHERE id = ?",
            (payload.problem_id,),
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="System design problem not found")

        time_limit_ms = int(prob["time_limit_ms"])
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
                FROM sd_test_cases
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
        driver_code=None,
        time_limit_ms=time_limit_ms,
        stop_on_first_failure=False,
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


@router.post("/execute/submit", response_model=SubmitResponse)
def submit_sd_code(payload: SdSubmitCodeRequest, request: Request) -> SubmitResponse:
    require_sandbox = require_sandbox_for_request(request)
    with get_db() as conn:
        _resolve_profile_id(conn, payload.profile_id)
        prob = conn.execute(
            "SELECT id, time_limit_ms FROM sd_problems WHERE id = ?",
            (payload.problem_id,),
        ).fetchone()
        if not prob:
            raise HTTPException(status_code=404, detail="System design problem not found")

        time_limit_ms = int(prob["time_limit_ms"])
        tc_rows = conn.execute(
            """
            SELECT input_data, expected_output
            FROM sd_test_cases
            WHERE problem_id = ?
            ORDER BY order_index ASC, id ASC
            """,
            (payload.problem_id,),
        ).fetchall()

    if not tc_rows:
        raise HTTPException(
            status_code=400, detail="System design problem has no test cases configured."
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
        driver_code=None,
        time_limit_ms=time_limit_ms,
        stop_on_first_failure=True,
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
            SELECT 1 FROM sd_code_submissions
            WHERE profile_id = ? AND problem_id = ? AND status = 'Accepted'
            LIMIT 1
            """,
            (payload.profile_id, payload.problem_id),
        ).fetchone()
        prior_accepted_today = conn.execute(
            """
            SELECT 1 FROM sd_code_submissions
            WHERE profile_id = ? AND problem_id = ? AND status = 'Accepted'
              AND substr(submitted_at, 1, 10) = ?
            LIMIT 1
            """,
            (payload.profile_id, payload.problem_id, today_iso),
        ).fetchone()

        cur = conn.execute(
            """
            INSERT INTO sd_code_submissions (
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
            track="sd",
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


@router.get("/submissions")
def list_sd_code_submissions(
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
            FROM sd_code_submissions s
            JOIN sd_problems p ON p.id = s.problem_id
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
                "language": str(r["language"]),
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


@router.post("/admin/import")
def admin_import_sd_problems(
    payload: list[dict[str, Any]] | dict[str, Any] = Body(...),
    replace: bool = False,
) -> dict[str, Any]:
    if isinstance(payload, dict):
        raw_items = payload.get("problems")
        if not isinstance(raw_items, list):
            raise HTTPException(
                status_code=422,
                detail="Expected JSON array of system design problems or object with 'problems' list.",
            )
        items = raw_items
    else:
        items = payload

    with get_db() as conn:
        result = import_sd_problems_list(conn, items, replace=replace)
    return {"status": "ok", **result}
