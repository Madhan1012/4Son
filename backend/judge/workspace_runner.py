"""Unified sandboxed Workspace Judge & Exploratory Scratchpad for 4Son Bash & Git tracks.

All execution stages — setup_sh, user_solution.sh, interactive sandbox commands,
verify_sh, and Git workspace snapshots — route through the shared Linux bubblewrap
+ cgroup v2 / rlimit sandbox in ``backend.judge.sandbox``.
"""

from __future__ import annotations

import atexit
import os
import re
import secrets
import shutil
import stat
import subprocess
import tempfile
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from backend.judge.runner import normalize_output
from backend.judge.sandbox import (
    SandboxLimits,
    SandboxUnavailableError,
    env_requires_sandbox,
    is_bwrap_available,
    run_sandboxed,
    sandbox_status,
)

MAX_TREE_ENTRIES = 200
MAX_PREVIEW_FILES = 15
MAX_PREVIEW_BYTES = 4096
SANDBOX_MAX_SESSIONS = 32
SANDBOX_TTL_SEC = 15 * 60
SANDBOX_EXEC_TIMEOUT_MS = 3000
SETUP_VERIFY_TIMEOUT_MS = 5000
SHELL_MEMORY_LIMIT_MB = 256
SHELL_TASKS_MAX = 32
SHELL_FSIZE_MB = 16

_SHELL_TOOL_CACHE: dict[str, Any] | None = None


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


