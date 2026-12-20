"""Unified sandboxed Workspace Judge & Exploratory Scratchpad for 4Son Bash & Git tracks."""

from __future__ import annotations

import atexit
import os
import re
import resource
import shutil
import signal
import stat
import subprocess
import tempfile
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.judge.runner import MAX_OUTPUT_BYTES, TRUNCATION_NOTICE, normalize_output

MAX_TREE_ENTRIES = 200
MAX_PREVIEW_FILES = 15
MAX_PREVIEW_BYTES = 4096
SANDBOX_MAX_SESSIONS = 32
SANDBOX_TTL_SEC = 15 * 60
SANDBOX_EXEC_TIMEOUT_MS = 3000
SETUP_VERIFY_TIMEOUT_MS = 5000

_SHELL_TOOL_CACHE: dict[str, Any] | None = None
_BWRAP_OK_CACHE: bool | None = None


@dataclass
class ShellCaseInput:
    case_name: str
    setup_sh: str
    stdin_data: str | None = None
    expected_stdout: str | None = None
    verify_sh: str | None = None
    is_sample: bool = False
    is_custom: bool = False


@dataclass
class ShellCaseOutcome:
    case_index: int
    case_name: str
    status: str  # Accepted | Wrong Answer | Runtime Error | Time Limit Exceeded
    runtime_ms: int
    exit_code: int
    stdin_data: str | None
    expected_stdout: str | None
    actual_stdout: str
    stderr: str
    verify_message: str | None = None
    files_before: list[dict[str, Any]] | None = None
    files_after: list[dict[str, Any]] | None = None
    git_before: dict[str, Any] | None = None
    git_after: dict[str, Any] | None = None
    passed: bool | None = None
    is_custom: bool = False


@dataclass
class ShellExecutionSummary:
    status: str  # Accepted | Wrong Answer | Runtime Error | Time Limit Exceeded | Constraint Violation
    runtime_ms: int
    passed_cases: int
    total_cases: int
    error_output: str | None = None
    cases: list[ShellCaseOutcome] = field(default_factory=list)
    first_failed_case: ShellCaseOutcome | None = None


def _read_capped_stream(stream: Any, chunks: list[bytes], state: dict[str, Any]) -> None:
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
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _build_scrubbed_env(
    sandbox_dir: Path, extra_env: dict[str, str] | None = None
) -> dict[str, str]:
    env = {
        "HOME": str(sandbox_dir / "home"),
        "TMPDIR": str(sandbox_dir / "tmp"),
        "LC_ALL": "C.UTF-8",
        "LANG": "C.UTF-8",
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_COUNT": "2",
        "GIT_CONFIG_KEY_0": "init.defaultBranch",
        "GIT_CONFIG_VALUE_0": "main",
        "GIT_CONFIG_KEY_1": "advice.defaultBranchName",
        "GIT_CONFIG_VALUE_1": "false",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_PAGER": "cat",
        "PAGER": "cat",
        "GIT_EDITOR": "true",
        "EDITOR": "true",
        "VISUAL": "true",
        "GIT_MERGE_AUTOEDIT": "no",
        "GIT_AUTHOR_NAME": "4Son User",
        "GIT_AUTHOR_EMAIL": "user@4son.local",
        "GIT_COMMITTER_NAME": "4Son User",
        "GIT_COMMITTER_EMAIL": "user@4son.local",
        "GIT_AUTHOR_DATE": "2026-01-01T10:00:00Z",
        "GIT_COMMITTER_DATE": "2026-01-01T10:00:00Z",
    }
    if extra_env:
        env.update(extra_env)
    return env


def _probe_bwrap(force: bool = False) -> bool:
    global _BWRAP_OK_CACHE
    if _BWRAP_OK_CACHE is not None and not force:
        return _BWRAP_OK_CACHE

    bwrap_bin = shutil.which("bwrap")
    if not bwrap_bin:
        _BWRAP_OK_CACHE = False
        return False

    cmd: list[str] = [bwrap_bin]
    for ro_dir in ("/usr", "/bin", "/lib", "/lib64", "/etc/alternatives"):
        if Path(ro_dir).exists():
            cmd.extend(["--ro-bind", ro_dir, ro_dir])
    cmd.extend(
        [
            "--dev",
            "/dev",
            "--proc",
            "/proc",
            "--unshare-net",
            "--unshare-pid",
            "--die-with-parent",
            "--new-session",
            "/bin/bash",
            "--noprofile",
            "--norc",
            "-c",
            "echo BWRAP_OK",
        ]
    )
    try:
        res = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=3,
            check=False,
        )
        _BWRAP_OK_CACHE = res.returncode == 0 and b"BWRAP_OK" in res.stdout
    except Exception:
        _BWRAP_OK_CACHE = False
    return _BWRAP_OK_CACHE


