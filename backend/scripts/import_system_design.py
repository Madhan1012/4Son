"""Bulk System Design problem importer CLI and reusable upsert helper for 4Son.

Usage:
    python -m backend.scripts.import_system_design data/4son_system_design_20.json [--replace]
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

from backend.database import SUPPORTED_LANGUAGES, get_db, init_db  # noqa: E402

VALID_DIFFICULTIES = {"Easy", "Medium", "Hard"}


def upsert_sd_problem(conn: sqlite3.Connection, item: dict[str, Any]) -> tuple[int, bool]:
    """Idempotently upsert a single System Design problem record by slug."""
    slug = str(item["slug"]).strip()
    number = int(item["number"])
    title = str(item["title"]).strip()
    difficulty = str(item["difficulty"]).strip()
    if difficulty not in VALID_DIFFICULTIES:
        raise ValueError(f"SD problem '{slug}': invalid difficulty '{difficulty}'")

    domains_json = json.dumps(item.get("domains", []), ensure_ascii=False)
    summary = str(item.get("summary", "")).strip()
    scale_specs_json = json.dumps(item.get("scale_specs", []), ensure_ascii=False)
    description_md = str(item["description_md"])
    requirements_json = json.dumps(
        item.get("requirements", {"functional": [], "non_functional": []}),
        ensure_ascii=False,
    )
    core_focus_json = json.dumps(item.get("core_focus", []), ensure_ascii=False)
    curveball_md = str(item.get("curveball_md", ""))
    mermaid_overview = str(item.get("mermaid_overview", ""))
    mermaid_reference = str(item.get("mermaid_reference", ""))
    reference_md = str(item.get("reference_md", ""))
    hints_json = json.dumps(item.get("hints", []), ensure_ascii=False)
    rubric_json = json.dumps(item.get("rubric", []), ensure_ascii=False)
    starter_doc_md = str(item.get("starter_doc_md", ""))
    starter_diagram_json = json.dumps(item.get("starter_diagram", {}), ensure_ascii=False)
    code_prompt_md = str(item.get("code_prompt_md", ""))
    time_limit_ms = int(item.get("time_limit_ms", 2000))

    existing = conn.execute(
        "SELECT id FROM sd_problems WHERE slug = ?", (slug,)
    ).fetchone()

    collision = conn.execute(
        "SELECT id FROM sd_problems WHERE number = ? AND slug != ?",
        (number, slug),
    ).fetchone()
    if collision:
        min_num = conn.execute(
            "SELECT COALESCE(MIN(number), 0) FROM sd_problems"
        ).fetchone()[0]
        parked = min(0, int(min_num)) - 1
        conn.execute(
            "UPDATE sd_problems SET number = ? WHERE id = ?",
            (parked, int(collision["id"])),
        )

    if existing:
        problem_id = int(existing["id"])
        created = False
        conn.execute(
            """
            UPDATE sd_problems
            SET number = ?, title = ?, difficulty = ?, domains_json = ?, summary = ?,
                scale_specs_json = ?, description_md = ?, requirements_json = ?,
                core_focus_json = ?, curveball_md = ?, mermaid_overview = ?,
                mermaid_reference = ?, reference_md = ?, hints_json = ?,
                rubric_json = ?, starter_doc_md = ?, starter_diagram_json = ?,
                code_prompt_md = ?, time_limit_ms = ?
            WHERE id = ?
            """,
            (
                number,
                title,
                difficulty,
                domains_json,
                summary,
                scale_specs_json,
                description_md,
                requirements_json,
                core_focus_json,
                curveball_md,
                mermaid_overview,
                mermaid_reference,
                reference_md,
                hints_json,
                rubric_json,
                starter_doc_md,
                starter_diagram_json,
                code_prompt_md,
                time_limit_ms,
                problem_id,
            ),
        )
    else:
        cur = conn.execute(
            """
            INSERT INTO sd_problems (
                number, slug, title, difficulty, domains_json, summary,
                scale_specs_json, description_md, requirements_json,
                core_focus_json, curveball_md, mermaid_overview,
                mermaid_reference, reference_md, hints_json, rubric_json,
                starter_doc_md, starter_diagram_json, code_prompt_md, time_limit_ms
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                number,
                slug,
                title,
                difficulty,
                domains_json,
                summary,
                scale_specs_json,
                description_md,
                requirements_json,
                core_focus_json,
                curveball_md,
                mermaid_overview,
                mermaid_reference,
                reference_md,
                hints_json,
                rubric_json,
                starter_doc_md,
                starter_diagram_json,
                code_prompt_md,
                time_limit_ms,
            ),
        )
        problem_id = int(cur.lastrowid)
        created = True

    # Sync topics (include both fine-grained topics and domain tags for filtering)
    conn.execute("DELETE FROM sd_problem_topics WHERE problem_id = ?", (problem_id,))
    seen_topics: set[str] = set()
    for raw_topic in list(item.get("topics", [])):
        tname = str(raw_topic).strip()
        if not tname or tname in seen_topics:
            continue
        seen_topics.add(tname)
        conn.execute("INSERT OR IGNORE INTO sd_topics (name) VALUES (?)", (tname,))
        trow = conn.execute(
            "SELECT id FROM sd_topics WHERE name = ?", (tname,)
        ).fetchone()
        conn.execute(
            "INSERT OR IGNORE INTO sd_problem_topics (problem_id, topic_id) VALUES (?, ?)",
            (problem_id, int(trow["id"])),
        )

    # Sync 4-language templates
    templates = item.get("templates", {})
    for lang in SUPPORTED_LANGUAGES:
        tpl = templates.get(lang)
        if not tpl:
            continue
        starter = str(tpl.get("starter_code", ""))
        conn.execute(
            """
            INSERT INTO sd_templates (problem_id, language, starter_code)
            VALUES (?, ?, ?)
            ON CONFLICT(problem_id, language) DO UPDATE SET
                starter_code = excluded.starter_code
            """,
            (problem_id, lang, starter),
        )

    # Sync test cases
    conn.execute("DELETE FROM sd_test_cases WHERE problem_id = ?", (problem_id,))
    for idx, tc in enumerate(item.get("test_cases", [])):
        conn.execute(
            """
            INSERT INTO sd_test_cases (
                problem_id, case_name, input_data, expected_output, is_sample, order_index
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                problem_id,
                str(tc.get("case_name") or f"Case {idx + 1}"),
                str(tc["input_data"]),
                str(tc["expected_output"]),
                1 if tc.get("is_sample", False) else 0,
                idx,
            ),
        )

    return problem_id, created


def import_sd_problems_list(
    conn: sqlite3.Connection,
    items: list[dict[str, Any]],
    *,
    replace: bool = False,
) -> dict[str, int]:
    if replace:
        conn.execute("DELETE FROM sd_problems")
        conn.execute("DELETE FROM sd_topics")

    created_count = 0
    updated_count = 0
    for item in items:
        _, created = upsert_sd_problem(conn, item)
        if created:
            created_count += 1
        else:
            updated_count += 1

    conn.execute(
        "DELETE FROM sd_topics WHERE id NOT IN (SELECT DISTINCT topic_id FROM sd_problem_topics)"
    )

    return {
        "total": len(items),
        "created": created_count,
        "updated": updated_count,
    }


def import_sd_file_with_conn(
    conn: sqlite3.Connection,
    file_path: Path,
    *,
    replace: bool = False,
) -> dict[str, int]:
    data = json.loads(file_path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{file_path}: expected top-level JSON array of system design problems")
    return import_sd_problems_list(conn, data, replace=replace)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Bulk import/upsert 4Son System Design problems from JSON into SQLite."
    )
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--replace", action="store_true")
    args = parser.parse_args(argv)

    db_path = init_db(
        db_path=args.db,
        seed_if_empty=False,
        seed_sql_if_empty=False,
        seed_sd_if_empty=False,
    )
    totals = {"total": 0, "created": 0, "updated": 0}
    with get_db(db_path) as conn:
        for idx, file_path in enumerate(args.files):
            if not file_path.exists():
                print(f"Error: file not found: {file_path}", file=sys.stderr)
                return 1
            res = import_sd_file_with_conn(
                conn, file_path, replace=(args.replace and idx == 0)
            )
            totals["total"] += res["total"]
            totals["created"] += res["created"]
            totals["updated"] += res["updated"]
            print(
                f"Imported SD {file_path}: {res['total']} processed "
                f"({res['created']} created, {res['updated']} updated)"
            )

    print(
        f"Done -> {db_path}: {totals['total']} total "
        f"({totals['created']} created, {totals['updated']} updated)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
