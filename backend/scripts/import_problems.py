"""Bulk problem importer CLI and reusable upsert helper for 4Son.

Usage:
    python -m backend.scripts.import_problems data/seed_sample.json [more.json ...]
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

# Allow invoking as a standalone script: python backend/scripts/import_problems.py ...
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import SUPPORTED_LANGUAGES, get_db, init_db  # noqa: E402

VALID_DIFFICULTIES = {"Easy", "Medium", "Hard"}
VALID_SOURCES = {"LeetCode", "HackerRank", "CodeChef"}
VALID_IO_MODES = {"stdio", "driver"}


def _clean_source_url(raw: str | None) -> str | None:
    """Normalize accidental markdown-formatted URLs like `[url](url)` into plain URLs."""
    if not raw:
        return None
    s = raw.strip()
    if s.startswith("[") and "](" in s and s.endswith(")"):
        return s.split("](", 1)[1][:-1].strip()
    return s


def upsert_problem(conn: sqlite3.Connection, item: dict[str, Any]) -> tuple[int, bool]:
    """Idempotently upsert a single problem record by slug.

    Returns (problem_id, created_bool).
    """
    slug = str(item["slug"]).strip()
    number = int(item["number"])
    title = str(item["title"]).strip()
    difficulty = str(item["difficulty"]).strip()
    source = str(item["source"]).strip()
    io_mode = str(item.get("io_mode", "stdio")).strip()

    if difficulty not in VALID_DIFFICULTIES:
        raise ValueError(f"Problem '{slug}': invalid difficulty '{difficulty}'")
    if source not in VALID_SOURCES:
        raise ValueError(f"Problem '{slug}': invalid source '{source}'")
    if io_mode not in VALID_IO_MODES:
        raise ValueError(f"Problem '{slug}': invalid io_mode '{io_mode}'")

    examples_json = json.dumps(item.get("examples", []), ensure_ascii=False)
    hints_json = json.dumps(item.get("hints", []), ensure_ascii=False)
    source_url = _clean_source_url(item.get("source_url"))
    time_limit_ms = int(item.get("time_limit_ms", 2000))
    memory_limit_mb = int(item.get("memory_limit_mb", 256))
    description_md = str(item["description_md"])
    constraints_md = str(item["constraints_md"])

    existing = conn.execute(
        "SELECT id FROM problems WHERE slug = ?", (slug,)
    ).fetchone()

    # Clear any number collision with a different slug by parking its number temporarily
    collision = conn.execute(
        "SELECT id FROM problems WHERE number = ? AND slug != ?",
        (number, slug),
    ).fetchone()
    if collision:
        min_num = conn.execute("SELECT COALESCE(MIN(number), 0) FROM problems").fetchone()[0]
        parked = min(0, int(min_num)) - 1
        conn.execute("UPDATE problems SET number = ? WHERE id = ?", (parked, int(collision["id"])))

    if existing:
        problem_id = int(existing["id"])
        created = False
        # Avoid UNIQUE conflict on number if re-numbering an existing problem
        conn.execute(
            """
            UPDATE problems
            SET number = ?, title = ?, difficulty = ?, source = ?, source_url = ?,
                description_md = ?, constraints_md = ?, examples_json = ?, hints_json = ?,
                io_mode = ?, time_limit_ms = ?, memory_limit_mb = ?
            WHERE id = ?
            """,
            (
                number,
                title,
                difficulty,
                source,
                source_url,
                description_md,
                constraints_md,
                examples_json,
                hints_json,
                io_mode,
                time_limit_ms,
                memory_limit_mb,
                problem_id,
            ),
        )
    else:
        cursor = conn.execute(
            """
            INSERT INTO problems (
                number, slug, title, difficulty, source, source_url,
                description_md, constraints_md, examples_json, hints_json,
                io_mode, time_limit_ms, memory_limit_mb
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                number,
                slug,
                title,
                difficulty,
                source,
                source_url,
                description_md,
                constraints_md,
                examples_json,
                hints_json,
                io_mode,
                time_limit_ms,
                memory_limit_mb,
            ),
        )
        problem_id = int(cursor.lastrowid)
        created = True

    # Sync topics
    conn.execute("DELETE FROM problem_topics WHERE problem_id = ?", (problem_id,))
    seen_topics: set[str] = set()
    for raw_topic in item.get("topics", []):
        topic_name = str(raw_topic).strip()
        if not topic_name or topic_name in seen_topics:
            continue
        seen_topics.add(topic_name)
        conn.execute("INSERT OR IGNORE INTO topics (name) VALUES (?)", (topic_name,))
        topic_row = conn.execute(
            "SELECT id FROM topics WHERE name = ?", (topic_name,)
        ).fetchone()
        conn.execute(
            "INSERT OR IGNORE INTO problem_topics (problem_id, topic_id) VALUES (?, ?)",
            (problem_id, int(topic_row["id"])),
        )

    # Sync templates for supported languages
    templates = item.get("templates", {})
    for lang, tpl in templates.items():
        if lang not in SUPPORTED_LANGUAGES:
            raise ValueError(
                f"Problem '{slug}': unsupported language '{lang}'. "
                f"Supported: {', '.join(SUPPORTED_LANGUAGES)}"
            )
        starter_code = str(tpl["starter_code"])
        driver_code = tpl.get("driver_code")
        reference_solution = tpl.get("reference_solution")
        conn.execute(
            """
            INSERT INTO problem_templates (
                problem_id, language, starter_code, driver_code, reference_solution
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(problem_id, language) DO UPDATE SET
                starter_code = excluded.starter_code,
                driver_code = excluded.driver_code,
                reference_solution = COALESCE(excluded.reference_solution, problem_templates.reference_solution)
            """,
            (problem_id, lang, starter_code, driver_code, reference_solution),
        )

    # Replace test cases atomically to keep order_index clean on re-import
    conn.execute("DELETE FROM test_cases WHERE problem_id = ?", (problem_id,))
    for idx, tc in enumerate(item.get("test_cases", [])):
        input_data = str(tc["input"])
        expected_output = str(tc["expected_output"])
        is_sample = 1 if tc.get("is_sample", False) else 0
        conn.execute(
            """
            INSERT INTO test_cases (problem_id, input_data, expected_output, is_sample, order_index)
            VALUES (?, ?, ?, ?, ?)
            """,
            (problem_id, input_data, expected_output, is_sample, idx),
        )

    return problem_id, created


