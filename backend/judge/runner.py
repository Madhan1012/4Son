"""Isolated high-performance local judge supporting strictly Python, C, Rust, and Java.

All compile steps (gcc, rustc, javac) and execution steps (python3, C/Rust binaries,
java) route through the shared bubblewrap + cgroup v2/rlimit sandbox in
``backend.judge.sandbox``.
"""

from __future__ import annotations

import atexit
import hashlib
import shutil
import subprocess
import tempfile
import threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.judge.sandbox import (
    MAX_OUTPUT_BYTES,
    TRUNCATION_NOTICE,
    SandboxLimits,
    SandboxUnavailableError,
    env_requires_sandbox,
    is_bwrap_available,
    resolve_rust_sysroot,
    run_sandboxed,
)

COMPILE_TIMEOUTS_SEC: dict[str, int] = {
    "c": 15,
    "rust": 20,
    "java": 15,
}

JVM_GRACE_MS = 1000
JVM_OVERHEAD_MB = 192
DEFAULT_MEMORY_LIMIT_MB = 256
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
    language: str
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


def _sandbox_base_env() -> dict[str, str]:
    return {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "HOME": "/tmp",
        "TMPDIR": "/tmp",
        "LC_ALL": "C.UTF-8",
        "LANG": "C.UTF-8",
    }


def _prepare_source(user_code: str, driver_code: str | None) -> str:
    """Inject user code into driver_code's {{USER_CODE}} placeholder when present."""
    if driver_code and "{{USER_CODE}}" in driver_code:
        return driver_code.replace("{{USER_CODE}}", user_code)
    return user_code


def _is_under_usr(path: Path) -> bool:
    try:
        path.resolve().relative_to(Path("/usr"))
        return True
    except ValueError:
        return False


