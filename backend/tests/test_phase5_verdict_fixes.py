"""Phase 5 regression tests: verify every verdict-affecting fix in DSA, Git, and SQL banks."""

from __future__ import annotations

import json
from pathlib import Path

from backend.judge.runner import CaseInput, execute_code
from backend.judge.sql_runner import SqlCaseInput, execute_sql_query
from backend.judge.workspace_runner import ShellCaseInput, execute_shell_submission

ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = ROOT / "data"
AUDIT_DIR = ROOT / "docs" / "audit" / "phase5"

DSA_BANK = DATA_DIR / "4son_200_problems.json"
SQL_BANK = DATA_DIR / "4son_100_sql_problems.json"
GIT_BANK = DATA_DIR / "4son_40_git_problems.json"


def _load_dsa(number: int) -> dict:
    return {p["number"]: p for p in json.loads(DSA_BANK.read_text(encoding="utf-8"))}[number]


def _load_sql(number: int) -> dict:
    return {p["number"]: p for p in json.loads(SQL_BANK.read_text(encoding="utf-8"))}[number]


def _load_git(number: int) -> dict:
    return {p["number"]: p for p in json.loads(GIT_BANK.read_text(encoding="utf-8"))}[number]


def _load_dsa_ref(slug: str, lang: str = "python") -> str:
    for path in sorted(AUDIT_DIR.glob("sols_dsa_*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if slug in data:
            return data[slug][lang]
    raise KeyError(f"Missing Phase 5 reference solution for {slug} [{lang}]")


def _run_sql_against_bank(prob: dict, query_sql: str):
    cases = [
        SqlCaseInput(
            case_name=tc.get("case_name", f"Case {i + 1}"),
            seed_sql=tc["seed_sql"],
            expected_columns=tc["expected_columns"],
            expected_rows=tc["expected_rows"],
            is_custom=False,
        )
        for i, tc in enumerate(prob["test_cases"])
    ]
    return execute_sql_query(
        schema_sql=prob["schema_sql"],
        user_sql=query_sql,
        cases=cases,
        order_sensitive=bool(prob["order_sensitive"]),
        query_mode=str(prob["query_mode"]),
        verify_sql=prob.get("verify_sql"),
        time_limit_ms=int(prob.get("time_limit_ms", 2000)),
        stop_on_first_failure=False,
        require_sandbox=False,
    )


def _run_dsa_against_bank(prob: dict, lang: str = "python"):
    cases = [
        CaseInput(input_data=tc["input"], expected_output=tc["expected_output"], is_custom=False)
        for tc in prob["test_cases"]
    ]
    return execute_code(
        language=lang,
        user_code=_load_dsa_ref(prob["slug"], lang),
        cases=cases,
        driver_code=None,
        time_limit_ms=int(prob.get("time_limit_ms", 2000)),
        stop_on_first_failure=False,
        memory_limit_mb=int(prob.get("memory_limit_mb", 256)),
        require_sandbox=False,
    )


def test_dsa_003_find_pivot_index_fixed() -> None:
    prob = _load_dsa(3)
    res = _run_dsa_against_bank(prob, "python")
    assert res.status == "Accepted", f"DSA #3 failed: {res.first_failed_case}"
    assert prob["test_cases"][4]["expected_output"] == "-1"


def test_dsa_023_card_swipe_fixed() -> None:
    prob = _load_dsa(23)
    res = _run_dsa_against_bank(prob, "python")
    assert res.status == "Accepted", f"DSA #23 failed: {res.first_failed_case}"
    assert prob["examples"][0]["output"] == "2\n2\n5\n3"


def test_dsa_128_koko_eating_bananas_fixed() -> None:
    prob = _load_dsa(128)
    res = _run_dsa_against_bank(prob, "python")
    assert res.status == "Accepted", f"DSA #128 failed: {res.first_failed_case}"
    assert prob["test_cases"][3]["expected_output"] == "4"


def _run_git_39(user_code: str):
    prob = _load_git(39)
    cases = [
        ShellCaseInput(
            case_name=tc["case_name"],
            setup_sh=tc["setup_sh"],
            stdin_data=tc.get("stdin_data"),
            expected_stdout=tc.get("expected_stdout"),
            verify_sh=tc.get("verify_sh"),
            is_sample=bool(tc.get("is_sample", False)),
            is_custom=False,
        )
        for tc in prob["test_cases"]
    ]
    return execute_shell_submission(
        track="git",
        user_code=user_code,
        cases=cases,
        grade_mode=str(prob["grade_mode"]),
        stdout_order_sensitive=bool(prob["stdout_order_sensitive"]),
        expected_exit_code=int(prob["expected_exit_code"]),
        allow_nonzero_user_exit=bool(prob["allow_nonzero_user_exit"]),
        time_limit_ms=int(prob.get("time_limit_ms", 3000)),
        constraints=prob.get("constraints") or {},
        stop_on_first_failure=False,
        capture_all_snapshots=False,
        require_sandbox=False,
    )


def test_git_039_block_all_hook_fails() -> None:
    block_all = """cat <<'EOF' > .git/hooks/pre-commit
#!/usr/bin/env bash
exit 1
EOF
chmod +x .git/hooks/pre-commit
"""
    res = _run_git_39(block_all)
    assert res.status != "Accepted", "A hook that blocks every commit must fail Git #39"


def test_git_039_allow_all_hook_fails() -> None:
    allow_all = """cat <<'EOF' > .git/hooks/pre-commit
#!/usr/bin/env bash
exit 0
EOF
chmod +x .git/hooks/pre-commit
"""
    res = _run_git_39(allow_all)
    assert res.status != "Accepted", "A hook that allows every commit must fail Git #39"


def test_git_039_verify_does_not_require_unstated_commit_messages() -> None:
    prob = _load_git(39)
    hook = """cat <<'EOF' > .git/hooks/pre-commit
#!/usr/bin/env bash
if git diff --cached -U0 | grep -E '^\\+([^+]|\\+[^+]|\\+$)' | grep -q 'API_SECRET='; then
  exit 1
fi
exit 0
EOF
chmod +x .git/hooks/pre-commit
"""
    res = _run_git_39(hook)
    assert res.status == "Accepted", f"Git #39 failed: {res.first_failed_case}"
    # Ensure tc[0] & tc[1] verify_sh do not assert unstated literal commit messages
    for tc in prob["test_cases"]:
        assert 'git log -1 --format=%s' not in (tc.get("verify_sh") or "")


def test_sql_025_excludes_same_day_confirmed_users() -> None:
    prob = _load_sql(25)
    # Reference SQL must exclude users who confirmed on day 0 AND day 1
    case_both_days = SqlCaseInput(
        case_name="Confirmed on both day 0 and day 1",
        seed_sql=(
            "INSERT INTO emails VALUES (1,100,'2023-05-01 09:00:00');\n"
            "INSERT INTO texts VALUES "
            "(1,1,'Confirmed','2023-05-01 12:00:00'),"
            "(2,1,'Confirmed','2023-05-02 09:00:00');"
        ),
        expected_columns=["user_id"],
        expected_rows=[],
        is_custom=False,
    )
    res = execute_sql_query(
        schema_sql=prob["schema_sql"],
        user_sql=prob["reference_sql"],
        cases=[case_both_days],
        order_sensitive=False,
        query_mode="select",
        time_limit_ms=2000,
        require_sandbox=False,
    )
    assert res.status == "Accepted", f"SQL #25 ref_sql failed day0+day1 exclusion: {res.first_failed_case}"
    assert _run_sql_against_bank(prob, prob["reference_sql"]).status == "Accepted"


def test_sql_041_rejects_round_and_floor_queries() -> None:
    prob = _load_sql(41)
    assert _run_sql_against_bank(prob, prob["reference_sql"]).status == "Accepted"

    wrong_floor = """
    SELECT CAST(AVG(salary) - AVG(CAST(REPLACE(CAST(salary AS TEXT), '0', '') AS REAL)) AS INTEGER) AS salary_error
    FROM EMPLOYEES;
    """
    wrong_round = """
    SELECT ROUND(AVG(salary) - AVG(CAST(REPLACE(CAST(salary AS TEXT), '0', '') AS REAL)), 0) AS salary_error
    FROM EMPLOYEES;
    """
    assert _run_sql_against_bank(prob, wrong_floor).status == "Wrong Answer"
    assert _run_sql_against_bank(prob, wrong_round).status == "Wrong Answer"


def test_sql_074_rejects_unrounded_avg_composition() -> None:
    prob = _load_sql(74)
    assert _run_sql_against_bank(prob, prob["reference_sql"]).status == "Accepted"

    unrounded_sql = prob["reference_sql"].replace(
        "ROUND(1.0 * m.composition / m.index_value, 2)",
        "(1.0 * m.composition / m.index_value)",
    )
    assert _run_sql_against_bank(prob, unrounded_sql).status == "Wrong Answer"


def test_sql_088_handles_binary_float_boundary() -> None:
    prob = _load_sql(88)
    assert _run_sql_against_bank(prob, prob["reference_sql"]).status == "Accepted"

    fp_case = SqlCaseInput(
        case_name="Binary float precision (0.1 + 0.2)",
        seed_sql=(
            "INSERT INTO inventory VALUES "
            "(1,'prime_eligible','p1',0.1),"
            "(2,'prime_eligible','p2',0.2),"
            "(3,'not_prime','n1',0.1);"
        ),
        expected_columns=["item_type", "item_count"],
        expected_rows=[["prime_eligible", 3333332], ["not_prime", 2]],
        is_custom=False,
    )
    res = execute_sql_query(
        schema_sql=prob["schema_sql"],
        user_sql=prob["reference_sql"],
        cases=[fp_case],
        order_sensitive=True,
        query_mode="select",
        time_limit_ms=2000,
        require_sandbox=False,
    )
    assert res.status == "Accepted", f"SQL #88 ref_sql hit float drift: {res.first_failed_case}"


def test_sql_single_row_aggregates_order_sensitive_false() -> None:
    flagged = {21, 26, 35, 38, 40, 41, 63, 71, 86, 87, 89}
    sql_by_num = {p["number"]: p for p in json.loads(SQL_BANK.read_text(encoding="utf-8"))}
    still_true = [n for n in sorted(flagged) if sql_by_num[n]["order_sensitive"]]
    assert not still_true, f"Single-row SQL aggregates still marked order_sensitive=True: {still_true}"
