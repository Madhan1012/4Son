"""Unit and integration tests for the 4Son multi-language judge."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.judge import CaseInput, detect_toolchains, execute_code, normalize_output

SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sample.json"


def test_normalize_output() -> None:
    assert normalize_output("0 1  \r\n\n") == "0 1"
    assert normalize_output("a  \nb   \n\n") == "a\nb"
    assert normalize_output("\n\n") == ""


def test_detect_toolchains() -> None:
    tc = detect_toolchains()
    assert set(tc.keys()) == {"python", "c", "rust", "java"}
    for lang, info in tc.items():
        assert info["available"] is True, f"{lang} toolchain should be available: {info}"
        assert info["version"]


def test_all_seed_reference_solutions_pass() -> None:
    problems = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    assert len(problems) == 6
    for p in problems:
        cases = [
            CaseInput(input_data=c["input"], expected_output=c["expected_output"])
            for c in p["test_cases"]
        ]
        for lang in ("python", "c", "rust", "java"):
            tpl = p["templates"][lang]
            res = execute_code(
                language=lang,
                user_code=tpl["reference_solution"],
                cases=cases,
                driver_code=tpl.get("driver_code"),
                time_limit_ms=p["time_limit_ms"],
                stop_on_first_failure=True,
            )
            assert res.status == "Accepted", (
                f"#{p['number']} {p['slug']} [{lang}] failed: {res.status} "
                f"err={res.error_output} first_failed={res.first_failed_case}"
            )
            assert res.passed_cases == len(cases)


@pytest.mark.parametrize("lang,code", [
    ("python", "print('wrong')"),
    ("c", '#include <stdio.h>\nint main(void){puts("wrong");return 0;}'),
    ("rust", 'fn main(){println!("wrong");}'),
    ("java", 'public class Main{public static void main(String[] a){System.out.println("wrong");}}'),
])
def test_wrong_answer_all_languages(lang: str, code: str) -> None:
    res = execute_code(lang, code, [CaseInput("1", "expected")])
    assert res.status == "Wrong Answer"
    assert res.passed_cases == 0


@pytest.mark.parametrize("lang,code", [
    ("c", "int main( { broken }"),
    ("rust", "fn main() { let x: i32 = \"nope\"; }"),
    ("java", "public class Main { broken }"),
])
def test_compilation_error(lang: str, code: str) -> None:
    res = execute_code(lang, code, [CaseInput("1", "1")])
    assert res.status == "Compilation Error"
    assert res.compile_error


def test_tle_runtime_error_and_output_cap() -> None:
    tle = execute_code("python", "while True:\n    pass\n", [CaseInput("1", "1")], time_limit_ms=300)
    assert tle.status == "Time Limit Exceeded"

    re_res = execute_code("python", "1 / 0", [CaseInput("1", "1")])
    assert re_res.status == "Runtime Error"
    assert "ZeroDivisionError" in (re_res.error_output or "")

    cap_res = execute_code("python", "print('X' * 100000)", [CaseInput("1", "ok")])
    assert cap_res.status == "Wrong Answer"
    assert "truncated at 64 KB" in cap_res.cases[0].actual_output


def test_seed_starter_code_is_comment_only() -> None:
    problems = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    prefixes = {"python": "#", "c": "//", "rust": "//", "java": "//"}
    for p in problems:
        for lang, prefix in prefixes.items():
            lines = [
                ln.strip()
                for ln in p["templates"][lang]["starter_code"].splitlines()
                if ln.strip()
            ]
            assert lines, f"Expected comment note for {p['slug']} {lang}"
            assert all(ln.startswith(prefix) for ln in lines), (
                f"Expected comment-only starter for {p['slug']} {lang}, got: {lines}"
            )


def test_parallel_run_and_compile_cache() -> None:
    code = '#include <stdio.h>\nint main(void){int x; if(scanf("%d",&x)==1) printf("%d\\n", x*2); return 0;}\n'
    cases = [CaseInput(str(i), str(i * 2)) for i in range(1, 6)]
    r1 = execute_code("c", code, cases, stop_on_first_failure=False)
    r2 = execute_code("c", code, cases, stop_on_first_failure=False)
    assert r1.status == "Accepted" and r2.status == "Accepted"
    assert [c.case_index for c in r1.cases] == [0, 1, 2, 3, 4]
    assert [c.actual_output for c in r2.cases] == ["2", "4", "6", "8", "10"]

