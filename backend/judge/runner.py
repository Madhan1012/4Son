"""Isolated high-performance local judge supporting strictly Python, C, Rust, and Java."""

from __future__ import annotations

import atexit
import hashlib
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

MAX_OUTPUT_BYTES = 64 * 1024  # 64 KB cap per stream
INLINE_STDIN_THRESHOLD = 32 * 1024  # Write directly without spawning extra thread for small inputs
TRUNCATION_NOTICE = "\n...[output truncated at 64 KB]"

COMPILE_TIMEOUTS_SEC: dict[str, int] = {
    "c": 15,
    "rust": 20,
    "java": 15,
}

JVM_GRACE_MS = 1000
MAX_PARALLEL_RUN_WORKERS = 4
COMPILE_CACHE_MAX_ENTRIES = 32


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


@dataclass
class _CachedArtifact:
    tmpdir: Path
    run_cmd: list[str]
    compile_error: str | None


class _CompiledArtifactCache:
    """Thread-safe LRU cache for compiled binaries (C/Rust/Java) to make Run->Submit instant."""

    def __init__(self, max_entries: int = COMPILE_CACHE_MAX_ENTRIES) -> None:
        self._max_entries = max_entries
        self._lock = threading.Lock()
        self._entries: OrderedDict[str, _CachedArtifact] = OrderedDict()
        self._root = Path(tempfile.mkdtemp(prefix="4son_cache_"))
        atexit.register(self.cleanup)

    def _evict_if_needed(self) -> None:
        while len(self._entries) > self._max_entries:
            _, oldest = self._entries.popitem(last=False)
            shutil.rmtree(oldest.tmpdir, ignore_errors=True)

    def get(self, key: str) -> _CachedArtifact | None:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            if entry.compile_error is None and not entry.tmpdir.exists():
                del self._entries[key]
                return None
            self._entries.move_to_end(key)
            return entry

    def put(self, key: str, artifact: _CachedArtifact) -> None:
        with self._lock:
            old = self._entries.pop(key, None)
            if old is not None and old.tmpdir != artifact.tmpdir:
                shutil.rmtree(old.tmpdir, ignore_errors=True)
            self._entries[key] = artifact
            self._evict_if_needed()

    def make_subdir(self, key: str) -> Path:
        self._root.mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix=f"{key[:12]}_", dir=str(self._root)))

    def cleanup(self) -> None:
        with self._lock:
            self._entries.clear()
        shutil.rmtree(self._root, ignore_errors=True)


_ARTIFACT_CACHE = _CompiledArtifactCache()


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
    """Run a command with bounded stdout/stderr (64 KB) and strict wall-clock timeout."""
    start = time.perf_counter()
    stdin_bytes = stdin_text.encode("utf-8") if stdin_text else b""
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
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

    t_in: threading.Thread | None = None
    if proc.stdin is not None:
        if len(stdin_bytes) <= INLINE_STDIN_THRESHOLD:
            try:
                if stdin_bytes:
                    proc.stdin.write(stdin_bytes)
                proc.stdin.close()
            except (BrokenPipeError, OSError):
                pass
        else:
            def _write_stdin() -> None:
                try:
                    assert proc.stdin is not None
                    proc.stdin.write(stdin_bytes)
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
    if t_in is not None:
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
    """Write source file and compile once if required."""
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