def _compile_or_prepare(
    language: str,
    source_code: str,
    tmpdir: Path,
    *,
    require_sandbox: bool = False,
) -> str | None:
    """Write source file and compile once inside bubblewrap if required.

    Returns compile_error string on failure, or None on success.
    """
    env = _sandbox_base_env()

    if language == "python":
        if not shutil.which("python3"):
            return "Toolchain unavailable: `python3` was not found on PATH."
        src = tmpdir / "solution.py"
        src.write_text(source_code, encoding="utf-8")
        return None

    if language == "c":
        gcc_bin = shutil.which("gcc")
        if not gcc_bin:
            return "Toolchain unavailable: `gcc` was not found on PATH."
        src = tmpdir / "main.c"
        out_bin = tmpdir / "main"
        src.write_text(source_code, encoding="utf-8")
        res = run_sandboxed(
            [gcc_bin, "-O2", "-Wall", "/build/main.c", "-lm", "-o", "/build/main"],
            host_cwd=tmpdir,
            sandbox_chdir="/build",
            env=env,
            limits=SandboxLimits(
                timeout_ms=COMPILE_TIMEOUTS_SEC["c"] * 1000,
                memory_mb=512,
                tasks_max=64,
                fsize_mb=64,
                tmpfs_mb=128,
                nofile=512,
                allow_large_virtual_memory=True,
                use_cgroup=True,
            ),
            rw_mounts=[(tmpdir, "/build")],
            require_sandbox=require_sandbox,
            fallback_cmd=[gcc_bin, "-O2", "-Wall", str(src), "-lm", "-o", str(out_bin)],
        )
        if res.timed_out:
            return "Compilation timed out after 15 seconds."
        if res.returncode != 0:
            msg = (res.stderr or res.stdout or "gcc compilation failed with non-zero exit code.").strip()
            return msg
        return None

    if language == "rust":
        rustc_bin = shutil.which("rustc")
        if not rustc_bin:
            return "Toolchain unavailable: `rustc` was not found on PATH."
        src = tmpdir / "main.rs"
        out_bin = tmpdir / "main"
        src.write_text(source_code, encoding="utf-8")

        rust_sysroot = resolve_rust_sysroot()
        if rust_sysroot is not None and not _is_under_usr(rust_sysroot):
            sandbox_rustc = "/opt/rust/bin/rustc"
        else:
            sandbox_rustc = rustc_bin

        res = run_sandboxed(
            [sandbox_rustc, "-O", "/build/main.rs", "-o", "/build/main"],
            host_cwd=tmpdir,
            sandbox_chdir="/build",
            env=env,
            limits=SandboxLimits(
                timeout_ms=COMPILE_TIMEOUTS_SEC["rust"] * 1000,
                memory_mb=1024,
                tasks_max=96,
                fsize_mb=64,
                tmpfs_mb=128,
                nofile=1024,
                allow_large_virtual_memory=True,
                use_cgroup=True,
            ),
            rw_mounts=[(tmpdir, "/build")],
            include_rust_sysroot=True,
            require_sandbox=require_sandbox,
            fallback_cmd=[rustc_bin, "-O", str(src), "-o", str(out_bin)],
        )
        if res.timed_out:
            return "Compilation timed out after 20 seconds."
        if res.returncode != 0:
            msg = (res.stderr or res.stdout or "rustc compilation failed with non-zero exit code.").strip()
            return msg
        return None

    if language == "java":
        javac_bin = shutil.which("javac")
        java_bin = shutil.which("java")
        if not javac_bin or not java_bin:
            return "Toolchain unavailable: `javac` and/or `java` were not found on PATH."
        src = tmpdir / "Main.java"
        src.write_text(source_code, encoding="utf-8")
        res = run_sandboxed(
            [
                javac_bin,
                "-encoding",
                "UTF-8",
                "-J-Xmx512m",
                "-J-XX:+UseSerialGC",
                "/build/Main.java",
            ],
            host_cwd=tmpdir,
            sandbox_chdir="/build",
            env=env,
            limits=SandboxLimits(
                timeout_ms=COMPILE_TIMEOUTS_SEC["java"] * 1000,
                memory_mb=1024,
                tasks_max=96,
                fsize_mb=64,
                tmpfs_mb=128,
                nofile=1024,
                allow_large_virtual_memory=True,
                use_cgroup=True,
            ),
            rw_mounts=[(tmpdir, "/build")],
            include_java_conf=True,
            require_sandbox=require_sandbox,
            fallback_cmd=[
                javac_bin,
                "-encoding",
                "UTF-8",
                "-J-Xmx512m",
                str(src),
            ],
        )
        if res.timed_out:
            return "Compilation timed out after 15 seconds."
        if res.returncode != 0:
            msg = (res.stderr or res.stdout or "javac compilation failed with non-zero exit code.").strip()
            return msg
        return None

    return f"Unsupported language: {language}"


def _build_run_spec(
    language: str,
    artifact_dir: Path,
    *,
    effective_limit_ms: int,
    memory_limit_mb: int,
) -> tuple[list[str], list[str], SandboxLimits, bool]:
    """Return (sandbox_cmd, fallback_cmd, limits, include_java_conf) for a compiled artifact."""
    mem_mb = max(64, int(memory_limit_mb))

    if language == "python":
        py_bin = shutil.which("python3") or "/usr/bin/python3"
        return (
            [py_bin, "/app/solution.py"],
            [py_bin, str(artifact_dir / "solution.py")],
            SandboxLimits(
                timeout_ms=effective_limit_ms,
                memory_mb=mem_mb,
                tasks_max=32,
                fsize_mb=16,
                tmpfs_mb=32,
                nofile=256,
                allow_large_virtual_memory=False,
                use_cgroup=True,
            ),
            False,
        )

    if language in ("c", "rust"):
        return (
            ["/app/main"],
            [str(artifact_dir / "main")],
            SandboxLimits(
                timeout_ms=effective_limit_ms,
                memory_mb=mem_mb,
                tasks_max=32,
                fsize_mb=16,
                tmpfs_mb=32,
                nofile=256,
                allow_large_virtual_memory=False,
                use_cgroup=True,
            ),
            False,
        )

    if language == "java":
        java_bin = shutil.which("java") or "/usr/bin/java"
        return (
            [
                java_bin,
                f"-Xmx{mem_mb}m",
                "-XX:+UseSerialGC",
                "-cp",
                "/app",
                "Main",
            ],
            [
                java_bin,
                f"-Xmx{mem_mb}m",
                "-XX:+UseSerialGC",
                "-cp",
                str(artifact_dir),
                "Main",
            ],
            SandboxLimits(
                timeout_ms=effective_limit_ms,
                memory_mb=mem_mb + JVM_OVERHEAD_MB,
                tasks_max=64,
                fsize_mb=16,
                tmpfs_mb=32,
                nofile=512,
                allow_large_virtual_memory=True,
                use_cgroup=True,
            ),
            True,
        )

    raise ValueError(f"Unsupported language: {language}")


