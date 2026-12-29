"""Shared Linux bubblewrap (bwrap) + cgroup v2 / rlimit sandbox runner for 4Son.

All untrusted code compilation and execution (DSA, System Design lab, Bash, Git,
interactive Sandbox shell, and SQL) routes through this module so every track
gets the same baseline isolation:
  - No network (--unshare-net)
  - Isolated PID, IPC, and UTS namespaces (--unshare-pid --unshare-ipc --unshare-uts)
  - Minimal read-only system mounts and a temporary writable working directory
  - Cleared environment (--clearenv) with an explicit minimal allowlist
  - Resource limits: cgroup v2 TasksMax + MemoryMax (via systemd-run --user --scope)
    plus RLIMIT_CPU, RLIMIT_FSIZE, RLIMIT_NOFILE, RLIMIT_CORE, and wall-clock kill
"""

from __future__ import annotations

import math
import os
import resource
import shutil
import signal
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

MAX_OUTPUT_BYTES = 64 * 1024  # 64 KB cap per stream
INLINE_STDIN_THRESHOLD = 32 * 1024
TRUNCATION_NOTICE = "\n...[output truncated at 64 KB]"

_BASE_RO_DIRS = ("/usr", "/bin", "/lib", "/lib64", "/etc/alternatives")
_BASE_RO_FILES = ("/etc/ld.so.cache", "/etc/localtime")

_PROBE_LOCK = threading.Lock()
_BWRAP_OK_CACHE: bool | None = None
_SYSTEMD_SCOPE_OK_CACHE: bool | None = None
_RUST_SYSROOT_CACHE: tuple[bool, Path | None] | None = None
_JAVA_CONF_CACHE: tuple[bool, Path | None] | None = None


class SandboxUnavailableError(RuntimeError):
    """Raised when bubblewrap (bwrap) is unavailable and unsandboxed execution is refused."""


@dataclass(frozen=True)
class SandboxLimits:
    """Resource limits applied to a single sandboxed command invocation."""

    timeout_ms: int = 2000
    cpu_limit_sec: int | None = None
    memory_mb: int = 256
    tasks_max: int = 32
    fsize_mb: int = 16
    tmpfs_mb: int = 32
    nofile: int = 256
    allow_large_virtual_memory: bool = False
    use_cgroup: bool = True


@dataclass(frozen=True)
class SandboxedRunResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool
    elapsed_ms: int
    used_bwrap: bool
    used_cgroup: bool


def env_requires_sandbox() -> bool:
    """Return True when FOURSON_REQUIRE_SANDBOX forces bwrap even for localhost calls."""
    val = os.environ.get("FOURSON_REQUIRE_SANDBOX", "").strip().lower()
    return val in ("1", "true", "yes", "on")


def reset_sandbox_caches() -> None:
    """Clear cached capability probes (mainly useful for tests)."""
    global _BWRAP_OK_CACHE, _SYSTEMD_SCOPE_OK_CACHE, _RUST_SYSROOT_CACHE, _JAVA_CONF_CACHE
    with _PROBE_LOCK:
        _BWRAP_OK_CACHE = None
        _SYSTEMD_SCOPE_OK_CACHE = None
        _RUST_SYSROOT_CACHE = None
        _JAVA_CONF_CACHE = None


def is_bwrap_available(force: bool = False) -> bool:
    """Probe whether bubblewrap works with unshared network/PID/IPC/UTS namespaces."""
    global _BWRAP_OK_CACHE
    with _PROBE_LOCK:
        if _BWRAP_OK_CACHE is not None and not force:
            return _BWRAP_OK_CACHE

    bwrap_bin = shutil.which("bwrap")
    if not bwrap_bin:
        with _PROBE_LOCK:
            _BWRAP_OK_CACHE = False
        return False

    cmd: list[str] = [bwrap_bin]
    for ro_dir in _BASE_RO_DIRS:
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
            "--unshare-ipc",
            "--unshare-uts",
            "--hostname",
            "sandbox",
            "--die-with-parent",
            "--new-session",
            "--clearenv",
            "--setenv",
            "PATH",
            "/usr/bin:/bin",
            "/bin/sh",
            "-c",
            "echo BWRAP_OK",
        ]
    )
    ok = False
    try:
        res = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=3,
            check=False,
        )
        ok = res.returncode == 0 and b"BWRAP_OK" in res.stdout
    except Exception:
        ok = False

    with _PROBE_LOCK:
        _BWRAP_OK_CACHE = ok
    return ok