def _build_scrubbed_env(
    sandbox_root: str,
    extra_env: dict[str, str] | None = None,
    *,
    hardened_git_snapshot: bool = False,
) -> dict[str, str]:
    git_overrides: list[tuple[str, str]] = [
        ("init.defaultBranch", "main"),
        ("advice.defaultBranchName", "false"),
    ]
    if hardened_git_snapshot:
        # Override repo-local .git/config hooks/fsmonitor/pagers when taking read-only snapshots
        git_overrides.extend(
            [
                ("core.fsmonitor", "false"),
                ("core.hooksPath", "/dev/null"),
                ("core.pager", "cat"),
                ("diff.external", ""),
                ("core.sshCommand", "false"),
                ("core.alternateRefsCommand", ""),
                ("credential.helper", ""),
            ]
        )

    env: dict[str, str] = {
        "HOME": f"{sandbox_root}/home",
        "TMPDIR": "/tmp" if sandbox_root == "/sandbox" else f"{sandbox_root}/tmp",
        "LC_ALL": "C.UTF-8",
        "LANG": "C.UTF-8",
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_SYSTEM": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_COUNT": str(len(git_overrides)),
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
    for idx, (k, v) in enumerate(git_overrides):
        env[f"GIT_CONFIG_KEY_{idx}"] = k
        env[f"GIT_CONFIG_VALUE_{idx}"] = v
    if hardened_git_snapshot:
        env["GIT_OPTIONAL_LOCKS"] = "0"
    if extra_env:
        env.update(extra_env)
    return env


def _probe_bwrap(force: bool = False) -> bool:
    return is_bwrap_available(force=force)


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

    sb = sandbox_status(refresh=refresh)
    result["sandbox_mode"] = sb["sandbox_mode"]
    result["bwrap_available"] = sb["bwrap_available"]
    result["cgroup_limits_available"] = sb["cgroup_limits_available"]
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


def _run_in_workspace(
    *,
    sandbox_dir: Path,
    work_dir: Path,
    inner_cmd: list[str],
    fallback_cmd: list[str] | None = None,
    stdin_data: str | None = None,
    timeout_ms: int = 3000,
    ro_mounts: list[tuple[Path, str]] | None = None,
    extra_env_sandbox: dict[str, str] | None = None,
    extra_env_fallback: dict[str, str] | None = None,
    read_only_sandbox: bool = False,
    hardened_git_snapshot: bool = False,
    use_cgroup: bool = True,
    require_sandbox: bool = False,
) -> tuple[int, str, str, int, bool]:
    """Run a command in the workspace inside bwrap (+ cgroup limits when enabled)."""
    sb_env = _build_scrubbed_env(
        "/sandbox",
        extra_env_sandbox,
        hardened_git_snapshot=hardened_git_snapshot,
    )
    fb_env = _build_scrubbed_env(
        str(sandbox_dir),
        extra_env_fallback if extra_env_fallback is not None else extra_env_sandbox,
        hardened_git_snapshot=hardened_git_snapshot,
    )

    rw: list[tuple[Path, str]] = []
    ro: list[tuple[Path, str]] = list(ro_mounts or [])
    if read_only_sandbox:
        ro.append((sandbox_dir, "/sandbox"))
    else:
        rw.append((sandbox_dir, "/sandbox"))

    limits = SandboxLimits(
        timeout_ms=timeout_ms,
        memory_mb=SHELL_MEMORY_LIMIT_MB,
        tasks_max=SHELL_TASKS_MAX,
        fsize_mb=SHELL_FSIZE_MB,
        tmpfs_mb=32,
        nofile=256,
        allow_large_virtual_memory=False,
        use_cgroup=use_cgroup,
    )

    res = run_sandboxed(
        inner_cmd,
        host_cwd=work_dir,
        sandbox_chdir="/sandbox/work",
        env=sb_env,
        limits=limits,
        stdin_text=stdin_data,
        rw_mounts=rw,
        ro_mounts=ro,
        require_sandbox=require_sandbox,
        fallback_cmd=fallback_cmd,
        fallback_env=fb_env,
    )
    return res.returncode, res.stdout, res.stderr, res.elapsed_ms, res.timed_out


def capture_workspace_snapshot(
    work_dir: Path,
    sandbox_dir: Path,
    track: str,
    *,
    require_sandbox: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Capture deterministic file tree (with text previews) and sandboxed Git state snapshot."""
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
        git_dir = work_dir / ".git"
        if git_dir.exists() and not git_dir.is_symlink():
            bash_bin = shutil.which("bash") or "/bin/bash"
            git_bin = shutil.which("git") or "/usr/bin/git"
            sep = f"__4SON_GIT_SEP_{secrets.token_hex(12)}__"
            snapshot_script = (
                f'run_git() {{ out=$("{git_bin}" "$@" 2>&1) || true; printf "%s" "$out"; }}\n'
                f'run_git log --all --graph --decorate --oneline -n 40\n'
                f'printf "\\n{sep}\\n"\n'
                f'run_git status --short --branch\n'
                f'printf "\\n{sep}\\n"\n'
                f'run_git branch -a\n'
                f'printf "\\n{sep}\\n"\n'
                f'run_git tag -l\n'
                f'printf "\\n{sep}\\n"\n'
                f'run_git stash list\n'
            )
            _, out, _, _, _ = _run_in_workspace(
                sandbox_dir=sandbox_dir,
                work_dir=work_dir,
                inner_cmd=[bash_bin, "--noprofile", "--norc", "-c", snapshot_script],
                timeout_ms=3000,
                read_only_sandbox=True,
                hardened_git_snapshot=True,
                use_cgroup=False,
                require_sandbox=require_sandbox,
            )
            parts = out.split(f"\n{sep}\n")
            while len(parts) < 5:
                parts.append("")
            git_snap = {
                "initialized": True,
                "graph": parts[0].rstrip("\n"),
                "status": parts[1].rstrip("\n"),
                "branches": parts[2].rstrip("\n"),
                "tags": parts[3].rstrip("\n"),
                "stashes": parts[4].rstrip("\n"),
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


def _run_setup_script(
    setup_sh: str,
    sandbox_dir: Path,
    work_dir: Path,
    *,
    require_sandbox: bool = False,
) -> tuple[bool, str]:
    if not setup_sh.strip():
        return True, ""
    bash_bin = shutil.which("bash") or "/bin/bash"
    rc, out, err, _, timed_out = _run_in_workspace(
        sandbox_dir=sandbox_dir,
        work_dir=work_dir,
        inner_cmd=[bash_bin, "--noprofile", "--norc", "-euo", "pipefail", "-c", setup_sh],
        timeout_ms=SETUP_VERIFY_TIMEOUT_MS,
        use_cgroup=False,
        require_sandbox=require_sandbox,
    )
    if timed_out:
        return False, "Setup script timed out."
    if rc != 0:
        return False, (err or out or f"Setup exited with code {rc}").strip()
    return True, ""


def preview_shell_case(
    setup_sh: str,
    track: str,
    *,
    require_sandbox: bool = False,
) -> dict[str, Any]:
    """Run setup_sh in an ephemeral sandboxed workspace and return its initial snapshot."""
    case_root, sandbox_dir, work_dir, _ = _init_case_dirs()
    try:
        ok, err = _run_setup_script(
            setup_sh, sandbox_dir, work_dir, require_sandbox=require_sandbox
        )
        files, git_snap = capture_workspace_snapshot(
            work_dir, sandbox_dir, track, require_sandbox=require_sandbox
        )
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
    require_sandbox: bool = False,
) -> ShellExecutionSummary:
    """Execute user Bash/Git solution across test cases inside bwrap + resource limits."""
    if (require_sandbox or env_requires_sandbox()) and not is_bwrap_available():
        raise SandboxUnavailableError(
            "Bubblewrap (bwrap) sandbox is unavailable; refusing unsandboxed shell execution."
        )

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
            setup_ok, setup_err = _run_setup_script(
                tc.setup_sh,
                sandbox_dir,
                work_dir,
                require_sandbox=require_sandbox,
            )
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
                    work_dir, sandbox_dir, track, require_sandbox=require_sandbox
                )

            script_path = meta_dir / "user_solution.sh"
            script_path.write_text(user_code, encoding="utf-8")
            script_path.chmod(0o555)

            exit_code, user_stdout, user_stderr, elapsed_ms, timed_out = (
                _run_in_workspace(
                    sandbox_dir=sandbox_dir,
                    work_dir=work_dir,
                    inner_cmd=[bash_bin, "--noprofile", "--norc", "/meta/user_solution.sh"],
                    fallback_cmd=[bash_bin, "--noprofile", "--norc", str(script_path)],
                    stdin_data=tc.stdin_data,
                    timeout_ms=time_limit_ms,
                    ro_mounts=[(script_path, "/meta/user_solution.sh")],
                    use_cgroup=True,
                    require_sandbox=require_sandbox,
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
                if exit_code in (137, -9) and not user_stderr.strip():
                    verify_message = (
                        f"Process was killed (exit code {exit_code}; "
                        "memory or resource limit exceeded)."
                    )
                else:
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

                # 2. Check workspace verify_sh INSIDE bwrap + cgroup so user symlinks
                #    or .git/config hooks can never touch the host!
                if (
                    case_status == "Accepted"
                    and not tc.is_custom
                    and grade_mode in ("workspace", "both")
                    and tc.verify_sh
                ):
                    stdout_file = meta_dir / "user_stdout.txt"
                    stdout_file.write_text(user_stdout, encoding="utf-8")
                    v_rc, v_out, v_err, _, v_to = _run_in_workspace(
                        sandbox_dir=sandbox_dir,
                        work_dir=work_dir,
                        inner_cmd=[
                            bash_bin,
                            "--noprofile",
                            "--norc",
                            "-euo",
                            "pipefail",
                            "-c",
                            tc.verify_sh,
                        ],
                        timeout_ms=SETUP_VERIFY_TIMEOUT_MS,
                        ro_mounts=[(stdout_file, "/meta/user_stdout.txt")],
                        extra_env_sandbox={
                            "USER_EXIT_CODE": str(exit_code),
                            "USER_STDOUT_FILE": "/meta/user_stdout.txt",
                        },
                        extra_env_fallback={
                            "USER_EXIT_CODE": str(exit_code),
                            "USER_STDOUT_FILE": str(stdout_file),
                        },
                        use_cgroup=True,
                        require_sandbox=require_sandbox,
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
                    files_before, git_before = None, None
                files_after, git_after = capture_workspace_snapshot(
                    work_dir, sandbox_dir, track, require_sandbox=require_sandbox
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
    exec_lock: threading.Lock = field(default_factory=threading.Lock)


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

    @staticmethod
    def _cleanup_session(sess: _SandboxSession) -> None:
        with sess.exec_lock:
            shutil.rmtree(sess.case_root, ignore_errors=True)

    def _collect_evictions_locked(self, now: float) -> list[_SandboxSession]:
        evicted: list[_SandboxSession] = []
        expired = [
            key
            for key, sess in self._sessions.items()
            if (now - sess.last_used) > self._ttl_sec
        ]
        for key in expired:
            sess = self._sessions.pop(key, None)
            if sess is not None:
                evicted.append(sess)
        while len(self._sessions) > self._max_sessions:
            _, oldest = self._sessions.popitem(last=False)
            evicted.append(oldest)
        return evicted

    def reset(
        self,
        profile_id: int,
        problem_id: int,
        setup_sh: str,
        track: str,
        *,
        require_sandbox: bool = False,
    ) -> dict[str, Any]:
        if (require_sandbox or env_requires_sandbox()) and not is_bwrap_available():
            raise SandboxUnavailableError(
                "Bubblewrap (bwrap) sandbox is unavailable; refusing unsandboxed sandbox reset."
            )

        key = (profile_id, problem_id)
        case_root, sandbox_dir, work_dir, _ = _init_case_dirs()
        try:
            ok, setup_err = _run_setup_script(
                setup_sh, sandbox_dir, work_dir, require_sandbox=require_sandbox
            )
            files, git_snap = capture_workspace_snapshot(
                work_dir, sandbox_dir, track, require_sandbox=require_sandbox
            )
        except Exception:
            shutil.rmtree(case_root, ignore_errors=True)
            raise

        now = time.time()
        to_cleanup: list[_SandboxSession] = []
        with self._lock:
            old = self._sessions.pop(key, None)
            if old is not None:
                to_cleanup.append(old)
            self._sessions[key] = _SandboxSession(
                case_root=case_root,
                sandbox_dir=sandbox_dir,
                work_dir=work_dir,
                track=track,
                last_used=now,
                commands_history=[],
            )
            to_cleanup.extend(self._collect_evictions_locked(now))

        for stale in to_cleanup:
            self._cleanup_session(stale)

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
        *,
        require_sandbox: bool = False,
    ) -> dict[str, Any]:
        if (require_sandbox or env_requires_sandbox()) and not is_bwrap_available():
            raise SandboxUnavailableError(
                "Bubblewrap (bwrap) sandbox is unavailable; refusing unsandboxed sandbox command."
            )

        key = (profile_id, problem_id)
        now = time.time()
        to_cleanup: list[_SandboxSession] = []
        with self._lock:
            to_cleanup.extend(self._collect_evictions_locked(now))
            sess = self._sessions.get(key)
            if sess is not None and not sess.work_dir.exists():
                removed = self._sessions.pop(key, None)
                if removed is not None:
                    to_cleanup.append(removed)
                sess = None

        for stale in to_cleanup:
            self._cleanup_session(stale)

        if sess is None:
            self.reset(
                profile_id,
                problem_id,
                setup_sh,
                track,
                require_sandbox=require_sandbox,
            )
            with self._lock:
                sess = self._sessions[key]

        bash_bin = shutil.which("bash") or "/bin/bash"
        clean_cmd = command.strip()

        with sess.exec_lock:
            if not sess.work_dir.exists():
                # Session was replaced while waiting on lock; re-initialize once
                pass
            if not clean_cmd:
                files, git_snap = capture_workspace_snapshot(
                    sess.work_dir,
                    sess.sandbox_dir,
                    sess.track,
                    require_sandbox=require_sandbox,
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

            rc, out, err, elapsed_ms, timed_out = _run_in_workspace(
                sandbox_dir=sess.sandbox_dir,
                work_dir=sess.work_dir,
                inner_cmd=[bash_bin, "--noprofile", "--norc", "-c", clean_cmd],
                stdin_data=None,
                timeout_ms=SANDBOX_EXEC_TIMEOUT_MS,
                use_cgroup=True,
                require_sandbox=require_sandbox,
            )

            files, git_snap = capture_workspace_snapshot(
                sess.work_dir,
                sess.sandbox_dir,
                sess.track,
                require_sandbox=require_sandbox,
            )

            with self._lock:
                sess.last_used = time.time()
                if key in self._sessions and self._sessions[key] is sess:
                    self._sessions.move_to_end(key)
                if not timed_out and rc == 0:
                    sess.commands_history.append(clean_cmd)
                history_copy = list(sess.commands_history)

        stderr_msg = err.rstrip("\n")
        if timed_out:
            stderr_msg = f"Command timed out after {SANDBOX_EXEC_TIMEOUT_MS}ms."
        elif rc in (137, -9) and not stderr_msg:
            stderr_msg = (
                f"Command was killed (exit code {rc}; memory or resource limit exceeded)."
            )

        return {
            "stdout": out.rstrip("\n"),
            "stderr": stderr_msg,
            "exit_code": rc,
            "runtime_ms": elapsed_ms,
            "timed_out": timed_out,
            "workspace_snapshot": files,
            "git_snapshot": git_snap,
            "commands_history": history_copy,
        }

    def cleanup_all(self) -> None:
        with self._lock:
            sessions = list(self._sessions.values())
            self._sessions.clear()
        for sess in sessions:
            self._cleanup_session(sess)


SANDBOX_MANAGER = SandboxSessionManager()