def _evaluate_single_case(
    idx: int,
    tc: CaseInput,
    language: str,
    artifact_dir: Path,
    run_root: Path,
    *,
    effective_limit_ms: int,
    memory_limit_mb: int,
    require_sandbox: bool,
) -> CaseOutcome:
    case_workdir = run_root / f"case_{idx}"
    case_workdir.mkdir(parents=True, exist_ok=True)

    sandbox_cmd, fallback_cmd, limits, include_java_conf = _build_run_spec(
        language,
        artifact_dir,
        effective_limit_ms=effective_limit_ms,
        memory_limit_mb=memory_limit_mb,
    )

    res = run_sandboxed(
        sandbox_cmd,
        host_cwd=case_workdir,
        sandbox_chdir="/work",
        env=_sandbox_base_env(),
        limits=limits,
        stdin_text=tc.input_data,
        ro_mounts=[(artifact_dir, "/app")],
        rw_mounts=[(case_workdir, "/work")],
        include_java_conf=include_java_conf,
        require_sandbox=require_sandbox,
        fallback_cmd=fallback_cmd,
    )

    if res.timed_out:
        case_status = "Time Limit Exceeded"
        passed: bool | None = False
        err_msg = res.stderr.strip() or f"Time Limit Exceeded ({effective_limit_ms} ms limit)"
    elif res.returncode != 0:
        case_status = "Runtime Error"
        passed = False
        if res.stderr.strip():
            err_msg = res.stderr.strip()
        elif res.returncode in (137, -9):
            err_msg = (
                f"Process was killed (exit code {res.returncode}; "
                "memory or resource limit exceeded)"
            )
        else:
            err_msg = f"Process exited with non-zero status code {res.returncode}"
    elif tc.expected_output is None:
        case_status = "Accepted"
        passed = None
        err_msg = res.stderr.strip()
    elif normalize_output(res.stdout) == normalize_output(tc.expected_output):
        case_status = "Accepted"
        passed = True
        err_msg = res.stderr.strip()
    else:
        case_status = "Wrong Answer"
        passed = False
        err_msg = res.stderr.strip()

    return CaseOutcome(
        case_index=idx,
        status=case_status,
        runtime_ms=res.elapsed_ms,
        input_data=tc.input_data,
        expected_output=tc.expected_output,
        actual_output=res.stdout.rstrip("\r\n"),
        stderr=err_msg,
        passed=passed,
        is_custom=tc.is_custom,
    )