def import_problems_list(
    conn: sqlite3.Connection,
    items: list[dict[str, Any]],
    *,
    replace: bool = False,
) -> dict[str, int]:
    """Upsert a list of problem dicts into SQLite, optionally replacing existing problems."""
    if replace:
        conn.execute("DELETE FROM problems")
        conn.execute("DELETE FROM topics")

    created_count = 0
    updated_count = 0
    for item in items:
        _, created = upsert_problem(conn, item)
        if created:
            created_count += 1
        else:
            updated_count += 1

    # Prune any orphaned topics left without problems
    conn.execute(
        "DELETE FROM topics WHERE id NOT IN (SELECT DISTINCT topic_id FROM problem_topics)"
    )

    return {
        "total": len(items),
        "created": created_count,
        "updated": updated_count,
    }


def import_file_with_conn(
    conn: sqlite3.Connection,
    file_path: Path,
    *,
    replace: bool = False,
) -> dict[str, int]:
    """Load JSON array from file_path and upsert into an open connection."""
    data = json.loads(file_path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{file_path}: expected top-level JSON array of problem objects")
    return import_problems_list(conn, data, replace=replace)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bulk import/upsert 4Son DSA problems from JSON files into SQLite."
    )
    parser.add_argument(
        "files",
        nargs="+",
        type=Path,
        help="One or more JSON files containing problem definitions.",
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
        help="Replace existing problems and topics cleanly before importing (preserves profiles).",
    )
    args = parser.parse_args(argv)

    db_path = init_db(db_path=args.db, seed_if_empty=False)
    totals = {"total": 0, "created": 0, "updated": 0}

    with get_db(db_path) as conn:
        for idx, file_path in enumerate(args.files):
            if not file_path.exists():
                print(f"Error: file not found: {file_path}", file=sys.stderr)
                return 1
            res = import_file_with_conn(conn, file_path, replace=(args.replace and idx == 0))
            totals["total"] += res["total"]
            totals["created"] += res["created"]
            totals["updated"] += res["updated"]
            print(
                f"Imported {file_path}: {res['total']} processed "
                f"({res['created']} created, {res['updated']} updated)"
            )

    print(
        f"Done -> {db_path}: {totals['total']} total "
        f"({totals['created']} created, {totals['updated']} updated)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