def is_systemd_scope_available(force: bool = False) -> bool:
    """Probe whether systemd-run --user --scope can enforce per-run TasksMax & MemoryMax."""
    global _SYSTEMD_SCOPE_OK_CACHE
    with _PROBE_LOCK:
        if _SYSTEMD_SCOPE_OK_CACHE is not None and not force:
            return _SYSTEMD_SCOPE_OK_CACHE

    sd_bin = shutil.which("systemd-run")
    if not sd_bin:
        with _PROBE_LOCK:
            _SYSTEMD_SCOPE_OK_CACHE = False
        return False

    ok = False
    try:
        res = subprocess.run(
            [
                sd_bin,
                "--user",
                "--scope",
                "-q",
                "-p",
                "TasksMax=32",
                "-p",
                "MemoryMax=128M",
                "-p",
                "MemorySwapMax=0",
                "--",
                "/bin/true",
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=4,
            check=False,
        )
        ok = res.returncode == 0
    except Exception:
        ok = False

    with _PROBE_LOCK:
        _SYSTEMD_SCOPE_OK_CACHE = ok
    return ok


def resolve_rust_sysroot(force: bool = False) -> Path | None:
    """Resolve the active rustc sysroot directory (handles rustup toolchains outside /usr)."""
    global _RUST_SYSROOT_CACHE
    with _PROBE_LOCK:
        if _RUST_SYSROOT_CACHE is not None and not force:
            return _RUST_SYSROOT_CACHE[1]

    rustc_bin = shutil.which("rustc")
    sysroot: Path | None = None
    if rustc_bin:
        try:
            res = subprocess.run(
                [rustc_bin, "--print", "sysroot"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=5,
                check=False,
            )
            if res.returncode == 0:
                candidate = Path(res.stdout.strip()).resolve()
                if candidate.is_dir() and (candidate / "bin" / "rustc").exists():
                    sysroot = candidate
        except Exception:
            sysroot = None

    with _PROBE_LOCK:
        _RUST_SYSROOT_CACHE = (True, sysroot)
    return sysroot


def resolve_java_conf_dir(force: bool = False) -> Path | None:
    """Resolve OpenJDK's conf directory when it symlinks into /etc/java* outside /usr."""
    global _JAVA_CONF_CACHE
    with _PROBE_LOCK:
        if _JAVA_CONF_CACHE is not None and not force:
            return _JAVA_CONF_CACHE[1]

    java_bin = shutil.which("java") or shutil.which("javac")
    conf_dir: Path | None = None
    if java_bin:
        try:
            real_java = Path(java_bin).resolve()
            candidate = (real_java.parent.parent / "conf").resolve()
            if candidate.is_dir():
                conf_dir = candidate
        except Exception:
            conf_dir = None

    with _PROBE_LOCK:
        _JAVA_CONF_CACHE = (True, conf_dir)
    return conf_dir


def sandbox_status(refresh: bool = False) -> dict[str, Any]:
    """Return current sandbox capabilities for API health/diagnostics."""
    bwrap_ok = is_bwrap_available(force=refresh)
    cgroup_ok = is_systemd_scope_available(force=refresh) if bwrap_ok else False
    return {
        "bwrap_available": bwrap_ok,
        "sandbox_mode": "bubblewrap" if bwrap_ok else "rlimit_fallback",
        "cgroup_limits_available": cgroup_ok,
        "require_sandbox": env_requires_sandbox(),
    }


def _read_capped_stream(stream: Any, chunks: list[bytes], state: dict[str, Any]) -> None:
    """Read stream up to MAX_OUTPUT_BYTES, then drain remaining bytes without buffering."""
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
    """Terminate a subprocess and its entire process group cleanly."""
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def _set_rlimit_clamped(res_key: int, soft_target: int, hard_target: int) -> None:
    try:
        _, cur_hard = resource.getrlimit(res_key)
        hard = (
            hard_target
            if cur_hard == resource.RLIM_INFINITY
            else min(cur_hard, hard_target)
        )
        soft = min(soft_target, hard)
        resource.setrlimit(res_key, (soft, hard))
    except (ValueError, OSError):
        pass


def _make_preexec_fn(
    limits: SandboxLimits,
    *,
    apply_rlimit_as: bool,
) -> Any:
    cpu_sec = (
        limits.cpu_limit_sec
        if limits.cpu_limit_sec is not None
        else max(2, int(math.ceil(limits.timeout_ms / 1000.0)) + 1)
    )
    fsize_bytes = max(1, limits.fsize_mb) * 1024 * 1024
    nofile = max(64, limits.nofile)
    as_bytes = max(64, limits.memory_mb) * 1024 * 1024

    def _apply() -> None:
        _set_rlimit_clamped(resource.RLIMIT_CPU, cpu_sec, cpu_sec + 1)
        _set_rlimit_clamped(resource.RLIMIT_FSIZE, fsize_bytes, fsize_bytes)
        _set_rlimit_clamped(resource.RLIMIT_NOFILE, nofile, nofile)
        _set_rlimit_clamped(resource.RLIMIT_CORE, 0, 0)
        if apply_rlimit_as and not limits.allow_large_virtual_memory:
            _set_rlimit_clamped(resource.RLIMIT_AS, as_bytes, as_bytes)

    return _apply


def _is_under_usr(path: Path) -> bool:
    try:
        path.resolve().relative_to(Path("/usr"))
        return True
    except ValueError:
        return False


def build_bwrap_command(
    inner_cmd: Sequence[str],
    *,
    chdir: str,
    env: dict[str, str],
    rw_mounts: Sequence[tuple[Path, str]] = (),
    ro_mounts: Sequence[tuple[Path, str]] = (),
    tmpfs_mounts: Sequence[tuple[str, int]] = (("/tmp", 32),),
    include_rust_sysroot: bool = False,
    include_java_conf: bool = False,
) -> list[str]:
    """Assemble a bubblewrap invocation with strict namespace, filesystem, and env isolation."""
    bwrap_bin = shutil.which("bwrap") or "/usr/bin/bwrap"
    cmd: list[str] = [bwrap_bin]

    for ro_dir in _BASE_RO_DIRS:
        if Path(ro_dir).exists():
            cmd.extend(["--ro-bind", ro_dir, ro_dir])

    for ro_file in _BASE_RO_FILES:
        if Path(ro_file).exists():
            cmd.extend(["--ro-bind", ro_file, ro_file])

    if include_java_conf:
        java_conf = resolve_java_conf_dir()
        if java_conf is not None and not _is_under_usr(java_conf):
            cmd.extend(["--ro-bind", str(java_conf), str(java_conf)])

    if include_rust_sysroot:
        rust_sysroot = resolve_rust_sysroot()
        if rust_sysroot is not None and not _is_under_usr(rust_sysroot):
            cmd.extend(["--ro-bind", str(rust_sysroot), "/opt/rust"])

    cmd.extend(["--dev", "/dev", "--proc", "/proc"])

    for dst, size_mb in tmpfs_mounts:
        cmd.extend(["--size", str(max(1, size_mb) * 1024 * 1024), "--tmpfs", dst])

    for src, dst in ro_mounts:
        cmd.extend(["--ro-bind", str(src), dst])

    for src, dst in rw_mounts:
        cmd.extend(["--bind", str(src), dst])

    cmd.extend(
        [
            "--chdir",
            chdir,
            "--unshare-net",
            "--unshare-pid",
            "--unshare-ipc",
            "--unshare-uts",
            "--hostname",
            "sandbox",
            "--die-with-parent",
            "--new-session",
            "--clearenv",
        ]
    )

    for k, v in env.items():
        cmd.extend(["--setenv", k, v])

    cmd.extend(inner_cmd)
    return cmd


def _wrap_with_systemd_scope(cmd: Sequence[str], limits: SandboxLimits) -> list[str]:
    sd_bin = shutil.which("systemd-run") or "/usr/bin/systemd-run"
    return [
        sd_bin,
        "--user",
        "--scope",
        "-q",
        "-p",
        f"TasksMax={max(8, limits.tasks_max)}",
        "-p",
        f"MemoryMax={max(32, limits.memory_mb)}M",
        "-p",
        "MemorySwapMax=0",
        "--",
        *cmd,
    ]


def _run_popen_bounded(
    cmd: Sequence[str],
    *,
    cwd: Path,
    env: dict[str, str],
    stdin_bytes: bytes | None,
    timeout_sec: float,
    preexec_fn: Any = None,
) -> tuple[int, str, str, bool, int]:
    """Execute a subprocess with capped 64 KB streams and clean process-group timeout kill."""
    start = time.perf_counter()
    proc = subprocess.Popen(
        list(cmd),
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

    t_in: threading.Thread | None = None
    if proc.stdin is not None and stdin_bytes is not None:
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
        proc.wait(timeout=max(0.1, timeout_sec))
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_process_group(proc)
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass

    elapsed_ms = max(1, int(round((time.perf_counter() - start) * 1000)))
    t_out.join(timeout=1.5)
    t_err.join(timeout=1.5)
    if t_in is not None:
        t_in.join(timeout=0.5)

    stdout_str = b"".join(out_chunks).decode("utf-8", errors="replace")
    stderr_str = b"".join(err_chunks).decode("utf-8", errors="replace")
    if out_state["truncated"]:
        stdout_str += TRUNCATION_NOTICE
    if err_state["truncated"]:
        stderr_str += TRUNCATION_NOTICE

    rc = int(proc.returncode if proc.returncode is not None else -1)
    return rc, stdout_str, stderr_str, timed_out, elapsed_ms


def run_sandboxed(
    inner_cmd: Sequence[str],
    *,
    host_cwd: Path,
    sandbox_chdir: str,
    env: dict[str, str],
    limits: SandboxLimits,
    stdin_text: str | None = None,
    rw_mounts: Sequence[tuple[Path, str]] = (),
    ro_mounts: Sequence[tuple[Path, str]] = (),
    tmpfs_mounts: Sequence[tuple[str, int]] | None = None,
    include_rust_sysroot: bool = False,
    include_java_conf: bool = False,
    require_sandbox: bool = False,
    fallback_cmd: Sequence[str] | None = None,
    fallback_env: dict[str, str] | None = None,
) -> SandboxedRunResult:
    """Run a command inside bubblewrap (+ systemd cgroup limits when available).

    When bwrap is unavailable:
      - If require_sandbox or FOURSON_REQUIRE_SANDBOX is set, raises SandboxUnavailableError.
      - Otherwise (local dev on non-Linux hosts), falls back to scrubbed env + rlimits.
    """
    bwrap_ok = is_bwrap_available()
    must_sandbox = require_sandbox or env_requires_sandbox()
    if not bwrap_ok:
        if must_sandbox:
            raise SandboxUnavailableError(
                "Bubblewrap (bwrap) sandbox is unavailable; refusing unsandboxed execution."
            )
        # Local-only fallback (e.g. macOS dev) — never reachable for remote requests
        cmd_to_run = list(fallback_cmd if fallback_cmd is not None else inner_cmd)
        run_env = dict(fallback_env if fallback_env is not None else env)
        stdin_bytes = stdin_text.encode("utf-8") if stdin_text is not None else None
        rc, out, err, timed_out, elapsed_ms = _run_popen_bounded(
            cmd_to_run,
            cwd=host_cwd,
            env=run_env,
            stdin_bytes=stdin_bytes,
            timeout_sec=limits.timeout_ms / 1000.0,
            preexec_fn=_make_preexec_fn(limits, apply_rlimit_as=True),
        )
        return SandboxedRunResult(
            returncode=rc,
            stdout=out,
            stderr=err,
            timed_out=timed_out,
            elapsed_ms=elapsed_ms,
            used_bwrap=False,
            used_cgroup=False,
        )

    effective_tmpfs = (
        (("/tmp", limits.tmpfs_mb),) if tmpfs_mounts is None else tuple(tmpfs_mounts)
    )
    bwrap_cmd = build_bwrap_command(
        inner_cmd,
        chdir=sandbox_chdir,
        env=env,
        rw_mounts=rw_mounts,
        ro_mounts=ro_mounts,
        tmpfs_mounts=effective_tmpfs,
        include_rust_sysroot=include_rust_sysroot,
        include_java_conf=include_java_conf,
    )

    use_cgroup = bool(limits.use_cgroup and is_systemd_scope_available())
    if use_cgroup:
        final_cmd = _wrap_with_systemd_scope(bwrap_cmd, limits)
        # Keep only DBUS/XDG_RUNTIME_DIR needed by systemd-run --user on the outer wrapper;
        # the sandboxed process itself gets `--clearenv` + explicit `--setenv` via bwrap.
        outer_env: dict[str, str] = {"PATH": "/usr/bin:/bin"}
        for key in ("XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS"):
            val = os.environ.get(key)
            if val:
                outer_env[key] = val
    else:
        final_cmd = bwrap_cmd
        outer_env = {"PATH": "/usr/bin:/bin"}

    stdin_bytes = stdin_text.encode("utf-8") if stdin_text is not None else None
    preexec = _make_preexec_fn(limits, apply_rlimit_as=(not use_cgroup))
    rc, out, err, timed_out, elapsed_ms = _run_popen_bounded(
        final_cmd,
        cwd=host_cwd,
        env=outer_env,
        stdin_bytes=stdin_bytes,
        timeout_sec=limits.timeout_ms / 1000.0,
        preexec_fn=preexec,
    )

    return SandboxedRunResult(
        returncode=rc,
        stdout=out,
        stderr=err,
        timed_out=timed_out,
        elapsed_ms=elapsed_ms,
        used_bwrap=True,
        used_cgroup=use_cgroup,
    )