def detect_shell_toolchains(refresh: bool = False) -> dict[str, Any]:
    """Detect local bash, git, awk, sed, grep binaries and active sandbox mode."""
    global _SHELL_TOOL_CACHE
    if _SHELL_TOOL_CACHE is not None and not refresh:
        return _SHELL_TOOL_CACHE

    tools_spec = (
        ("bash", "Bash", ["--version"]),
        ("git", "Git", ["--version"]),
        ("awk", "Awk", ["--version"]),
        ("sed", "Sed", ["--version"]),
        ("grep", "Grep", ["--version"]),
    )
    result: dict[str, Any] = {}
    for key, label, args in tools_spec:
        bin_path = shutil.which(key)
        available = False
        version: str | None = None
        if bin_path:
            try:
                proc = subprocess.run(
                    [bin_path, *args],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    timeout=3,
                    check=False,
                )
                out = proc.stdout.decode("utf-8", errors="replace").strip()
                first_line = out.splitlines()[0] if out else bin_path
                available = True
                version = first_line[:120]
            except Exception:
                available = True
                version = bin_path
        result[key] = {
            "tool": key,
            "label": label,
            "command": key,
            "available": available,
            "version": version,
        }

    bwrap_ok = _probe_bwrap(force=refresh)
    result["sandbox_mode"] = "bubblewrap" if bwrap_ok else "rlimit_fallback"
    result["bwrap_available"] = bwrap_ok
    _SHELL_TOOL_CACHE = result
    return result


