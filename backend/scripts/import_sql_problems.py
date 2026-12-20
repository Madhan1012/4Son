"""Bulk SQL problem importer CLI and reusable upsert helper for 4Son.

Usage:
    python -m backend.scripts.import_sql_problems data/seed_sql_sample.json [--replace]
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
from backend.judge.sql_runner import (  # noqa: E402
    SqlCaseInput,
    execute_sql_query,
    introspect_schema,
)

VALID_DIFFICULTIES = {"Easy", "Medium", "Hard"}
VALID_SOURCES = {"LeetCode", "HackerRank", "CodeChef", "StrataScratch", "Custom"}
VALID_QUERY_MODES = {"select", "dml"}
DEFAULT_STARTER_SQL = "-- Write your SQLite query below.\n"


def _clean_source_url(raw: str | None) -> str | None:
    if not raw:
        return None
    s = raw.strip()
    if s.startswith("[") and "](" in s and s.endswith(")"):
        return s.split("](", 1)[1][:-1].strip()
    return s


def upsert_sql_problem(conn: sqlite3.Connection, item: dict[str, Any]) -> tuple[int, bool]:
    """Idempotently upsert a single SQL problem record by slug."""
    slug = str(item["slug"]).strip()
    number = int(item["number"])
    title = str(item["title"]).strip()
    difficulty = str(item["difficulty"]).strip()
    source = str(item.get("source", "LeetCode")).strip()
    query_mode = str(item.get("query_mode", "select")).strip()

    if difficulty not in VALID_DIFFICULTIES:
        raise ValueError(f"SQL problem '{slug}': invalid difficulty '{difficulty}'")
    if source not in VALID_SOURCES:
        raise ValueError(f"SQL problem '{slug}': invalid source '{source}'")
    if query_mode not in VALID_QUERY_MODES:
        raise ValueError(f"SQL problem '{slug}': invalid query_mode '{query_mode}'")

    schema_sql = str(item["schema_sql"])
    schema_meta = item.get("schema_meta")
    if not schema_meta:
        schema_meta = introspect_schema(schema_sql)

    description_md = str(item["description_md"])
    source_url = _clean_source_url(item.get("source_url"))
    examples_json = json.dumps(item.get("examples", []), ensure_ascii=False)
    hints_json = json.dumps(item.get("hints", []), ensure_ascii=False)
    schema_meta_json = json.dumps(schema_meta, ensure_ascii=False)
    starter_sql = str(item.get("starter_sql") or DEFAULT_STARTER_SQL)
    reference_sql = item.get("reference_sql")
    order_sensitive = 1 if item.get("order_sensitive", False) else 0
    verify_sql = item.get("verify_sql")
    time_limit_ms = int(item.get("time_limit_ms", 2000))

    existing = conn.execute(
        "SELECT id FROM sql_problems WHERE slug = ?", (slug,)
    ).fetchone()

    collision = conn.execute(
        "SELECT id FROM sql_problems WHERE number = ? AND slug != ?",
        (number, slug),
    ).fetchone()
    if collision:
        min_num = conn.execute(
            "SELECT COALESCE(MIN(number), 0) FROM sql_problems"
        ).fetchone()[0]
        parked = min(0, int(min_num)) - 1
        conn.execute(
            "UPDATE sql_problems SET number = ? WHERE id = ?",
            (parked, int(collision["id"])),
        )

    if existing:
        problem_id = int(existing["id"])
        created = False
        conn.execute(
            """
            UPDATE sql_problems
            SET number = ?, title = ?, difficulty = ?, source = ?, source_url = ?,
                description_md = ?, schema_sql = ?, schema_meta_json = ?,
                examples_json = ?, hints_json = ?, starter_sql = ?,
                reference_sql = COALESCE(?, reference_sql),
                order_sensitive = ?, query_mode = ?, verify_sql = ?, time_limit_ms = ?
            WHERE id = ?
            """,
            (
                number,
                title,
                difficulty,
                source,
                source_url,
                description_md,
                schema_sql,
                schema_meta_json,
                examples_json,
                hints_json,
                starter_sql,
                reference_sql,
                order_sensitive,
                query_mode,
                verify_sql,
                time_limit_ms,
                problem_id,
            ),
        )
    else:
        cur = conn.execute(
            """
            INSERT INTO sql_problems (
                number, slug, title, difficulty, source, source_url,
                description_md, schema_sql, schema_meta_json, examples_json,
                hints_json, starter_sql, reference_sql, order_sensitive,
                query_mode, verify_sql, time_limit_ms
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                number,
                slug,
                title,
                difficulty,
                source,
                source_url,
                description_md,
                schema_sql,
                schema_meta_json,
                examples_json,
                hints_json,
                starter_sql,
                reference_sql,
                order_sensitive,
                query_mode,
                verify_sql,
                time_limit_ms,
            ),
        )
        problem_id = int(cur.lastrowid)
        created = True

    # Sync SQL topics
    conn.execute("DELETE FROM sql_problem_topics WHERE problem_id = ?", (problem_id,))
    seen_topics: set[str] = set()
    for raw_topic in item.get("topics", []):
        tname = str(raw_topic).strip()
        if not tname or tname in seen_topics:
            continue
        seen_topics.add(tname)
        conn.execute("INSERT OR IGNORE INTO sql_topics (name) VALUES (?)", (tname,))
        trow = conn.execute(
            "SELECT id FROM sql_topics WHERE name = ?", (tname,)
        ).fetchone()
        conn.execute(
            "INSERT OR IGNORE INTO sql_problem_topics (problem_id, topic_id) VALUES (?, ?)",
            (problem_id, int(trow["id"])),
        )

    # Sync SQL test cases (auto-derive expected output from reference_sql if omitted)
    conn.execute("DELETE FROM sql_test_cases WHERE problem_id = ?", (problem_id,))
    for idx, tc in enumerate(item.get("test_cases", [])):
        case_name = str(tc.get("case_name") or f"Case {idx + 1}")
        seed_sql = str(tc["seed_sql"])
        exp_cols = tc.get("expected_columns")
        exp_rows = tc.get("expected_rows")
        is_sample = 1 if tc.get("is_sample", False) else 0

        if (exp_cols is None or exp_rows is None) and reference_sql:
            derived = execute_sql_query(
                schema_sql=schema_sql,
                user_sql=str(reference_sql),
                cases=[SqlCaseInput(case_name=case_name, seed_sql=seed_sql)],
                order_sensitive=bool(order_sensitive),
                query_mode=query_mode,
                verify_sql=verify_sql,
                time_limit_ms=time_limit_ms,
            )
            if derived.status != "Accepted" or not derived.cases:
                raise ValueError(
                    f"SQL problem '{slug}' case '{case_name}': failed deriving expected rows "
                    f"from reference_sql: {derived.error_output}"
                )
            exp_cols = derived.cases[0].actual_columns
            exp_rows = derived.cases[0].actual_rows

        if exp_cols is None or exp_rows is None:
            raise ValueError(
                f"SQL problem '{slug}' case '{case_name}': missing expected_columns/expected_rows "
                f"(and no reference_sql provided to derive them)"
            )

        conn.execute(
            """
            INSERT INTO sql_test_cases (
                problem_id, case_name, seed_sql, expected_columns_json,
                expected_rows_json, is_sample, order_index
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                problem_id,
                case_name,
                seed_sql,
                json.dumps(exp_cols, ensure_ascii=False),
                json.dumps(exp_rows, ensure_ascii=False),
                is_sample,
                idx,
            ),
        )

    return problem_id, created


def import_sql_problems_list(
    conn: sqlite3.Connection,
    items: list[dict[str, Any]],
    *,
    replace: bool = False,
) -> dict[str, int]:
    """Upsert a list of SQL problem dicts into SQLite."""
    if replace:
        conn.execute("DELETE FROM sql_problems")
        conn.execute("DELETE FROM sql_topics")

    created_count = 0
    updated_count = 0
    for item in items:
        _, created = upsert_sql_problem(conn, item)
        if created:
            created_count += 1
        else:
            updated_count += 1

    conn.execute(
        "DELETE FROM sql_topics WHERE id NOT IN (SELECT DISTINCT topic_id FROM sql_problem_topics)"
    )

    return {
        "total": len(items),
        "created": created_count,
        "updated": updated_count,
    }


def import_sql_file_with_conn(
    conn: sqlite3.Connection,
    file_path: Path,
    *,
    replace: bool = False,
) -> dict[str, int]:
    data = json.loads(file_path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{file_path}: expected top-level JSON array of SQL problem objects")
    return import_sql_problems_list(conn, data, replace=replace)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bulk import/upsert 4Son case-based SQL problems from JSON into SQLite."
    )
    parser.add_argument(
        "files",
        nargs="+",
        type=Path,
        help="One or more JSON files containing SQL problem definitions.",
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
        help="Replace existing SQL problems and SQL topics cleanly before importing.",
    )
    args = parser.parse_args(argv)

    db_path = init_db(db_path=args.db, seed_if_empty=False, seed_sql_if_empty=False)
    totals = {"total": 0, "created": 0, "updated": 0}

    with get_db(db_path) as conn:
        for idx, file_path in enumerate(args.files):
            if not file_path.exists():
                print(f"Error: file not found: {file_path}", file=sys.stderr)
                return 1
            res = import_sql_file_with_conn(
                conn, file_path, replace=(args.replace and idx == 0)
            )
            totals["total"] += res["total"]
            totals["created"] += res["created"]
            totals["updated"] += res["updated"]
            print(
                f"Imported SQL {file_path}: {res['total']} processed "
                f"({res['created']} created, {res['updated']} updated)"
            )

    print(
        f"Done -> {db_path}: {totals['total']} total "
        f"({totals['created']} created, {totals['updated']} updated)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
