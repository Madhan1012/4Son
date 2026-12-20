"""Isolated local judge supporting strictly Python, C, Rust, and Java."""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MAX_OUTPUT_BYTES = 64 * 1024  # 64 KB cap per stream
TRUNCATION_NOTICE = "\n...[output truncated at 64 KB]"

COMPILE_TIMEOUTS_SEC: dict[str, int] = {
    "c": 15,
    "rust": 20,
    "java": 15,
}

JVM_GRACE_MS = 1000


@dataclass
class CaseInput:
    input_data: str
    expected_output: str | None = None
    is_custom: bool = False


@dataclass
class CaseOutcome:
    case_index: int
    status: str  # Accepted | Wrong Answer | Time Limit Exceeded | Runtime Error
    runtime_ms: int
    input_data: str
    expected_output: str | None
    actual_output: str
    stderr: str = ""
    passed: bool | None = None
    is_custom: bool = False


@dataclass
class ExecutionSummary:
    status: str  # Accepted | Wrong Answer | Time Limit Exceeded | Compilation Error | Runtime Error
    runtime_ms: int
    passed_cases: int
    total_cases: int
    compile_error: str | None = None
    error_output: str | None = None
    cases: list[CaseOutcome] = field(default_factory=list)
    first_failed_case: CaseOutcome | None = None


def normalize_output(text: str) -> str:
    """Normalize stdout/expected output by stripping trailing whitespace per line and trailing newlines."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in normalized.split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def _read_capped_stream(stream: Any, chunks: list[bytes], state: dict[str, Any]) -> None:
    """Read stream up to MAX_OUTPUT_BYTES, then drain remaining bytes without storing."""
    collected = 0
    truncated = False
    try:
        while True:
            data = stream.read(4096)
            if not data:
                break
            if collected < MAX_OUTPUT_BYTES:
                take = min(len(data), MAX_OUTPUT_BYTES - collected)
                chunks.append(data[:take])
                collected += take
                if take < len(data):
                    truncated = True
            else:
                truncated = True
    except Exception:
        pass
    finally:
        state["truncated"] = truncated
        try:
            stream.close()
        except Exception:
            pass


def _kill_process_group(proc: subprocess.Popen[bytes]) -> None:
    """Terminate a process and all its children cleanly."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _run_bounded(
    cmd: list[str],
    cwd: Path,
    stdin_text: str | None,
    timeout_sec: float,
) -> tuple[int | None, str, str, bool, int]:
    """Run a command with bounded stdout/stderr (64 KB) and strict wall-clock timeout.

    Returns (returncode, stdout_str, stderr_str, timed_out, elapsed_ms).
    """
    start = time.perf_counter()
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )

    out_chunks: list[bytes] = []
    err_chunks: list[bytes] = []
    out_state: dict[str, Any] = {"truncated": False}
    err_state: dict[str, Any] = {"truncated": False}

    t_out = threading.Thread(
        target=_read_capped_stream, args=(proc.stdout, out_chunks, out_state), daemon=True
    )
    t_err = threading.Thread(
        target=_read_capped_stream, args=(proc.stderr, err_chunks, err_state), daemon=True
    )
    t_out.start()
    t_err.start()

    # Feed stdin in a small helper thread so large stdin cannot block wait/timeout
    def _write_stdin() -> None:
        try:
            if proc.stdin is not None:
                if stdin_text:
                    proc.stdin.write(stdin_text.encode("utf-8"))
                proc.stdin.close()
        except (BrokenPipeError, OSError):
            pass

    t_in = threading.Thread(target=_write_stdin, daemon=True)
    t_in.start()

    timed_out = False
    try:
        proc.wait(timeout=timeout_sec)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_process_group(proc)
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass

    elapsed_ms = max(1, int(round((time.perf_counter() - start) * 1000)))
    t_out.join(timeout=1.0)
    t_err.join(timeout=1.0)
    t_in.join(timeout=0.5)

    stdout_str = b"".join(out_chunks).decode("utf-8", errors="replace")
    stderr_str = b"".join(err_chunks).decode("utf-8", errors="replace")
    if out_state["truncated"]:
        stdout_str += TRUNCATION_NOTICE
    if err_state["truncated"]:
        stderr_str += TRUNCATION_NOTICE

    return proc.returncode, stdout_str, stderr_str, timed_out, elapsed_ms


