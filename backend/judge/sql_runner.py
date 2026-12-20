"""Isolated in-memory SQLite execution judge for case-based SQL problems."""

from __future__ import annotations

import functools
import math
import re
import sqlite3
import time
from dataclasses import dataclass, field
from typing import Any

MAX_RESULT_ROWS = 5000
MAX_PREVIEW_ROWS = 100
PROGRESS_CHECK_INTERVAL = 10_000
FLOAT_EPSILON = 1e-6


@dataclass
class SqlCaseInput:
    case_name: str
    seed_sql: str
    expected_columns: list[str] | None = None
    expected_rows: list[list[Any]] | None = None
    is_custom: bool = False


@dataclass
class SqlTableSnapshot:
    table: str
    columns: list[str]
    rows: list[list[Any]]
    truncated: bool = False


@dataclass
class SqlCaseOutcome:
    case_index: int
    case_name: str
    status: str  # Accepted | Wrong Answer | Time Limit Exceeded | Runtime Error
    runtime_ms: int
    seed_sql: str
    input_tables: list[SqlTableSnapshot]
    expected_columns: list[str] | None
    expected_rows: list[list[Any]] | None
    actual_columns: list[str]
    actual_rows: list[list[Any]]
    error: str = ""
    passed: bool | None = None
    is_custom: bool = False
    truncated: bool = False


@dataclass
class SqlExecutionSummary:
    status: str  # Accepted | Wrong Answer | Time Limit Exceeded | Runtime Error
    runtime_ms: int
    passed_cases: int
    total_cases: int
    error_output: str | None = None
    cases: list[SqlCaseOutcome] = field(default_factory=list)
    first_failed_case: SqlCaseOutcome | None = None


@functools.lru_cache(maxsize=128)
def _compile_regex(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern)


def _sqlite_regexp(pattern: Any, value: Any) -> bool:
    if pattern is None or value is None:
        return False
    return _compile_regex(str(pattern)).search(str(value)) is not None


def _open_memory_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.create_function("regexp", 2, _sqlite_regexp)
    return conn


def detect_sqlite_engine() -> dict[str, Any]:
    """Report built-in local SQLite engine version for UI health display."""
    return {
        "engine": "sqlite3",
        "label": "SQLite (Built-in)",
        "available": True,
        "version": f"SQLite {sqlite3.sqlite_version}",
    }


def _strip_sql_comments(sql: str) -> str:
    """Check whether query contains executable SQL beyond comments and whitespace."""
    out: list[str] = []
    i = 0
    n = len(sql)
    while i < n:
        if sql[i : i + 2] == "--":
            nl = sql.find("\n", i)
            i = n if nl == -1 else nl + 1
        elif sql[i : i + 2] == "/*":
            end = sql.find("*/", i + 2)
            i = n if end == -1 else end + 2
        else:
            out.append(sql[i])
            i += 1
    return "".join(out).strip()


def _normalize_cell_for_json(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, bytes):
        return val.decode("utf-8", errors="replace")
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            return str(val)
        # Keep clean floats (e.g., 12.500000000000002 -> 12.5)
        rounded = round(val, 6)
        if abs(rounded - round(rounded)) < FLOAT_EPSILON and abs(val - round(val)) < FLOAT_EPSILON:
            return round(val, 6)
        return rounded
    return val


def _canonical_cell(val: Any) -> tuple[int, Any]:
    """Deterministic type-tagged value for sorting and comparison."""
    if val is None:
        return (0, "")
    if isinstance(val, bool):
        return (1, float(int(val)))
    if isinstance(val, (int, float)):
        return (1, round(float(val), 6))
    return (2, str(val))


def _cells_equal(a: Any, b: Any) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if isinstance(a, bool):
        a = int(a)
    if isinstance(b, bool):
        b = int(b)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= FLOAT_EPSILON
    return str(a) == str(b)