def _get_or_compile(
    language: str,
    source_code: str,
    *,
    require_sandbox: bool = False,
) -> tuple[Path | None, str | None, bool]:
    """Compile or reuse cached compiled binary for C/Rust/Java; Python uses fresh tempdir."""
    if language in ("c", "rust", "java"):
        bwrap_tag = "1" if is_bwrap_available() else "0"
        cache_key = hashlib.sha256(
            f"{language}\0bwrap={bwrap_tag}\0{source_code}".encode("utf-8")
        ).hexdigest()
        cached = _ARTIFACT_CACHE.get(cache_key)
        if cached is not None:
            return (None if cached.compile_error else cached.tmpdir), cached.compile_error, True

        subdir = _ARTIFACT_CACHE.make_subdir(cache_key)
        try:
            compile_err = _compile_or_prepare(
                language,
                source_code,
                subdir,
                require_sandbox=require_sandbox,
            )
        except Exception:
            shutil.rmtree(subdir, ignore_errors=True)
            raise
        if compile_err is not None:
            shutil.rmtree(subdir, ignore_errors=True)
            _ARTIFACT_CACHE.put(cache_key, _CachedArtifact(subdir, language, compile_err))
            return None, compile_err, True

        _ARTIFACT_CACHE.put(cache_key, _CachedArtifact(subdir, language, None))
        return subdir, None, True

    tmpdir = Path(tempfile.mkdtemp(prefix="4son_py_"))
    try:
        compile_err = _compile_or_prepare(
            language,
            source_code,
            tmpdir,
            require_sandbox=require_sandbox,
        )
    except Exception:
        shutil.rmtree(tmpdir, ignore_errors=True)
        raise
    if compile_err is not None:
        shutil.rmtree(tmpdir, ignore_errors=True)
        return None, compile_err, False
    return tmpdir, None, False


def execute_code(
    language: str,
    user_code: str,
    cases: list[CaseInput],
    driver_code: str | None = None,
    time_limit_ms: int = 2000,
    stop_on_first_failure: bool = False,
    *,
    memory_limit_mb: int = DEFAULT_MEMORY_LIMIT_MB,
    require_sandbox: bool = False,
) -> ExecutionSummary:
    """Compile once inside bwrap (with LRU artifact caching) and execute against test cases."""
    if (require_sandbox or env_requires_sandbox()) and not is_bwrap_available():
        raise SandboxUnavailableError(
            "Bubblewrap (bwrap) sandbox is unavailable; refusing unsandboxed execution."
        )

    total_cases = len(cases)
    source_code = _prepare_source(user_code, driver_code)

    effective_limit_ms = time_limit_ms + (JVM_GRACE_MS if language == "java" else 0)

    artifact_dir, compile_err, is_cached = _get_or_compile(
        language,
        source_code,
        require_sandbox=require_sandbox,
    )
    if compile_err is not None or artifact_dir is None:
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
        # Execute each case inside its own isolated run directory with artifact_dir mounted RO
        with tempfile.TemporaryDirectory(prefix="4son_run_") as run_tmp:
            run_root = Path(run_tmp)
            outcomes: list[CaseOutcome] = []

            if not stop_on_first_failure and total_cases > 1:
                workers = min(MAX_PARALLEL_RUN_WORKERS, total_cases)
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    futures = [
                        pool.submit(
                            _evaluate_single_case,
                            idx,
                            tc,
                            language,
                            artifact_dir,
                            run_root,
                            effective_limit_ms=effective_limit_ms,
                            memory_limit_mb=memory_limit_mb,
                            require_sandbox=require_sandbox,
                        )
                        for idx, tc in enumerate(cases)
                    ]
                    outcomes = [f.result() for f in futures]
            else:
                for idx, tc in enumerate(cases):
                    outcome = _evaluate_single_case(
                        idx,
                        tc,
                        language,
                        artifact_dir,
                        run_root,
                        effective_limit_ms=effective_limit_ms,
                        memory_limit_mb=memory_limit_mb,
                        require_sandbox=require_sandbox,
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


__all__ = [
    "CaseInput",
    "CaseOutcome",
    "ExecutionSummary",
    "MAX_OUTPUT_BYTES",
    "TRUNCATION_NOTICE",
    "detect_toolchains",
    "execute_code",
    "normalize_output",
]