def check_shell_constraints(
    code: str, constraints: dict[str, Any] | None
) -> str | None:
    """Validate forbidden/required regex rules on non-comment lines before execution."""
    if not constraints:
        return None
    forbidden = constraints.get("forbidden_patterns") or []
    required = constraints.get("required_patterns") or []
    if not forbidden and not required:
        return None

    stripped_lines = [
        line
        for line in code.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    cleaned = "\n".join(stripped_lines)

    for pat in forbidden:
        try:
            m = re.search(str(pat), cleaned)
        except re.error:
            continue
        if m:
            return (
                f"Constraint Violation: forbidden pattern '{pat}' matched '{m.group(0)}'."
            )

    for pat in required:
        try:
            m = re.search(str(pat), cleaned)
        except re.error:
            continue
        if not m:
            return f"Constraint Violation: required pattern '{pat}' not found in solution."

    return None


def _make_rlimit_preexec(time_limit_ms: int) -> Any:
    cpu_sec = max(2, int((time_limit_ms + 999) // 1000) + 1)

    def _apply() -> None:
        for res_key, limits in (
            (resource.RLIMIT_CPU, (cpu_sec, cpu_sec + 1)),
            (resource.RLIMIT_FSIZE, (16 * 1024 * 1024, 16 * 1024 * 1024)),
            (resource.RLIMIT_NPROC, (64, 64)),
        ):
            try:
                cur_soft, cur_hard = resource.getrlimit(res_key)
                hard = (
                    limits[1]
                    if cur_hard == resource.RLIM_INFINITY
                    else min(cur_hard, limits[1])
                )
                soft = min(limits[0], hard)
                resource.setrlimit(res_key, (soft, hard))
            except (ValueError, OSError):
                pass

    return _apply


def _build_bwrap_cmd(
    sandbox_dir: Path,
    work_dir: Path,
    env: dict[str, str],
    inner_cmd: list[str],
    ro_files: list[Path] | None = None,
) -> list[str]:
    bwrap_bin = shutil.which("bwrap") or "/usr/bin/bwrap"
    cmd: list[str] = [bwrap_bin]
    for ro_dir in ("/usr", "/bin", "/lib", "/lib64", "/etc/alternatives"):
        if Path(ro_dir).exists():
            cmd.extend(["--ro-bind", ro_dir, ro_dir])
    cmd.extend(["--dev", "/dev", "--proc", "/proc"])
    cmd.extend(["--bind", str(sandbox_dir), str(sandbox_dir)])
    if ro_files:
        for fpath in ro_files:
            cmd.extend(["--ro-bind", str(fpath), str(fpath)])
    cmd.extend(
        [
            "--chdir",
            str(work_dir),
            "--unshare-net",
            "--unshare-pid",
            "--die-with-parent",
            "--new-session",
            "--clearenv",
        ]
    )
    for k, v in env.items():
        cmd.extend(["--setenv", k, v])
    cmd.extend(inner_cmd)
    return cmd


def _run_subprocess(
    cmd: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    stdin_data: str | None = None,
    timeout_ms: int = 3000,
    preexec_fn: Any = None,
) -> tuple[int, str, str, int, bool]:
    """Run a subprocess with capped 64KB output streams and clean process-group timeout kill."""
    start = time.perf_counter()
    stdin_bytes = stdin_data.encode("utf-8") if stdin_data is not None else None
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        env=env,
        stdin=subprocess.PIPE if stdin_bytes is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
        preexec_fn=preexec_fn,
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

    if stdin_bytes is not None and proc.stdin is not None:
        def _feed_stdin() -> None:
            try:
                proc.stdin.write(stdin_bytes)  # type: ignore[union-attr]
                proc.stdin.flush()  # type: ignore[union-attr]
            except Exception:
                pass
            finally:
                try:
                    proc.stdin.close()  # type: ignore[union-attr]
                except Exception:
                    pass

        threading.Thread(target=_feed_stdin, daemon=True).start()

    timed_out = False
    try:
        proc.wait(timeout=max(0.1, timeout_ms / 1000.0))
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_process_group(proc)
        try:
            proc.wait(timeout=2)
        except Exception:
            pass

    t_out.join(timeout=1.5)
    t_err.join(timeout=1.5)

    elapsed_ms = int(round((time.perf_counter() - start) * 1000))
    stdout_text = b"".join(out_chunks).decode("utf-8", errors="replace")
    stderr_text = b"".join(err_chunks).decode("utf-8", errors="replace")
    if out_state["truncated"]:
        stdout_text += TRUNCATION_NOTICE
    if err_state["truncated"]:
        stderr_text += TRUNCATION_NOTICE

    return int(proc.returncode if proc.returncode is not None else -1), stdout_text, stderr_text, elapsed_ms, timed_out


def _run_user_command(
    *,
    sandbox_dir: Path,
    work_dir: Path,
    inner_cmd: list[str],
    stdin_data: str | None,
    timeout_ms: int,
    ro_files: list[Path] | None = None,
) -> tuple[int, str, str, int, bool]:
    env = _build_scrubbed_env(sandbox_dir)
    if _probe_bwrap():
        cmd = _build_bwrap_cmd(
            sandbox_dir=sandbox_dir,
            work_dir=work_dir,
            env=env,
            inner_cmd=inner_cmd,
            ro_files=ro_files,
        )
        return _run_subprocess(
            cmd,
            cwd=work_dir,
            env=env,
            stdin_data=stdin_data,
            timeout_ms=timeout_ms,
        )
    return _run_subprocess(
        inner_cmd,
        cwd=work_dir,
        env=env,
        stdin_data=stdin_data,
        timeout_ms=timeout_ms,
        preexec_fn=_make_rlimit_preexec(timeout_ms),
    )


def capture_workspace_snapshot(
    work_dir: Path, sandbox_dir: Path, track: str
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Capture deterministic file tree (with text previews) and optional Git state snapshot."""
    files: list[dict[str, Any]] = []
    preview_count = 0

    for root, dirs, filenames in os.walk(work_dir, topdown=True, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        filenames.sort()
        rel_root = Path(root).relative_to(work_dir)

        for dname in dirs:
            if len(files) >= MAX_TREE_ENTRIES:
                break
            dpath = Path(root) / dname
            rel = (rel_root / dname).as_posix() if str(rel_root) != "." else dname
            try:
                st = dpath.lstat()
                mode_oct = f"{stat.S_IMODE(st.st_mode):04o}"
            except OSError:
                mode_oct = "0755"
            files.append(
                {
                    "path": rel,
                    "type": "symlink" if dpath.is_symlink() else "dir",
                    "mode": mode_oct,
                    "size": 0,
                }
            )

        for fname in filenames:
            if len(files) >= MAX_TREE_ENTRIES:
                break
            fpath = Path(root) / fname
            rel = (rel_root / fname).as_posix() if str(rel_root) != "." else fname
            is_link = fpath.is_symlink()
            try:
                st = fpath.lstat()
                mode_oct = f"{stat.S_IMODE(st.st_mode):04o}"
                size = int(st.st_size)
            except OSError:
                mode_oct = "0644"
                size = 0

            entry: dict[str, Any] = {
                "path": rel,
                "type": "symlink" if is_link else "file",
                "mode": mode_oct,
                "size": size,
            }
            if is_link:
                try:
                    entry["preview"] = f"-> {os.readlink(fpath)}"
                except OSError:
                    pass
            elif preview_count < MAX_PREVIEW_FILES and size <= MAX_PREVIEW_BYTES:
                try:
                    raw = fpath.read_bytes()
                    if b"\x00" not in raw:
                        entry["preview"] = raw.decode("utf-8")
                        preview_count += 1
                except (OSError, UnicodeDecodeError):
                    pass
            files.append(entry)

        if len(files) >= MAX_TREE_ENTRIES:
            break

    files.sort(key=lambda item: item["path"])

    git_snap: dict[str, Any] | None = None
    if track == "git":
        env = _build_scrubbed_env(sandbox_dir)
        git_bin = shutil.which("git") or "git"
        if (work_dir / ".git").exists():
            def _git_out(args: list[str]) -> str:
                rc, out, err, _, _ = _run_subprocess(
                    [git_bin, *args],
                    cwd=work_dir,
                    env=env,
                    timeout_ms=2000,
                )
                return (out if rc == 0 else (out or err)).rstrip("\n")

            git_snap = {
                "initialized": True,
                "graph": _git_out(
                    ["log", "--all", "--graph", "--decorate", "--oneline", "-n", "40"]
                ),
                "status": _git_out(["status", "--short", "--branch"]),
                "branches": _git_out(["branch", "-a"]),
                "tags": _git_out(["tag", "-l"]),
                "stashes": _git_out(["stash", "list"]),
            }
        else:
            git_snap = {
                "initialized": False,
                "graph": "",
                "status": "Not a git repository (no .git directory)",
                "branches": "",
                "tags": "",
                "stashes": "",
            }

    return files, git_snap


def _init_case_dirs() -> tuple[Path, Path, Path, Path]:
    case_root = Path(tempfile.mkdtemp(prefix="4son_shell_"))
    sandbox_dir = case_root / "sandbox"
    work_dir = sandbox_dir / "work"
    meta_dir = case_root / "meta"
    work_dir.mkdir(parents=True, exist_ok=True)
    (sandbox_dir / "home").mkdir(parents=True, exist_ok=True)
    (sandbox_dir / "tmp").mkdir(parents=True, exist_ok=True)
    meta_dir.mkdir(parents=True, exist_ok=True)
    return case_root, sandbox_dir, work_dir, meta_dir


def _run_setup_script(setup_sh: str, sandbox_dir: Path, work_dir: Path) -> tuple[bool, str]:
    if not setup_sh.strip():
        return True, ""
    bash_bin = shutil.which("bash") or "/bin/bash"
    env = _build_scrubbed_env(sandbox_dir)
    rc, out, err, _, timed_out = _run_subprocess(
        [bash_bin, "--noprofile", "--norc", "-euo", "pipefail", "-c", setup_sh],
        cwd=work_dir,
        env=env,
        timeout_ms=SETUP_VERIFY_TIMEOUT_MS,
    )
    if timed_out:
        return False, "Setup script timed out."
    if rc != 0:
        return False, (err or out or f"Setup exited with code {rc}").strip()
    return True, ""


def preview_shell_case(setup_sh: str, track: str) -> dict[str, Any]:
    """Run setup_sh in an ephemeral workspace and return its initial file tree & Git snapshot."""
    case_root, sandbox_dir, work_dir, _ = _init_case_dirs()
    try:
        ok, err = _run_setup_script(setup_sh, sandbox_dir, work_dir)
        files, git_snap = capture_workspace_snapshot(work_dir, sandbox_dir, track)
        return {
            "ok": ok,
            "error": err or None,
            "files": files,
            "git": git_snap,
        }
    finally:
        shutil.rmtree(case_root, ignore_errors=True)


def _compare_stdout(actual: str, expected: str, order_sensitive: bool) -> bool:
    norm_actual = normalize_output(actual)
    norm_expected = normalize_output(expected)
    if order_sensitive:
        return norm_actual == norm_expected
    actual_lines = sorted(norm_actual.split("\n")) if norm_actual else []
    expected_lines = sorted(norm_expected.split("\n")) if norm_expected else []
    return actual_lines == expected_lines


def execute_shell_submission(
    *,
    track: str,
    user_code: str,
    cases: list[ShellCaseInput],
    grade_mode: str = "stdout",
    stdout_order_sensitive: bool = True,
    expected_exit_code: int = 0,
    allow_nonzero_user_exit: bool = False,
    time_limit_ms: int = 3000,
    constraints: dict[str, Any] | None = None,
    stop_on_first_failure: bool = False,
    capture_all_snapshots: bool = False,
) -> ShellExecutionSummary:
    """Execute user Bash/Git solution across test cases with static constraints & sandboxing."""
    violation = check_shell_constraints(user_code, constraints)
    if violation is not None:
        return ShellExecutionSummary(
            status="Constraint Violation",
            runtime_ms=0,
            passed_cases=0,
            total_cases=len(cases),
            error_output=violation,
            cases=[],
        )

    bash_bin = shutil.which("bash") or "/bin/bash"
    outcomes: list[ShellCaseOutcome] = []
    passed = 0
    max_runtime_ms = 0
    overall_status = "Accepted"
    error_output: str | None = None
    first_failed: ShellCaseOutcome | None = None

    for idx, tc in enumerate(cases):
        case_root, sandbox_dir, work_dir, meta_dir = _init_case_dirs()
        try:
            setup_ok, setup_err = _run_setup_script(tc.setup_sh, sandbox_dir, work_dir)
            if not setup_ok:
                outcome = ShellCaseOutcome(
                    case_index=idx,
                    case_name=tc.case_name,
                    status="Runtime Error",
                    runtime_ms=0,
                    exit_code=-1,
                    stdin_data=tc.stdin_data,
                    expected_stdout=tc.expected_stdout,
                    actual_stdout="",
                    stderr=f"Test case setup failed: {setup_err}",
                    passed=False,
                    is_custom=tc.is_custom,
                )
                outcomes.append(outcome)
                if first_failed is None:
                    first_failed = outcome
                    overall_status = "Runtime Error"
                    error_output = outcome.stderr
                if stop_on_first_failure:
                    break
                continue

            files_before: list[dict[str, Any]] | None = None
            git_before: dict[str, Any] | None = None
            if capture_all_snapshots or tc.is_sample:
                files_before, git_before = capture_workspace_snapshot(
                    work_dir, sandbox_dir, track
                )

            script_path = meta_dir / "user_solution.sh"
            script_path.write_text(user_code, encoding="utf-8")
            script_path.chmod(0o555)

            exit_code, user_stdout, user_stderr, elapsed_ms, timed_out = (
                _run_user_command(
                    sandbox_dir=sandbox_dir,
                    work_dir=work_dir,
                    inner_cmd=[bash_bin, "--noprofile", "--norc", str(script_path)],
                    stdin_data=tc.stdin_data,
                    timeout_ms=time_limit_ms,
                    ro_files=[script_path],
                )
            )
            max_runtime_ms = max(max_runtime_ms, elapsed_ms)

            case_status = "Accepted"
            verify_message: str | None = None

            if timed_out:
                case_status = "Time Limit Exceeded"
                verify_message = f"Exceeded wall-clock limit of {time_limit_ms}ms."
            elif not allow_nonzero_user_exit and exit_code != expected_exit_code:
                case_status = (
                    "Wrong Answer" if expected_exit_code != 0 else "Runtime Error"
                )
                verify_message = (
                    f"Expected exit code {expected_exit_code}, got {exit_code}."
                )
            else:
                # 1. Check stdout if required
                if (
                    not tc.is_custom
                    and grade_mode in ("stdout", "both")
                    and tc.expected_stdout is not None
                ):
                    if not _compare_stdout(
                        user_stdout, tc.expected_stdout, stdout_order_sensitive
                    ):
                        case_status = "Wrong Answer"
                        verify_message = "Standard output did not match expected output."

                # 2. Check workspace verify_sh if required and still passing
                if (
                    case_status == "Accepted"
                    and not tc.is_custom
                    and grade_mode in ("workspace", "both")
                    and tc.verify_sh
                ):
                    stdout_file = meta_dir / "user_stdout.txt"
                    stdout_file.write_text(user_stdout, encoding="utf-8")
                    verify_env = _build_scrubbed_env(
                        sandbox_dir,
                        {
                            "USER_EXIT_CODE": str(exit_code),
                            "USER_STDOUT_FILE": str(stdout_file),
                        },
                    )
                    v_rc, v_out, v_err, _, v_to = _run_subprocess(
                        [
                            bash_bin,
                            "--noprofile",
                            "--norc",
                            "-euo",
                            "pipefail",
                            "-c",
                            tc.verify_sh,
                        ],
                        cwd=work_dir,
                        env=verify_env,
                        timeout_ms=SETUP_VERIFY_TIMEOUT_MS,
                    )
                    if v_to:
                        case_status = "Wrong Answer"
                        verify_message = "Verification check timed out."
                    elif v_rc != 0:
                        case_status = "Wrong Answer"
                        verify_message = (
                            v_err.strip()
                            or v_out.strip()
                            or f"Workspace verification failed (exit {v_rc})."
                        )

            case_passed: bool | None = (
                None if tc.is_custom else (case_status == "Accepted")
            )

            files_after: list[dict[str, Any]] | None = None
            git_after: dict[str, Any] | None = None
            if capture_all_snapshots or case_status != "Accepted":
                if files_before is None:
                    # Capture clean before snapshot for failing hidden case only if needed
                    files_before, git_before = None, None
                files_after, git_after = capture_workspace_snapshot(
                    work_dir, sandbox_dir, track
                )

            outcome = ShellCaseOutcome(
                case_index=idx,
                case_name=tc.case_name,
                status=case_status,
                runtime_ms=elapsed_ms,
                exit_code=exit_code,
                stdin_data=tc.stdin_data,
                expected_stdout=tc.expected_stdout,
                actual_stdout=normalize_output(user_stdout),
                stderr=user_stderr.strip(),
                verify_message=verify_message,
                files_before=files_before,
                files_after=files_after,
                git_before=git_before,
                git_after=git_after,
                passed=case_passed,
                is_custom=tc.is_custom,
            )
            outcomes.append(outcome)

            if case_status == "Accepted":
                passed += 1
            else:
                if first_failed is None:
                    first_failed = outcome
                    overall_status = case_status
                    error_output = verify_message or outcome.stderr or case_status
                if stop_on_first_failure:
                    break
        finally:
            shutil.rmtree(case_root, ignore_errors=True)

    return ShellExecutionSummary(
        status=overall_status,
        runtime_ms=max_runtime_ms,
        passed_cases=passed,
        total_cases=len(cases),
        error_output=error_output,
        cases=outcomes,
        first_failed_case=first_failed,
    )


# ---------------------------------------------------------------------------
# Exploratory Sandbox Scratchpad Sessions
# ---------------------------------------------------------------------------


@dataclass
class _SandboxSession:
    case_root: Path
    sandbox_dir: Path
    work_dir: Path
    track: str
    last_used: float
    commands_history: list[str] = field(default_factory=list)


class SandboxSessionManager:
    """Thread-safe ephemeral scratchpad workspaces keyed by (profile_id, problem_id)."""

    def __init__(
        self,
        max_sessions: int = SANDBOX_MAX_SESSIONS,
        ttl_sec: int = SANDBOX_TTL_SEC,
    ) -> None:
        self._max_sessions = max_sessions
        self._ttl_sec = ttl_sec
        self._lock = threading.Lock()
        self._sessions: OrderedDict[tuple[int, int], _SandboxSession] = OrderedDict()
        atexit.register(self.cleanup_all)

    def _evict_expired_locked(self, now: float) -> None:
        expired = [
            key
            for key, sess in self._sessions.items()
            if (now - sess.last_used) > self._ttl_sec
        ]
        for key in expired:
            sess = self._sessions.pop(key, None)
            if sess:
                shutil.rmtree(sess.case_root, ignore_errors=True)
        while len(self._sessions) > self._max_sessions:
            _, oldest = self._sessions.popitem(last=False)
            shutil.rmtree(oldest.case_root, ignore_errors=True)

    def reset(
        self, profile_id: int, problem_id: int, setup_sh: str, track: str
    ) -> dict[str, Any]:
        key = (profile_id, problem_id)
        case_root, sandbox_dir, work_dir, _ = _init_case_dirs()
        ok, setup_err = _run_setup_script(setup_sh, sandbox_dir, work_dir)
        files, git_snap = capture_workspace_snapshot(work_dir, sandbox_dir, track)

        now = time.time()
        with self._lock:
            old = self._sessions.pop(key, None)
            if old:
                shutil.rmtree(old.case_root, ignore_errors=True)
            self._sessions[key] = _SandboxSession(
                case_root=case_root,
                sandbox_dir=sandbox_dir,
                work_dir=work_dir,
                track=track,
                last_used=now,
                commands_history=[],
            )
            self._evict_expired_locked(now)

        return {
            "ok": ok,
            "error": setup_err or None,
            "workspace_snapshot": files,
            "git_snapshot": git_snap,
            "commands_history": [],
        }

    def exec_command(
        self,
        profile_id: int,
        problem_id: int,
        command: str,
        setup_sh: str,
        track: str,
    ) -> dict[str, Any]:
        key = (profile_id, problem_id)
        now = time.time()
        with self._lock:
            self._evict_expired_locked(now)
            sess = self._sessions.get(key)
            if sess is not None and not sess.work_dir.exists():
                self._sessions.pop(key, None)
                sess = None

        if sess is None:
            self.reset(profile_id, problem_id, setup_sh, track)
            with self._lock:
                sess = self._sessions[key]

        bash_bin = shutil.which("bash") or "/bin/bash"
        clean_cmd = command.strip()
        if not clean_cmd:
            files, git_snap = capture_workspace_snapshot(
                sess.work_dir, sess.sandbox_dir, sess.track
            )
            return {
                "stdout": "",
                "stderr": "",
                "exit_code": 0,
                "timed_out": False,
                "workspace_snapshot": files,
                "git_snapshot": git_snap,
                "commands_history": list(sess.commands_history),
            }

        rc, out, err, elapsed_ms, timed_out = _run_user_command(
            sandbox_dir=sess.sandbox_dir,
            work_dir=sess.work_dir,
            inner_cmd=[bash_bin, "--noprofile", "--norc", "-c", clean_cmd],
            stdin_data=None,
            timeout_ms=SANDBOX_EXEC_TIMEOUT_MS,
        )

        files, git_snap = capture_workspace_snapshot(
            sess.work_dir, sess.sandbox_dir, sess.track
        )

        with self._lock:
            sess.last_used = time.time()
            self._sessions.move_to_end(key)
            if not timed_out and rc == 0:
                sess.commands_history.append(clean_cmd)
            history_copy = list(sess.commands_history)

        return {
            "stdout": out.rstrip("\n"),
            "stderr": (
                f"Command timed out after {SANDBOX_EXEC_TIMEOUT_MS}ms."
                if timed_out
                else err.rstrip("\n")
            ),
            "exit_code": rc,
            "runtime_ms": elapsed_ms,
            "timed_out": timed_out,
            "workspace_snapshot": files,
            "git_snapshot": git_snap,
            "commands_history": history_copy,
        }

    def cleanup_all(self) -> None:
        with self._lock:
            for sess in self._sessions.values():
                shutil.rmtree(sess.case_root, ignore_errors=True)
            self._sessions.clear()


SANDBOX_MANAGER = SandboxSessionManager()