def _evaluate_single_case(
    idx: int,
    tc: CaseInput,
    run_cmd: list[str],
    workdir: Path,
    timeout_sec: float,
    effective_limit_ms: int,
) -> CaseOutcome:
    rc, stdout_str, stderr_str, timed_out, elapsed_ms = _run_bounded(
        run_cmd,
        cwd=workdir,
        stdin_text=tc.input_data,
        timeout_sec=timeout_sec,
    )

    if timed_out:
        case_status = "Time Limit Exceeded"
        passed: bool | None = False
        err_msg = stderr_str.strip() or f"Time Limit Exceeded ({effective_limit_ms} ms limit)"
    elif rc != 0:
        case_status = "Runtime Error"
        passed = False
        err_msg = stderr_str.strip() or f"Process exited with non-zero status code {rc}"
    elif tc.expected_output is None:
        case_status = "Accepted"
        passed = None
        err_msg = stderr_str.strip()
    elif normalize_output(stdout_str) == normalize_output(tc.expected_output):
        case_status = "Accepted"
        passed = True
        err_msg = stderr_str.strip()
    else:
        case_status = "Wrong Answer"
        passed = False
        err_msg = stderr_str.strip()

    return CaseOutcome(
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


def _get_or_compile(language: str, source_code: str) -> tuple[list[str] | None, Path | None, str | None, bool]:
    """Compile or reuse cached compiled binary for C/Rust/Java; Python uses fresh tempdir."""
    if language in ("c", "rust", "java"):
        cache_key = hashlib.sha256(f"{language}\0{source_code}".encode("utf-8")).hexdigest()
        cached = _ARTIFACT_CACHE.get(cache_key)
        if cached is not None:
            return cached.run_cmd, cached.tmpdir, cached.compile_error, True

        subdir = _ARTIFACT_CACHE.make_subdir(cache_key)
        run_cmd, compile_err = _compile_or_prepare(language, source_code, subdir)
        if compile_err is not None or run_cmd is None:
            shutil.rmtree(subdir, ignore_errors=True)
            _ARTIFACT_CACHE.put(cache_key, _CachedArtifact(subdir, [], compile_err))
            return None, None, compile_err, True

        _ARTIFACT_CACHE.put(cache_key, _CachedArtifact(subdir, run_cmd, None))
        return run_cmd, subdir, None, True

    tmpdir = Path(tempfile.mkdtemp(prefix="4son_py_"))
    run_cmd, compile_err = _compile_or_prepare(language, source_code, tmpdir)
    if compile_err is not None or run_cmd is None:
        shutil.rmtree(tmpdir, ignore_errors=True)
        return None, None, compile_err, False
    return run_cmd, tmpdir, None, False


def execute_code(
    language: str,
    user_code: str,
    cases: list[CaseInput],
    driver_code: str | None = None,
    time_limit_ms: int = 2000,
    stop_on_first_failure: bool = False,
) -> ExecutionSummary:
    """Compile once (with LRU artifact caching) and execute against test cases."""
    total_cases = len(cases)
    source_code = _prepare_source(user_code, driver_code)

    effective_limit_ms = time_limit_ms + (JVM_GRACE_MS if language == "java" else 0)
    timeout_sec = max(0.2, effective_limit_ms / 1000.0)

    run_cmd, artifact_dir, compile_err, is_cached = _get_or_compile(language, source_code)
    if compile_err is not None or run_cmd is None or artifact_dir is None:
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

    try:
        # Execute cases inside an isolated run directory so user code cannot clobber cached artifacts
        with tempfile.TemporaryDirectory(prefix="4son_run_") as run_tmp:
            workdir = Path(run_tmp)
            outcomes: list[CaseOutcome] = []

            if not stop_on_first_failure and total_cases > 1:
                workers = min(MAX_PARALLEL_RUN_WORKERS, total_cases)
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    futures = [
                        pool.submit(
                            _evaluate_single_case,
                            idx,
                            tc,
                            run_cmd,
                            workdir,
                            timeout_sec,
                            effective_limit_ms,
                        )
                        for idx, tc in enumerate(cases)
                    ]
                    outcomes = [f.result() for f in futures]
            else:
                for idx, tc in enumerate(cases):
                    outcome = _evaluate_single_case(
                        idx, tc, run_cmd, workdir, timeout_sec, effective_limit_ms
                    )
                    outcomes.append(outcome)
                    if stop_on_first_failure and outcome.passed is False:
                        break

        passed_cases = 0
        total_runtime_ms = 0
        overall_status = "Accepted"
        first_failed: CaseOutcome | None = None
        first_error_output: str | None = None

        for outcome in outcomes:
            total_runtime_ms += outcome.runtime_ms
            if outcome.passed is True:
                passed_cases += 1
            elif outcome.passed is False and first_failed is None:
                first_failed = outcome
                overall_status = outcome.status
                if outcome.status in ("Runtime Error", "Time Limit Exceeded"):
                    first_error_output = outcome.stderr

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
    finally:
        if not is_cached and artifact_dir.exists():
            shutil.rmtree(artifact_dir, ignore_errors=True)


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
