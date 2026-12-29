"""Isolated in-memory SQLite execution judge for case-based SQL problems.

Defense in depth:
  1. SQLite authorizer + progress handler lock down BOTH ``schema_sql``/``seed_sql``
     (including user-supplied ``custom_cases[].seed_sql``) AND ``user_sql``.
  2. Query evaluation executes inside a short-lived Linux ``bwrap`` + cgroup v2
     worker subprocess (no network, no host filesystem, MemoryMax + TasksMax +
     wall-clock timeout), so ``zeroblob`` OOMs or ``REGEXP`` catastrophic
     backtracking can never crash or freeze the FastAPI server.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

from backend.judge.sandbox import (
    SandboxLimits,
    SandboxUnavailableError,
    env_requires_sandbox,
    is_bwrap_available,
    run_sandboxed,
)
from backend.judge.sql_worker import (
    FLOAT_EPSILON,
    MAX_PREVIEW_ROWS,
    MAX_RESULT_ROWS,
    PROGRESS_CHECK_INTERVAL,
    SqlCaseInput,
    SqlCaseOutcome,
    SqlExecutionSummary,
    SqlTableSnapshot,
    compare_results,
    execute_sql_local,
    introspect_schema,
    preview_case_tables,
)

SQL_WORKER_PATH = Path(__file__).resolve().with_name("sql_worker.py")
SQL_MEMORY_LIMIT_MB = 256
SQL_TASKS_MAX = 16
SQL_FSIZE_MB = 16


def detect_sqlite_engine() -> dict[str, Any]:
    """Report built-in local SQLite engine version for UI health display."""
    return {
        "engine": "sqlite3",
        "label": "SQLite (Built-in)",
        "available": True,
        "version": f"SQLite {sqlite3.sqlite_version}",
    }


def _outcome_from_dict(data: dict[str, Any]) -> SqlCaseOutcome:
    return SqlCaseOutcome(
        case_index=int(data["case_index"]),
        case_name=str(data["case_name"]),
        status=str(data["status"]),
        runtime_ms=int(data["runtime_ms"]),
        seed_sql=str(data["seed_sql"]),
        input_tables=[
            SqlTableSnapshot(
                table=str(t["table"]),
                columns=list(t["columns"]),
                rows=list(t["rows"]),
                truncated=bool(t.get("truncated", False)),
            )
            for t in data.get("input_tables", [])
        ],
        expected_columns=data.get("expected_columns"),
        expected_rows=data.get("expected_rows"),
        actual_columns=list(data.get("actual_columns", [])),
        actual_rows=list(data.get("actual_rows", [])),
        error=str(data.get("error", "")),
        passed=data.get("passed"),
        is_custom=bool(data.get("is_custom", False)),
        truncated=bool(data.get("truncated", False)),
    )


def _summary_from_dict(data: dict[str, Any]) -> SqlExecutionSummary:
    outcomes = [_outcome_from_dict(c) for c in data.get("cases", [])]
    first_idx = data.get("first_failed_index")
    first_failed = next(
        (c for c in outcomes if c.case_index == first_idx),
        None,
    )
    return SqlExecutionSummary(
        status=str(data["status"]),
        runtime_ms=int(data["runtime_ms"]),
        passed_cases=int(data["passed_cases"]),
        total_cases=int(data["total_cases"]),
        error_output=data.get("error_output"),
        cases=outcomes,
        first_failed_case=first_failed,
    )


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
    memory_limit_mb: int = SQL_MEMORY_LIMIT_MB,
    require_sandbox: bool = False,
) -> SqlExecutionSummary:
    """Execute a SQL query against test cases inside a bwrap-sandboxed SQLite worker."""
    bwrap_ok = is_bwrap_available()
    must_sandbox = require_sandbox or env_requires_sandbox()
    if not bwrap_ok:
        if must_sandbox:
            raise SandboxUnavailableError(
                "Bubblewrap (bwrap) sandbox is unavailable; refusing unsandboxed SQL execution."
            )
        return execute_sql_local(
            schema_sql=schema_sql,
            user_sql=user_sql,
            cases=cases,
            order_sensitive=order_sensitive,
            query_mode=query_mode,
            verify_sql=verify_sql,
            time_limit_ms=time_limit_ms,
            stop_on_first_failure=stop_on_first_failure,
        )

    py_bin = shutil.which("python3") or "/usr/bin/python3"
    # Outer wall-clock cap catches C-level hangs (e.g. Python REGEXP backtracking)
    # that SQLite's progress handler cannot interrupt.
    case_count = max(1, len(cases))
    worker_timeout_ms = min(30_000, case_count * max(200, time_limit_ms) + 750)

    payload = {
        "schema_sql": schema_sql,
        "user_sql": user_sql,
        "order_sensitive": order_sensitive,
        "query_mode": query_mode,
        "verify_sql": verify_sql,
        "time_limit_ms": time_limit_ms,
        "stop_on_first_failure": stop_on_first_failure,
        "cases": [
            {
                "case_name": tc.case_name,
                "seed_sql": tc.seed_sql,
                "expected_columns": tc.expected_columns,
                "expected_rows": tc.expected_rows,
                "is_custom": tc.is_custom,
            }
            for tc in cases
        ],
    }

    with tempfile.TemporaryDirectory(prefix="4son_sql_") as tmp:
        work_dir = Path(tmp)
        req_file = work_dir / "request.json"
        resp_file = work_dir / "response.json"
        req_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

        res = run_sandboxed(
            [py_bin, "/worker/sql_worker.py", "/work/request.json", "/work/response.json"],
            host_cwd=work_dir,
            sandbox_chdir="/work",
            env={
                "PATH": "/usr/bin:/bin",
                "HOME": "/tmp",
                "TMPDIR": "/tmp",
                "LC_ALL": "C.UTF-8",
                "LANG": "C.UTF-8",
            },
            limits=SandboxLimits(
                timeout_ms=worker_timeout_ms,
                memory_mb=max(64, int(memory_limit_mb)),
                tasks_max=SQL_TASKS_MAX,
                fsize_mb=SQL_FSIZE_MB,
                tmpfs_mb=32,
                nofile=128,
                allow_large_virtual_memory=False,
                use_cgroup=True,
            ),
            ro_mounts=[(SQL_WORKER_PATH, "/worker/sql_worker.py")],
            rw_mounts=[(work_dir, "/work")],
            require_sandbox=require_sandbox,
        )

        if res.returncode == 0 and resp_file.exists():
            try:
                data = json.loads(resp_file.read_text(encoding="utf-8"))
                return _summary_from_dict(data)
            except Exception as exc:
                err_msg = f"SQL sandbox worker returned invalid output: {exc}"
                status = "Runtime Error"
        elif res.timed_out:
            status = "Time Limit Exceeded"
            err_msg = f"Query exceeded {time_limit_ms} ms time limit."
        else:
            status = "Runtime Error"
            if res.stderr.strip():
                err_msg = res.stderr.strip()
            elif res.returncode in (137, -9):
                err_msg = (
                    f"SQL query was terminated (exit code {res.returncode}; "
                    "memory or resource limit exceeded)."
                )
            else:
                err_msg = f"SQL worker exited with status code {res.returncode}."

        first_tc = cases[0] if cases else SqlCaseInput("Case 1", "")
        failed_case = SqlCaseOutcome(
            case_index=0,
            case_name=first_tc.case_name,
            status=status,
            runtime_ms=res.elapsed_ms,
            seed_sql=first_tc.seed_sql,
            input_tables=[],
            expected_columns=first_tc.expected_columns,
            expected_rows=first_tc.expected_rows,
            actual_columns=[],
            actual_rows=[],
            error=err_msg,
            passed=False,
            is_custom=first_tc.is_custom,
        )
        return SqlExecutionSummary(
            status=status,
            runtime_ms=res.elapsed_ms,
            passed_cases=0,
            total_cases=len(cases),
            error_output=err_msg,
            cases=[failed_case],
            first_failed_case=failed_case,
        )


__all__ = [
    "FLOAT_EPSILON",
    "MAX_PREVIEW_ROWS",
    "MAX_RESULT_ROWS",
    "PROGRESS_CHECK_INTERVAL",
    "SqlCaseInput",
    "SqlCaseOutcome",
    "SqlExecutionSummary",
    "SqlTableSnapshot",
    "compare_results",
    "detect_sqlite_engine",
    "execute_sql_query",
    "introspect_schema",
    "preview_case_tables",
]
