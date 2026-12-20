"""Unit tests for 4Son's unified sandboxed Workspace Judge (Bash & Git)."""

from __future__ import annotations

import json
from pathlib import Path

from backend.judge.workspace_runner import (
    ShellCaseInput,
    check_shell_constraints,
    detect_shell_toolchains,
    execute_shell_submission,
)

SEED_SHELL_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_shell_sample.json"


def test_detect_shell_toolchains() -> None:
    info = detect_shell_toolchains(refresh=True)
    for key in ("bash", "git", "awk", "sed", "grep"):
        assert info[key]["available"] is True
    assert info["sandbox_mode"] in ("bubblewrap", "rlimit_fallback")


def test_static_constraint_checker_ignores_comments() -> None:
    constraints = {
        "forbidden_patterns": [r"\bpython3?\b", r"\bperl\b"],
        "required_patterns": [r"\bawk\b"],
    }
    # Comment mentioning python3 is allowed; code uses awk
    ok_code = "# Do not use python3 here\nawk '{print $1}' access.log\n"
    assert check_shell_constraints(ok_code, constraints) is None

    # Actual python3 invocation violates forbidden pattern
    bad_code = "python3 -c 'print(1)'\n"
    msg = check_shell_constraints(bad_code, constraints)
    assert msg is not None and "Constraint Violation" in msg

    # Missing required pattern violates rule
    missing_req = "cut -d' ' -f1 access.log\n"
    msg2 = check_shell_constraints(missing_req, constraints)
    assert msg2 is not None and "required pattern" in msg2


def test_all_shell_seed_reference_solutions_pass() -> None:
    problems = json.loads(SEED_SHELL_PATH.read_text(encoding="utf-8"))
    assert len(problems) == 4

    for prob in problems:
        cases = [
            ShellCaseInput(
                case_name=tc["case_name"],
                setup_sh=tc["setup_sh"],
                stdin_data=tc.get("stdin_data"),
                expected_stdout=tc.get("expected_stdout"),
                verify_sh=tc.get("verify_sh"),
                is_sample=bool(tc.get("is_sample", False)),
            )
            for tc in prob["test_cases"]
        ]
        summary = execute_shell_submission(
            track=prob["track"],
            user_code=prob["reference_solution"],
            cases=cases,
            grade_mode=prob["grade_mode"],
            stdout_order_sensitive=bool(prob.get("stdout_order_sensitive", True)),
            expected_exit_code=int(prob.get("expected_exit_code", 0)),
            allow_nonzero_user_exit=bool(prob.get("allow_nonzero_user_exit", False)),
            time_limit_ms=int(prob.get("time_limit_ms", 3000)),
            constraints=prob.get("constraints"),
            stop_on_first_failure=False,
        )
        assert summary.status == "Accepted", f"{prob['slug']} failed: {summary.error_output}"
        assert summary.passed_cases == len(cases)


def test_failure_modes_wa_constraint_re_tle_and_isolation(tmp_path: Path) -> None:
    secret_file = tmp_path / "host_secret.txt"
    secret_file.write_text("TOP_SECRET_HOST_DATA", encoding="utf-8")

    sample_case = ShellCaseInput(
        case_name="basic",
        setup_sh="echo 'hello' > data.txt",
        expected_stdout="hello",
        verify_sh="test -f done.flag || { echo 'missing done.flag' >&2; exit 1; }",
        is_sample=True,
    )

    # 1. Constraint Violation
    cv = execute_shell_submission(
        track="bash",
        user_code="python3 -c 'print(1)'",
        cases=[sample_case],
        grade_mode="stdout",
        constraints={"forbidden_patterns": [r"\bpython3?\b"]},
    )
    assert cv.status == "Constraint Violation"

    # 2. Wrong Answer (stdout)
    wa_out = execute_shell_submission(
        track="bash",
        user_code="echo wrong",
        cases=[sample_case],
        grade_mode="stdout",
    )
    assert wa_out.status == "Wrong Answer"

    # 3. Wrong Answer (verify_sh)
    wa_ws = execute_shell_submission(
        track="bash",
        user_code="true",
        cases=[sample_case],
        grade_mode="workspace",
    )
    assert wa_ws.status == "Wrong Answer"
    assert wa_ws.first_failed_case is not None
    assert "missing done.flag" in (wa_ws.first_failed_case.verify_message or "")

    # 4. Runtime Error (bad syntax / non-zero exit)
    re_res = execute_shell_submission(
        track="bash",
        user_code="if then fi",
        cases=[sample_case],
        grade_mode="stdout",
    )
    assert re_res.status == "Runtime Error"

    # 5. Time Limit Exceeded (sleep 10 killed cleanly)
    tle = execute_shell_submission(
        track="bash",
        user_code="sleep 10",
        cases=[sample_case],
        grade_mode="stdout",
        time_limit_ms=350,
    )
    assert tle.status == "Time Limit Exceeded"
    assert tle.runtime_ms < 2500

    # 6. Bubblewrap host filesystem isolation check (when bwrap is active)
    if detect_shell_toolchains()["sandbox_mode"] == "bubblewrap":
        iso = execute_shell_submission(
            track="bash",
            user_code=f"cat {secret_file} 2>/dev/null || echo BLOCKED",
            cases=[
                ShellCaseInput(
                    case_name="iso",
                    setup_sh="",
                    expected_stdout="BLOCKED",
                    is_sample=True,
                )
            ],
            grade_mode="stdout",
        )
        assert iso.status == "Accepted"
        assert "TOP_SECRET_HOST_DATA" not in iso.cases[0].actual_stdout


def test_full_100_bash_and_40_git_reference_solutions_pass() -> None:
    root = Path(__file__).resolve().parent.parent.parent / "data"
    bash_path = root / "4son_100_bash_problems.json"
    git_path = root / "4son_40_git_problems.json"
    if not (bash_path.exists() and git_path.exists()):
        return

    all_probs = json.loads(bash_path.read_text(encoding="utf-8")) + json.loads(
        git_path.read_text(encoding="utf-8")
    )
    assert len(all_probs) == 140
    for prob in all_probs:
        cases = [
            ShellCaseInput(
                case_name=tc["case_name"],
                setup_sh=tc["setup_sh"],
                stdin_data=tc.get("stdin_data"),
                expected_stdout=tc.get("expected_stdout"),
                verify_sh=tc.get("verify_sh"),
                is_sample=bool(tc.get("is_sample", False)),
            )
            for tc in prob["test_cases"]
        ]
        summary = execute_shell_submission(
            track=prob["track"],
            user_code=prob["reference_solution"],
            cases=cases,
            grade_mode=prob["grade_mode"],
            stdout_order_sensitive=bool(prob.get("stdout_order_sensitive", True)),
            expected_exit_code=int(prob.get("expected_exit_code", 0)),
            allow_nonzero_user_exit=bool(prob.get("allow_nonzero_user_exit", False)),
            time_limit_ms=int(prob.get("time_limit_ms", 3000)),
            constraints=prob.get("constraints"),
            stop_on_first_failure=True,
        )
        assert summary.status == "Accepted", (
            f"{prob['track']} #{prob['number']} ({prob['slug']}): {summary.error_output}"
        )
