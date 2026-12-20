"""Bulk Bash & Git problem importer CLI and reusable upsert helper for 4Son.

Usage:
    python -m backend.scripts.import_shell_problems data/seed_shell_sample.json [--replace]
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import get_db, init_db  # noqa: E402

VALID_TRACKS = {"bash", "git"}
VALID_DIFFICULTIES = {"Easy", "Medium", "Hard"}
VALID_GRADE_MODES = {"stdout", "workspace", "both"}


def upsert_shell_problem(
    conn: sqlite3.Connection, item: dict[str, Any]
) -> tuple[int, bool]:
    """Idempotently upsert a single Bash or Git problem record by slug."""
    slug = str(item["slug"]).strip()
    track = str(item["track"]).strip().lower()
    number = int(item["number"])
    title = str(item["title"]).strip()
    difficulty = str(item["difficulty"]).strip()
    source = str(item.get("source", "4Son Original")).strip() or "4Son Original"
    source_url = item.get("source_url")
    grade_mode = str(item.get("grade_mode", "stdout")).strip().lower()

    if track not in VALID_TRACKS:
        raise ValueError(f"Shell problem '{slug}': invalid track '{track}'")
    if difficulty not in VALID_DIFFICULTIES:
        raise ValueError(f"Shell problem '{slug}': invalid difficulty '{difficulty}'")
    if grade_mode not in VALID_GRADE_MODES:
        raise ValueError(f"Shell problem '{slug}': invalid grade_mode '{grade_mode}'")

    stdout_order_sensitive = 1 if item.get("stdout_order_sensitive", True) else 0
    expected_exit_code = int(item.get("expected_exit_code", 0))
    allow_nonzero_user_exit = 1 if item.get("allow_nonzero_user_exit", False) else 0
    time_limit_ms = int(item.get("time_limit_ms", 3000))
    description_md = str(item["description_md"])
    constraints_md = str(item.get("constraints_md", ""))

    constraints_obj = item.get("constraints")
    if constraints_obj is None:
        raw_json = item.get("constraints_json")
        constraints_json = (
            raw_json
            if isinstance(raw_json, str)
            else json.dumps(raw_json or {}, ensure_ascii=False)
        )
    else:
        constraints_json = json.dumps(constraints_obj, ensure_ascii=False)

    examples_json = json.dumps(item.get("examples", []), ensure_ascii=False)
    hints_json = json.dumps(item.get("hints", []), ensure_ascii=False)
    starter_code = str(
        item.get("starter_code")
        or (
            "#!/usr/bin/env bash\n# Write your Bash solution below.\n"
            if track == "bash"
            else "# Write the Git CLI commands to run inside the workspace root.\n"
        )
    )
    reference_solution = str(item.get("reference_solution", ""))

    existing = conn.execute(
        "SELECT id FROM shell_problems WHERE slug = ?", (slug,)
    ).fetchone()

    collision = conn.execute(
        "SELECT id FROM shell_problems WHERE track = ? AND number = ? AND slug != ?",
        (track, number, slug),
    ).fetchone()
    if collision:
        min_num = conn.execute(
            "SELECT COALESCE(MIN(number), 0) FROM shell_problems WHERE track = ?",
            (track,),
        ).fetchone()[0]
        parked = min(0, int(min_num)) - 1
        conn.execute(
            "UPDATE shell_problems SET number = ? WHERE id = ?",
            (parked, int(collision["id"])),
        )

    if existing:
        problem_id = int(existing["id"])
        created = False
        conn.execute(
            """
            UPDATE shell_problems
            SET track = ?, number = ?, title = ?, difficulty = ?, source = ?,
                source_url = ?, grade_mode = ?, stdout_order_sensitive = ?,
                expected_exit_code = ?, allow_nonzero_user_exit = ?,
                time_limit_ms = ?, description_md = ?, constraints_md = ?,
                constraints_json = ?, examples_json = ?, hints_json = ?,
                starter_code = ?, reference_solution = ?
            WHERE id = ?
            """,
            (
                track,
                number,
                title,
                difficulty,
                source,
                source_url,
                grade_mode,
                stdout_order_sensitive,
                expected_exit_code,
                allow_nonzero_user_exit,
                time_limit_ms,
                description_md,
                constraints_md,
                constraints_json,
                examples_json,
                hints_json,
                starter_code,
                reference_solution,
                problem_id,
            ),
        )
    else:
        cur = conn.execute(
            """
            INSERT INTO shell_problems (
                track, number, slug, title, difficulty, source, source_url,
                grade_mode, stdout_order_sensitive, expected_exit_code,
                allow_nonzero_user_exit, time_limit_ms, description_md,
                constraints_md, constraints_json, examples_json, hints_json,
                starter_code, reference_solution
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                track,
                number,
                slug,
                title,
                difficulty,
                source,
                source_url,
                grade_mode,
                stdout_order_sensitive,
                expected_exit_code,
                allow_nonzero_user_exit,
                time_limit_ms,
                description_md,
                constraints_md,
                constraints_json,
                examples_json,
                hints_json,
                starter_code,
                reference_solution,
            ),
        )
        problem_id = int(cur.lastrowid)
        created = True

    # Sync track-scoped topics
    conn.execute("DELETE FROM shell_problem_topics WHERE problem_id = ?", (problem_id,))
    seen_topics: set[str] = set()
    for raw_topic in item.get("topics", []):
        tname = str(raw_topic).strip()
        if not tname or tname in seen_topics:
            continue
        seen_topics.add(tname)
        conn.execute(
            "INSERT OR IGNORE INTO shell_topics (track, name) VALUES (?, ?)",
            (track, tname),
        )
        trow = conn.execute(
            "SELECT id FROM shell_topics WHERE track = ? AND name = ?",
            (track, tname),
        ).fetchone()
        conn.execute(
            "INSERT OR IGNORE INTO shell_problem_topics (problem_id, topic_id) VALUES (?, ?)",
            (problem_id, int(trow["id"])),
        )

    # Sync test cases
    conn.execute("DELETE FROM shell_test_cases WHERE problem_id = ?", (problem_id,))
    for idx, tc in enumerate(item.get("test_cases", [])):
        conn.execute(
            """
            INSERT INTO shell_test_cases (
                problem_id, case_name, setup_sh, stdin_data, expected_stdout,
                verify_sh, is_sample, order_index
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                problem_id,
                str(tc.get("case_name") or f"Case {idx + 1}"),
                str(tc.get("setup_sh") or ""),
                tc.get("stdin_data"),
                tc.get("expected_stdout"),
                tc.get("verify_sh"),
                1 if tc.get("is_sample", False) else 0,
                idx,
            ),
        )

    return problem_id, created


def import_shell_problems_list(
    conn: sqlite3.Connection,
    items: list[dict[str, Any]],
    *,
    replace: bool = False,
    replaced_tracks: set[str] | None = None,
) -> dict[str, int]:
    """Upsert a list of Bash/Git problem dicts into SQLite."""
    if replace:
        already = replaced_tracks if replaced_tracks is not None else set()
        tracks_in_batch = {
            str(it.get("track", "")).strip().lower()
            for it in items
            if str(it.get("track", "")).strip().lower() in VALID_TRACKS
        } - already
        if tracks_in_batch:
            placeholders = ",".join("?" for _ in tracks_in_batch)
            conn.execute(
                f"DELETE FROM shell_problems WHERE track IN ({placeholders})",
                tuple(tracks_in_batch),
            )
            conn.execute(
                f"DELETE FROM shell_topics WHERE track IN ({placeholders})",
                tuple(tracks_in_batch),
            )
            already.update(tracks_in_batch)

    created_count = 0
    updated_count = 0
    for item in items:
        _, created = upsert_shell_problem(conn, item)
        if created:
            created_count += 1
        else:
            updated_count += 1

    conn.execute(
        "DELETE FROM shell_topics WHERE id NOT IN (SELECT DISTINCT topic_id FROM shell_problem_topics)"
    )

    return {
        "total": len(items),
        "created": created_count,
        "updated": updated_count,
    }


def import_shell_file_with_conn(
    conn: sqlite3.Connection,
    file_path: Path,
    *,
    replace: bool = False,
    replaced_tracks: set[str] | None = None,
) -> dict[str, int]:
    data = json.loads(file_path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(
            f"{file_path}: expected top-level JSON array of Bash/Git problem objects"
        )
    return import_shell_problems_list(
        conn, data, replace=replace, replaced_tracks=replaced_tracks
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bulk import/upsert 4Son Bash & Git problems from JSON into SQLite."
    )
    parser.add_argument(
        "files",
        nargs="+",
        type=Path,
        help="One or more JSON files containing Bash/Git problem definitions.",
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="Optional path to SQLite DB (defaults to data/4son.db).",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace existing problems for the tracks present in the first JSON file.",
    )
    args = parser.parse_args(argv)

    db_path = init_db(
        db_path=args.db,
        seed_if_empty=False,
        seed_sql_if_empty=False,
        seed_sd_if_empty=False,
        seed_shell_if_empty=False,
    )
    totals = {"total": 0, "created": 0, "updated": 0}

    with get_db(db_path) as conn:
        replaced_tracks: set[str] = set()
        for file_path in args.files:
            if not file_path.exists():
                print(f"Error: file not found: {file_path}", file=sys.stderr)
                return 1
            res = import_shell_file_with_conn(
                conn,
                file_path,
                replace=args.replace,
                replaced_tracks=replaced_tracks,
            )
            totals["total"] += res["total"]
            totals["created"] += res["created"]
            totals["updated"] += res["updated"]
            print(
                f"Imported Shell {file_path}: {res['total']} processed "
                f"({res['created']} created, {res['updated']} updated)"
            )

    print(
        f"Done -> {db_path}: {totals['total']} total "
        f"({totals['created']} created, {totals['updated']} updated)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