def _rows_equal(row_a: list[Any], row_b: list[Any]) -> bool:
    if len(row_a) != len(row_b):
        return False
    return all(_cells_equal(x, y) for x, y in zip(row_a, row_b))


def compare_results(
    actual_cols: list[str],
    actual_rows: list[list[Any]],
    expected_cols: list[str],
    expected_rows: list[list[Any]],
    *,
    order_sensitive: bool = False,
) -> bool:
    """Compare SQL query columns (case-insensitive) and rows (with optional ordering)."""
    norm_act_cols = [c.strip().lower() for c in actual_cols]
    norm_exp_cols = [c.strip().lower() for c in expected_cols]
    if norm_act_cols != norm_exp_cols:
        return False
    if len(actual_rows) != len(expected_rows):
        return False

    if order_sensitive:
        return all(_rows_equal(a, b) for a, b in zip(actual_rows, expected_rows))

    sorted_actual = sorted(actual_rows, key=lambda r: [_canonical_cell(v) for v in r])
    sorted_expected = sorted(expected_rows, key=lambda r: [_canonical_cell(v) for v in r])
    return all(_rows_equal(a, b) for a, b in zip(sorted_actual, sorted_expected))


def introspect_schema(schema_sql: str) -> list[dict[str, Any]]:
    """Run schema_sql in an isolated in-memory DB and extract table/column metadata."""
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(schema_sql)
        tables = conn.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
            ORDER BY rowid ASC
            """
        ).fetchall()
        meta: list[dict[str, Any]] = []
        for (tbl_name,) in tables:
            cols = conn.execute(f'PRAGMA table_info("{tbl_name}")').fetchall()
            meta.append(
                {
                    "table": str(tbl_name),
                    "columns": [
                        {
                            "name": str(c[1]),
                            "type": str(c[2] or "TEXT"),
                            "pk": bool(c[5]),
                        }
                        for c in cols
                    ],
                }
            )
        return meta
    finally:
        conn.close()


def _snapshot_tables(conn: sqlite3.Connection) -> list[SqlTableSnapshot]:
    """Capture current contents of all user tables in the in-memory DB."""
    tables = conn.execute(
        """
        SELECT name FROM sqlite_master
        WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
        ORDER BY rowid ASC
        """
    ).fetchall()
    snaps: list[SqlTableSnapshot] = []
    for (tbl_name,) in tables:
        cur = conn.execute(f'SELECT * FROM "{tbl_name}" LIMIT ?', (MAX_PREVIEW_ROWS + 1,))
        cols = [d[0] for d in (cur.description or [])]
        raw_rows = cur.fetchall()
        truncated = len(raw_rows) > MAX_PREVIEW_ROWS
        rows = [
            [_normalize_cell_for_json(v) for v in r]
            for r in raw_rows[:MAX_PREVIEW_ROWS]
        ]
        snaps.append(
            SqlTableSnapshot(
                table=str(tbl_name),
                columns=cols,
                rows=rows,
                truncated=truncated,
            )
        )
    return snaps


def preview_case_tables(schema_sql: str, seed_sql: str) -> list[dict[str, Any]]:
    """Build input table previews for a test case."""
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(schema_sql)
        if seed_sql.strip():
            conn.executescript(seed_sql)
        snaps = _snapshot_tables(conn)
        return [
            {
                "table": s.table,
                "columns": s.columns,
                "rows": s.rows,
                "truncated": s.truncated,
            }
            for s in snaps
        ]
    except sqlite3.Error:
        return []
    finally:
        conn.close()


def _make_authorizer(query_mode: str):
    """Build a strict SQLite authorizer blocking ATTACH, PRAGMA, and unwanted mutations."""
    allowed_select = {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
        getattr(sqlite3, "SQLITE_RECURSIVE", 33),
    }
    allowed_dml = allowed_select | {
        sqlite3.SQLITE_INSERT,
        sqlite3.SQLITE_UPDATE,
        sqlite3.SQLITE_DELETE,
        sqlite3.SQLITE_TRANSACTION,
        sqlite3.SQLITE_SAVEPOINT,
    }
    allowed = allowed_dml if query_mode == "dml" else allowed_select

    def _auth(action: int, _arg1: Any, _arg2: Any, _dbname: Any, _source: Any) -> int:
        if action in allowed:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    return _auth


def _run_single_sql_case(
    idx: int,
    schema_sql: str,
    tc: SqlCaseInput,
    user_sql: str,
    *,
    order_sensitive: bool,
    query_mode: str,
    verify_sql: str | None,
    time_limit_ms: int,
) -> SqlCaseOutcome:
    conn = _open_memory_db()
    input_snaps: list[SqlTableSnapshot] = []
    try:
        conn.executescript(schema_sql)
        if tc.seed_sql.strip():
            conn.executescript(tc.seed_sql)
        input_snaps = _snapshot_tables(conn)

        cleaned = _strip_sql_comments(user_sql)
        if not cleaned:
            return SqlCaseOutcome(
                case_index=idx,
                case_name=tc.case_name,
                status="Runtime Error",
                runtime_ms=0,
                seed_sql=tc.seed_sql,
                input_tables=input_snaps,
                expected_columns=tc.expected_columns,
                expected_rows=tc.expected_rows,
                actual_columns=[],
                actual_rows=[],
                error="Query is empty. Write a valid SQLite query before running.",
                passed=False,
                is_custom=tc.is_custom,
            )

        # Strip optional trailing semicolon(s) so single-statement execute() works cleanly
        stmt = user_sql.strip()
        while stmt.endswith(";"):
            stmt = stmt[:-1].rstrip()

        deadline = time.perf_counter() + max(0.2, time_limit_ms / 1000.0)
        timed_out = False

        def _progress() -> int:
            nonlocal timed_out
            if time.perf_counter() > deadline:
                timed_out = True
                return 1
            return 0

        conn.set_progress_handler(_progress, PROGRESS_CHECK_INTERVAL)
        conn.set_authorizer(_make_authorizer(query_mode))

        start = time.perf_counter()
        try:
            cur = conn.execute(stmt)
            if query_mode == "dml":
                conn.commit()
                if verify_sql:
                    conn.set_authorizer(_make_authorizer("select"))
                    cur = conn.execute(verify_sql)
            cols = [d[0] for d in (cur.description or [])]
            raw_rows = cur.fetchmany(MAX_RESULT_ROWS + 1) if cur.description else []
            truncated = len(raw_rows) > MAX_RESULT_ROWS
            rows = [
                [_normalize_cell_for_json(v) for v in r]
                for r in raw_rows[:MAX_RESULT_ROWS]
            ]
        except sqlite3.OperationalError as exc:
            elapsed = max(1, int(round((time.perf_counter() - start) * 1000)))
            if timed_out or "interrupted" in str(exc).lower():
                return SqlCaseOutcome(
                    case_index=idx,
                    case_name=tc.case_name,
                    status="Time Limit Exceeded",
                    runtime_ms=elapsed,
                    seed_sql=tc.seed_sql,
                    input_tables=input_snaps,
                    expected_columns=tc.expected_columns,
                    expected_rows=tc.expected_rows,
                    actual_columns=[],
                    actual_rows=[],
                    error=f"Query exceeded {time_limit_ms} ms time limit.",
                    passed=False,
                    is_custom=tc.is_custom,
                )
            return SqlCaseOutcome(
                case_index=idx,
                case_name=tc.case_name,
                status="Runtime Error",
                runtime_ms=elapsed,
                seed_sql=tc.seed_sql,
                input_tables=input_snaps,
                expected_columns=tc.expected_columns,
                expected_rows=tc.expected_rows,
                actual_columns=[],
                actual_rows=[],
                error=str(exc),
                passed=False,
                is_custom=tc.is_custom,
            )
        except sqlite3.Error as exc:
            elapsed = max(1, int(round((time.perf_counter() - start) * 1000)))
            return SqlCaseOutcome(
                case_index=idx,
                case_name=tc.case_name,
                status="Runtime Error",
                runtime_ms=elapsed,
                seed_sql=tc.seed_sql,
                input_tables=input_snaps,
                expected_columns=tc.expected_columns,
                expected_rows=tc.expected_rows,
                actual_columns=[],
                actual_rows=[],
                error=str(exc),
                passed=False,
                is_custom=tc.is_custom,
            )
        finally:
            conn.set_authorizer(None)
            conn.set_progress_handler(None, 0)

        elapsed = max(1, int(round((time.perf_counter() - start) * 1000)))

        if tc.expected_columns is None or tc.expected_rows is None:
            return SqlCaseOutcome(
                case_index=idx,
                case_name=tc.case_name,
                status="Accepted",
                runtime_ms=elapsed,
                seed_sql=tc.seed_sql,
                input_tables=input_snaps,
                expected_columns=None,
                expected_rows=None,
                actual_columns=cols,
                actual_rows=rows,
                passed=None,
                is_custom=tc.is_custom,
                truncated=truncated,
            )

        matched = compare_results(
            cols,
            rows,
            tc.expected_columns,
            tc.expected_rows,
            order_sensitive=order_sensitive,
        )
        return SqlCaseOutcome(
            case_index=idx,
            case_name=tc.case_name,
            status="Accepted" if matched else "Wrong Answer",
            runtime_ms=elapsed,
            seed_sql=tc.seed_sql,
            input_tables=input_snaps,
            expected_columns=tc.expected_columns,
            expected_rows=tc.expected_rows,
            actual_columns=cols,
            actual_rows=rows,
            passed=matched,
            is_custom=tc.is_custom,
            truncated=truncated,
        )
    except sqlite3.Error as setup_exc:
        return SqlCaseOutcome(
            case_index=idx,
            case_name=tc.case_name,
            status="Runtime Error",
            runtime_ms=0,
            seed_sql=tc.seed_sql,
            input_tables=input_snaps,
            expected_columns=tc.expected_columns,
            expected_rows=tc.expected_rows,
            actual_columns=[],
            actual_rows=[],
            error=f"Test case setup error: {setup_exc}",
            passed=False,
            is_custom=tc.is_custom,
        )
    finally:
        conn.close()


def execute_sql_query(
    schema_sql: str,
    user_sql: str,
    cases: list[SqlCaseInput],
    *,
    order_sensitive: bool = False,
    query_mode: str = "select",
    verify_sql: str | None = None,
    time_limit_ms: int = 2000,
    stop_on_first_failure: bool = False,
) -> SqlExecutionSummary:
    """Execute a SQL query against all test cases in isolated in-memory SQLite databases."""
    outcomes: list[SqlCaseOutcome] = []
    passed_cases = 0
    total_runtime_ms = 0
    overall_status = "Accepted"
    first_failed: SqlCaseOutcome | None = None
    first_error: str | None = None

    for idx, tc in enumerate(cases):
        outcome = _run_single_sql_case(
            idx=idx,
            schema_sql=schema_sql,
            tc=tc,
            user_sql=user_sql,
            order_sensitive=order_sensitive,
            query_mode=query_mode,
            verify_sql=verify_sql,
            time_limit_ms=time_limit_ms,
        )
        outcomes.append(outcome)
        total_runtime_ms += outcome.runtime_ms

        if outcome.passed is True:
            passed_cases += 1
        elif outcome.passed is False:
            if first_failed is None:
                first_failed = outcome
                overall_status = outcome.status
                if outcome.error:
                    first_error = outcome.error
            if stop_on_first_failure:
                break

    return SqlExecutionSummary(
        status=overall_status,
        runtime_ms=total_runtime_ms,
        passed_cases=passed_cases,
        total_cases=len(cases),
        error_output=first_error,
        cases=outcomes,
        first_failed_case=first_failed,
    )
