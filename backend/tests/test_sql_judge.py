"""Unit tests for 4Son's isolated local SQLite execution judge."""

from __future__ import annotations

import json
from pathlib import Path

from backend.judge import (
    SqlCaseInput,
    detect_sqlite_engine,
    execute_sql_query,
    introspect_schema,
)

SQL_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sql_sample.json"


def test_detect_sqlite_engine() -> None:
    info = detect_sqlite_engine()
    assert info["available"] is True
    assert "SQLite" in info["version"]


def test_all_sql_seed_reference_solutions_pass() -> None:
    problems = json.loads(SQL_SEED_PATH.read_text(encoding="utf-8"))
    assert len(problems) == 6
    for p in problems:
        cases = [
            SqlCaseInput(
                case_name=tc["case_name"],
                seed_sql=tc["seed_sql"],
                expected_columns=tc["expected_columns"],
                expected_rows=tc["expected_rows"],
            )
            for tc in p["test_cases"]
        ]
        res = execute_sql_query(
            schema_sql=p["schema_sql"],
            user_sql=p["reference_sql"],
            cases=cases,
            order_sensitive=bool(p["order_sensitive"]),
            query_mode=p["query_mode"],
            time_limit_ms=p["time_limit_ms"],
            stop_on_first_failure=True,
        )
        assert res.status == "Accepted", f"SQL #{p['number']} {p['slug']} failed: {res}"
        assert res.passed_cases == len(cases)


def test_sql_order_sensitivity_and_wrong_answer() -> None:
    schema = "CREATE TABLE T (id INTEGER, name TEXT);"
    seed = "INSERT INTO T VALUES (1, 'B'), (2, 'A');"
    case = SqlCaseInput("c1", seed, ["id", "name"], [[2, "A"], [1, "B"]])

    # Order-insensitive passes even when order differs
    res_any = execute_sql_query(schema, "SELECT id, name FROM T ORDER BY id ASC;", [case], order_sensitive=False)
    assert res_any.status == "Accepted"

    # Order-sensitive fails when order differs
    res_strict = execute_sql_query(schema, "SELECT id, name FROM T ORDER BY id ASC;", [case], order_sensitive=True)
    assert res_strict.status == "Wrong Answer"

    # Wrong column alias fails
    res_col = execute_sql_query(schema, "SELECT id AS x, name FROM T ORDER BY id DESC;", [case], order_sensitive=True)
    assert res_col.status == "Wrong Answer"


def test_sql_sandbox_authorizer_dml_and_tle() -> None:
    schema = "CREATE TABLE Items (id INTEGER PRIMARY KEY, email TEXT);"
    seed = "INSERT INTO Items VALUES (1, 'a@x.com'), (2, 'b@x.com'), (3, 'a@x.com');"
    case = SqlCaseInput("c1", seed, ["id", "email"], [[1, "a@x.com"], [2, "b@x.com"]])

    # Security: PRAGMA, ATTACH, and DELETE blocked in select mode
    for bad_sql in (
        "PRAGMA table_info(Items);",
        "ATTACH DATABASE ':memory:' AS other;",
        "DELETE FROM Items;",
        "-- only a comment",
    ):
        r = execute_sql_query(schema, bad_sql, [case], query_mode="select")
        assert r.status == "Runtime Error", f"Expected blocked/error for {bad_sql}: {r}"

    # DML mode allows DELETE and inspects via verify_sql
    dml_sql = "DELETE FROM Items WHERE id NOT IN (SELECT MIN(id) FROM Items GROUP BY email);"
    r_dml = execute_sql_query(
        schema,
        dml_sql,
        [case],
        query_mode="dml",
        verify_sql="SELECT id, email FROM Items ORDER BY id ASC;",
        order_sensitive=True,
    )
    assert r_dml.status == "Accepted"

    # Infinite recursive CTE triggers Time Limit Exceeded
    tle_sql = "WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM cnt) SELECT SUM(x) FROM cnt;"
    r_tle = execute_sql_query(schema, tle_sql, [case], time_limit_ms=250)
    assert r_tle.status == "Time Limit Exceeded"

    # Schema introspection
    meta = introspect_schema(schema)
    assert meta[0]["table"] == "Items"
    assert [c["name"] for c in meta[0]["columns"]] == ["id", "email"]


def test_sql_regexp_and_full_100_sql_bank() -> None:
    full_path = Path(__file__).resolve().parent.parent.parent / "data" / "4son_100_sql_problems.json"
    if not full_path.exists():
        return
    problems = json.loads(full_path.read_text(encoding="utf-8"))
    assert len(problems) == 100
    for p in problems:
        cases = [
            SqlCaseInput(
                case_name=tc.get("case_name") or f"Case {i + 1}",
                seed_sql=tc["seed_sql"],
                expected_columns=tc["expected_columns"],
                expected_rows=tc["expected_rows"],
            )
            for i, tc in enumerate(p["test_cases"])
        ]
        res = execute_sql_query(
            schema_sql=p["schema_sql"],
            user_sql=p["reference_sql"],
            cases=cases,
            order_sensitive=bool(p.get("order_sensitive", False)),
            query_mode=p.get("query_mode", "select"),
            verify_sql=p.get("verify_sql"),
            time_limit_ms=int(p.get("time_limit_ms", 2000)),
            stop_on_first_failure=True,
        )
        assert res.status == "Accepted", f"SQL #{p['number']} {p['slug']} failed: {res}"
        assert res.passed_cases == len(cases)