def _prepare_source(user_code: str, driver_code: str | None) -> str:
    """Inject user code into driver_code's {{USER_CODE}} placeholder when present."""
    if driver_code and "{{USER_CODE}}" in driver_code:
        return driver_code.replace("{{USER_CODE}}", user_code)
    return user_code


def _compile_or_prepare(
    language: str,
    source_code: str,
    tmpdir: Path,
) -> tuple[list[str] | None, str | None]:
    """Write source file and compile once if required.

    Returns (run_cmd, compile_error_message).
    """
    if language == "python":
        if not shutil.which("python3"):
            return None, "Toolchain unavailable: `python3` was not found on PATH."
        src = tmpdir / "solution.py"
        src.write_text(source_code, encoding="utf-8")
        return ["python3", str(src)], None

    if language == "c":
        if not shutil.which("gcc"):
            return None, "Toolchain unavailable: `gcc` was not found on PATH."
        src = tmpdir / "main.c"
        out_bin = tmpdir / "main"
        src.write_text(source_code, encoding="utf-8")
        rc, out, err, timed_out, _ = _run_bounded(
            ["gcc", "-O2", "-Wall", str(src), "-lm", "-o", str(out_bin)],
            cwd=tmpdir,
            stdin_text=None,
            timeout_sec=COMPILE_TIMEOUTS_SEC["c"],
        )
        if timed_out:
            return None, "Compilation timed out after 15 seconds."
        if rc != 0:
            msg = (err or out or "gcc compilation failed with non-zero exit code.").strip()
            return None, msg
        return [str(out_bin)], None

    if language == "rust":
        if not shutil.which("rustc"):
            return None, "Toolchain unavailable: `rustc` was not found on PATH."
        src = tmpdir / "main.rs"
        out_bin = tmpdir / "main"
        src.write_text(source_code, encoding="utf-8")
        rc, out, err, timed_out, _ = _run_bounded(
            ["rustc", "-O", str(src), "-o", str(out_bin)],
            cwd=tmpdir,
            stdin_text=None,
            timeout_sec=COMPILE_TIMEOUTS_SEC["rust"],
        )
        if timed_out:
            return None, "Compilation timed out after 20 seconds."
        if rc != 0:
            msg = (err or out or "rustc compilation failed with non-zero exit code.").strip()
            return None, msg
        return [str(out_bin)], None

    if language == "java":
        if not shutil.which("javac") or not shutil.which("java"):
            return None, "Toolchain unavailable: `javac` and/or `java` were not found on PATH."
        src = tmpdir / "Main.java"
        src.write_text(source_code, encoding="utf-8")
        rc, out, err, timed_out, _ = _run_bounded(
            ["javac", str(src)],
            cwd=tmpdir,
            stdin_text=None,
            timeout_sec=COMPILE_TIMEOUTS_SEC["java"],
        )
        if timed_out:
            return None, "Compilation timed out after 15 seconds."
        if rc != 0:
            msg = (err or out or "javac compilation failed with non-zero exit code.").strip()
            return None, msg
        return ["java", "-Xmx256m", "-cp", str(tmpdir), "Main"], None

    return None, f"Unsupported language: {language}"


def execute_code(
    language: str,
    user_code: str,
    cases: list[CaseInput],
    driver_code: str | None = None,
    time_limit_ms: int = 2000,
    stop_on_first_failure: bool = False,
) -> ExecutionSummary:
    """Compile once in an isolated temp directory and execute sequentially against test cases."""
    total_cases = len(cases)
    source_code = _prepare_source(user_code, driver_code)

    effective_limit_ms = time_limit_ms + (JVM_GRACE_MS if language == "java" else 0)
    timeout_sec = max(0.2, effective_limit_ms / 1000.0)

    with tempfile.TemporaryDirectory(prefix="4son_judge_") as tmp:
        tmpdir = Path(tmp)
        run_cmd, compile_err = _compile_or_prepare(language, source_code, tmpdir)
        if compile_err is not None or run_cmd is None:
            return ExecutionSummary(
                status="Compilation Error",
                runtime_ms=0,
                passed_cases=0,
                total_cases=total_cases,
                compile_error=compile_err,
                error_output=compile_err,
                cases=[],
                first_failed_case=None,
            )

        outcomes: list[CaseOutcome] = []
        passed_cases = 0
        total_runtime_ms = 0
        overall_status = "Accepted"
        first_failed: CaseOutcome | None = None
        first_error_output: str | None = None

        for idx, tc in enumerate(cases):
            rc, stdout_str, stderr_str, timed_out, elapsed_ms = _run_bounded(
                run_cmd,
                cwd=tmpdir,
                stdin_text=tc.input_data,
                timeout_sec=timeout_sec,
            )
            total_runtime_ms += elapsed_ms

            if timed_out:
                case_status = "Time Limit Exceeded"
                passed: bool | None = False
                err_msg = (
                    stderr_str.strip()
                    or f"Time Limit Exceeded ({effective_limit_ms} ms limit)"
                )
            elif rc != 0:
                case_status = "Runtime Error"
                passed = False
                err_msg = (
                    stderr_str.strip()
                    or f"Process exited with non-zero status code {rc}"
                )
            elif tc.expected_output is None:
                # Custom test case with no expected output
                case_status = "Accepted"
                passed = None
                err_msg = stderr_str.strip()
            else:
                if normalize_output(stdout_str) == normalize_output(tc.expected_output):
                    case_status = "Accepted"
                    passed = True
                    err_msg = stderr_str.strip()
                else:
                    case_status = "Wrong Answer"
                    passed = False
                    err_msg = stderr_str.strip()

            outcome = CaseOutcome(
                case_index=idx,
                status=case_status,
                runtime_ms=elapsed_ms,
                input_data=tc.input_data,
                expected_output=tc.expected_output,
                actual_output=stdout_str.rstrip("\r\n"),
                stderr=err_msg,
                passed=passed,
                is_custom=tc.is_custom,
            )
            outcomes.append(outcome)

            if passed is True or passed is None:
                if passed is True:
                    passed_cases += 1
            else:
                if first_failed is None:
                    first_failed = outcome
                    overall_status = case_status
                    if case_status in ("Runtime Error", "Time Limit Exceeded"):
                        first_error_output = err_msg
                if stop_on_first_failure:
                    break

        return ExecutionSummary(
            status=overall_status,
            runtime_ms=total_runtime_ms,
            passed_cases=passed_cases,
            total_cases=total_cases,
            compile_error=None,
            error_output=first_error_output,
            cases=outcomes,
            first_failed_case=first_failed,
        )


def _probe_binary(cmd: list[str]) -> tuple[bool, str | None]:
    exe = shutil.which(cmd[0])
    if not exe:
        return False, None
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        raw = (res.stdout or res.stderr or "").strip()
        first_line = raw.splitlines()[0].strip() if raw else "installed"
        return res.returncode == 0, first_line
    except Exception:
        return False, None


def detect_toolchains() -> dict[str, dict[str, Any]]:
    """Detect installed versions of strictly Python, C, Rust, and Java toolchains."""
    py_ok, py_ver = _probe_binary(["python3", "--version"])
    c_ok, c_ver = _probe_binary(["gcc", "--version"])
    rs_ok, rs_ver = _probe_binary(["rustc", "--version"])
    javac_ok, javac_ver = _probe_binary(["javac", "-version"])
    java_ok, java_ver = _probe_binary(["java", "-version"])

    java_ready = javac_ok and java_ok
    java_display = None
    if java_ready:
        java_display = f"{javac_ver} / {java_ver}" if javac_ver and java_ver else (javac_ver or java_ver)
    elif javac_ver or java_ver:
        java_display = javac_ver or java_ver

    return {
        "python": {
            "language": "python",
            "label": "Python",
            "command": "python3",
            "available": py_ok,
            "version": py_ver,
        },
        "c": {
            "language": "c",
            "label": "C (GCC)",
            "command": "gcc",
            "available": c_ok,
            "version": c_ver,
        },
        "rust": {
            "language": "rust",
            "label": "Rust",
            "command": "rustc",
            "available": rs_ok,
            "version": rs_ver,
        },
        "java": {
            "language": "java",
            "label": "Java",
            "command": "javac / java",
            "available": java_ready,
            "version": java_display,
        },
    }
