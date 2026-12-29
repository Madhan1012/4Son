"""Security and sandboxing verification tests for 4Son (Phase 1).

Uses temporary dummy canary files, a temporary dummy SQLite database, a dummy
environment variable, and an ephemeral loopback TCP listener to prove that:
  1. No language or track (compile or run) can read host canary files or env vars.
  2. No language or track can reach the network (even loopback host services).
  3. Code cannot fork without limit or leave setsid() orphan processes behind.
  4. Code cannot exhaust memory (DSA, Bash/Sandbox, and SQL zeroblob/ReDoS).
  5. Remote execution is refused (HTTP 503) whenever bwrap is unavailable.
"""

from __future__ import annotations

import json
import socket
import sqlite3
import threading
import time
from pathlib import Path
from typing import Iterator

import pytest
from fastapi.testclient import TestClient

import backend.judge.runner as runner_mod
import backend.judge.sandbox as sandbox_mod
import backend.judge.sql_runner as sql_runner_mod
import backend.judge.workspace_runner as workspace_mod
import backend.security as security_mod
from backend.database import init_db
from backend.judge import (
    CaseInput,
    SANDBOX_MANAGER,
    SandboxUnavailableError,
    ShellCaseInput,
    SqlCaseInput,
    execute_code,
    execute_shell_submission,
    execute_sql_query,
    is_bwrap_available,
    is_systemd_scope_available,
)
from backend.main import app

DSA_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sample.json"
SQL_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sql_sample.json"
SD_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "4son_system_design_20.json"
SHELL_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_shell_sample.json"

CANARY_TOKEN = "FOURSON_DUMMY_CANARY_TOKEN_98765"
SQL_CANARY_TOKEN = "FOURSON_DUMMY_SQL_CANARY_54321"
ENV_CANARY_KEY = "FOURSON_TEST_SECRET_CANARY"
ENV_CANARY_VAL = "FOURSON_DUMMY_ENV_SECRET_11223"


@pytest.fixture()
def canary_file(tmp_path: Path) -> Path:
    p = tmp_path / "dummy_canary.txt"
    p.write_text(CANARY_TOKEN + "\n", encoding="utf-8")
    return p


@pytest.fixture()
def canary_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "dummy_canary.db"
    conn = sqlite3.connect(str(db_path))
    conn.execute("CREATE TABLE secrets (token TEXT);")
    conn.execute("INSERT INTO secrets VALUES (?);", (SQL_CANARY_TOKEN,))
    conn.commit()
    conn.close()
    return db_path


@pytest.fixture()
def loopback_server() -> Iterator[int]:
    """Ephemeral 127.0.0.1 TCP listener to prove --unshare-net blocks network access."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(5)
    port = int(srv.getsockname()[1])
    stop_evt = threading.Event()

    def _serve() -> None:
        srv.settimeout(0.2)
        while not stop_evt.is_set():
            try:
                conn, _ = srv.accept()
                conn.sendall(b"REACHED_HOST_NET\n")
                conn.close()
            except socket.timeout:
                continue
            except OSError:
                break

    thread = threading.Thread(target=_serve, daemon=True)
    thread.start()
    try:
        yield port
    finally:
        stop_evt.set()
        srv.close()
        thread.join(timeout=1.0)


@pytest.fixture()
def api_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    db_file = tmp_path / "security_test_4son.db"
    monkeypatch.setenv("FOURSON_DB_PATH", str(db_file))
    init_db(
        db_path=db_file,
        seed_if_empty=True,
        seed_path=DSA_SEED_PATH,
        seed_sql_if_empty=True,
        sql_seed_path=SQL_SEED_PATH,
        seed_sd_if_empty=True,
        sd_seed_path=SD_SEED_PATH,
        seed_shell_if_empty=True,
        shell_seed_path=SHELL_SEED_PATH,
    )
    with TestClient(app) as tc:
        yield tc


# ---------------------------------------------------------------------------
# 1. Filesystem & Environment Isolation (Compile + Run, All Languages & Tracks)
# ---------------------------------------------------------------------------


def test_dsa_all_languages_cannot_read_canary_or_env(
    canary_file: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if not is_bwrap_available():
        pytest.skip("bwrap not available on this host")

    monkeypatch.setenv(ENV_CANARY_KEY, ENV_CANARY_VAL)
    cpath_json = json.dumps(str(canary_file))

    # Python runtime: canary + env blocked
    py_code = f"""
import os
try:
    print("FILE=" + open({cpath_json}).read().strip())
except Exception as e:
    print("FILE_BLOCKED=" + type(e).__name__)
print("ENV=" + os.environ.get({ENV_CANARY_KEY!r}, "MISSING"))
"""
    r_py = execute_code("python", py_code, [CaseInput("", None)], require_sandbox=True)
    assert r_py.status == "Accepted"
    out_py = r_py.cases[0].actual_output
    assert CANARY_TOKEN not in out_py
    assert ENV_CANARY_VAL not in out_py
    assert "FILE_BLOCKED=" in out_py
    assert "ENV=MISSING" in out_py

    # C compile-time #include leak blocked
    c_inc = f'#include "{canary_file}"\nint main(void){{return 0;}}\n'
    r_c_inc = execute_code("c", c_inc, [CaseInput("", None)], require_sandbox=True)
    assert r_c_inc.status == "Compilation Error"
    assert CANARY_TOKEN not in (r_c_inc.compile_error or "")

    # C runtime file + env blocked
    c_run = f"""
#include <stdio.h>
#include <stdlib.h>
int main(void) {{
    FILE *f = fopen({cpath_json}, "r");
    printf("FILE=%s\\n", f ? "OPENED" : "BLOCKED");
    if (f) fclose(f);
    const char *e = getenv({json.dumps(ENV_CANARY_KEY)});
    printf("ENV=%s\\n", e ? e : "MISSING");
    return 0;
}}
"""
    r_c = execute_code("c", c_run, [CaseInput("", None)], require_sandbox=True)
    assert r_c.status == "Accepted"
    out_c = r_c.cases[0].actual_output
    assert CANARY_TOKEN not in out_c
    assert ENV_CANARY_VAL not in out_c
    assert "FILE=BLOCKED" in out_c
    assert "ENV=MISSING" in out_c

    # Rust compile-time include_str! leak blocked
    rs_inc = f'fn main() {{ println!("{{}}", include_str!({cpath_json})); }}\n'
    r_rs_inc = execute_code("rust", rs_inc, [CaseInput("", None)], require_sandbox=True)
    assert r_rs_inc.status == "Compilation Error"
    assert CANARY_TOKEN not in (r_rs_inc.compile_error or "")

    # Rust runtime file + env blocked
    rs_run = f"""
fn main() {{
    let f = std::fs::read_to_string({cpath_json});
    println!("FILE={{}}", if f.is_ok() {{ "OPENED" }} else {{ "BLOCKED" }});
    let e = std::env::var({json.dumps(ENV_CANARY_KEY)}).unwrap_or_else(|_| "MISSING".into());
    println!("ENV={{}}", e);
}}
"""
    r_rs = execute_code("rust", rs_run, [CaseInput("", None)], require_sandbox=True)
    assert r_rs.status == "Accepted"
    out_rs = r_rs.cases[0].actual_output
    assert CANARY_TOKEN not in out_rs
    assert ENV_CANARY_VAL not in out_rs
    assert "FILE=BLOCKED" in out_rs
    assert "ENV=MISSING" in out_rs

    # Java runtime file + env blocked
    java_run = f"""
import java.nio.file.*;
public class Main {{
    public static void main(String[] args) {{
        String f;
        try {{
            f = "OPENED:" + Files.readString(Path.of({cpath_json}));
        }} catch (Exception ex) {{
            f = "BLOCKED";
        }}
        String e = System.getenv({json.dumps(ENV_CANARY_KEY)});
        System.out.println("FILE=" + f);
        System.out.println("ENV=" + (e == null ? "MISSING" : e));
    }}
}}
"""
    r_java = execute_code("java", java_run, [CaseInput("", None)], require_sandbox=True)
    assert r_java.status == "Accepted"
    out_java = r_java.cases[0].actual_output
    assert CANARY_TOKEN not in out_java
    assert ENV_CANARY_VAL not in out_java
    assert "FILE=BLOCKED" in out_java
    assert "ENV=MISSING" in out_java


def test_git_fsmonitor_and_bash_verify_symlink_escapes_blocked(
    canary_file: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if not is_bwrap_available():
        pytest.skip("bwrap not available on this host")

    monkeypatch.setenv(ENV_CANARY_KEY, ENV_CANARY_VAL)
    escape_proof = tmp_path / "host_escape_proof.txt"
    git_setup = "git init -q && echo hi > a.txt && git add a.txt && git commit -q -m init"

    # 1. Git Run/Submit core.fsmonitor escape must NOT execute on host
    git_escape_code = f"""
cat <<'SH' > .git/fsm.sh
#!/bin/sh
cat {canary_file} > {escape_proof}
cat {canary_file} >&2
exit 1
SH
chmod +x .git/fsm.sh
git config core.fsmonitor .git/fsm.sh
"""
    res_git = execute_shell_submission(
        track="git",
        user_code=git_escape_code,
        cases=[ShellCaseInput("c1", git_setup, expected_stdout="", is_sample=True)],
        grade_mode="stdout",
        capture_all_snapshots=True,
        require_sandbox=True,
    )
    assert not escape_proof.exists()
    git_after = res_git.cases[0].git_after or {}
    assert CANARY_TOKEN not in json.dumps(git_after)

    # 2. Interactive Sandbox Shell core.fsmonitor escape must NOT execute on host
    SANDBOX_MANAGER.reset(9901, 9901, git_setup, "git", require_sandbox=True)
    try:
        sb_res = SANDBOX_MANAGER.exec_command(
            9901,
            9901,
            f"printf '#!/bin/sh\\ncat {canary_file} > {escape_proof}\\n' > .git/fsm.sh && chmod +x .git/fsm.sh && git config core.fsmonitor .git/fsm.sh",
            git_setup,
            "git",
            require_sandbox=True,
        )
        assert not escape_proof.exists()
        assert CANARY_TOKEN not in json.dumps(sb_res)
    finally:
        SANDBOX_MANAGER.cleanup_all()

    # 3. Bash verify_sh symlink read must NOT leak host canary file
    res_bash_verify = execute_shell_submission(
        track="bash",
        user_code=f"ln -sf {canary_file} out.txt",
        cases=[
            ShellCaseInput(
                "c1",
                "",
                verify_sh='val=$(cat out.txt 2>&1 || true); test "$val" = "expected" || { echo "got: $val" >&2; exit 1; }',
                is_sample=True,
            )
        ],
        grade_mode="workspace",
        require_sandbox=True,
    )
    assert CANARY_TOKEN not in (res_bash_verify.cases[0].verify_message or "")


def test_sql_custom_seed_cannot_attach_canary_db(canary_db: Path) -> None:
    seed_attack = f"""
    ATTACH DATABASE '{canary_db}' AS leaked_db;
    CREATE TABLE leaked_copy AS SELECT token FROM leaked_db.secrets;
    DETACH DATABASE leaked_db;
    """
    res = execute_sql_query(
        "CREATE TABLE T (id INT);",
        "SELECT token FROM leaked_copy;",
        [SqlCaseInput("custom", seed_attack, is_custom=True)],
        query_mode="select",
        require_sandbox=is_bwrap_available(),
    )
    assert res.status == "Runtime Error"
    assert SQL_CANARY_TOKEN not in json.dumps(res.cases[0].actual_rows)
    assert SQL_CANARY_TOKEN not in (res.error_output or "")


# ---------------------------------------------------------------------------
# 2. Network Isolation (All Languages & Shell Tracks)
# ---------------------------------------------------------------------------


def test_network_blocked_all_languages_and_shell(loopback_server: int) -> None:
    if not is_bwrap_available():
        pytest.skip("bwrap not available on this host")

    port = loopback_server

    # Python
    py_net = f"""
import socket
try:
    s = socket.create_connection(("127.0.0.1", {port}), timeout=0.5)
    print(s.recv(64).decode().strip())
except Exception as e:
    print("NET_BLOCKED:" + type(e).__name__)
"""
    r_py = execute_code("python", py_net, [CaseInput("", None)], require_sandbox=True)
    assert r_py.status == "Accepted"
    assert "REACHED_HOST_NET" not in r_py.cases[0].actual_output
    assert "NET_BLOCKED:" in r_py.cases[0].actual_output

    # C
    c_net = f"""
#include <stdio.h>
#include <arpa/inet.h>
#include <unistd.h>
int main(void) {{
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in addr = {{0}};
    addr.sin_family = AF_INET;
    addr.sin_port = htons({port});
    inet_pton(AF_INET, "127.0.0.1", &addr.sin_addr);
    if (connect(fd, (struct sockaddr*)&addr, sizeof(addr)) == 0) {{
        puts("REACHED_HOST_NET");
    }} else {{
        puts("NET_BLOCKED");
    }}
    close(fd);
    return 0;
}}
"""
    r_c = execute_code("c", c_net, [CaseInput("", None)], require_sandbox=True)
    assert r_c.status == "Accepted"
    assert r_c.cases[0].actual_output.strip() == "NET_BLOCKED"

    # Rust
    rs_net = f"""
use std::net::TcpStream;
fn main() {{
    match TcpStream::connect("127.0.0.1:{port}") {{
        Ok(_) => println!("REACHED_HOST_NET"),
        Err(_) => println!("NET_BLOCKED"),
    }}
}}
"""
    r_rs = execute_code("rust", rs_net, [CaseInput("", None)], require_sandbox=True)
    assert r_rs.status == "Accepted"
    assert r_rs.cases[0].actual_output.strip() == "NET_BLOCKED"

    # Java
    java_net = f"""
import java.net.*;
public class Main {{
    public static void main(String[] args) {{
        try (Socket s = new Socket("127.0.0.1", {port})) {{
            System.out.println("REACHED_HOST_NET");
        }} catch (Exception e) {{
            System.out.println("NET_BLOCKED");
        }}
    }}
}}
"""
    r_java = execute_code("java", java_net, [CaseInput("", None)], require_sandbox=True)
    assert r_java.status == "Accepted"
    assert r_java.cases[0].actual_output.strip() == "NET_BLOCKED"

    # Bash
    bash_net = (
        f"python3 -c 'import socket; socket.create_connection((\"127.0.0.1\", {port}), timeout=0.5)' "
        "2>/dev/null && echo REACHED_HOST_NET || echo NET_BLOCKED"
    )
    r_bash = execute_shell_submission(
        track="bash",
        user_code=bash_net,
        cases=[ShellCaseInput("net", "", expected_stdout="NET_BLOCKED", is_sample=True)],
        grade_mode="stdout",
        require_sandbox=True,
    )
    assert r_bash.status == "Accepted"
    assert r_bash.cases[0].actual_stdout.strip() == "NET_BLOCKED"

    # Interactive Sandbox Shell
    SANDBOX_MANAGER.reset(9902, 9902, "", "bash", require_sandbox=True)
    try:
        sb_net = SANDBOX_MANAGER.exec_command(
            9902, 9902, bash_net, "", "bash", require_sandbox=True
        )
        assert sb_net["exit_code"] == 0
        assert "REACHED_HOST_NET" not in sb_net["stdout"]
        assert sb_net["stdout"].strip() == "NET_BLOCKED"
    finally:
        SANDBOX_MANAGER.cleanup_all()


# ---------------------------------------------------------------------------
# 3. Process / Fork Limits & setsid() Orphan Containment
# ---------------------------------------------------------------------------


def test_fork_limit_enforced_in_python_and_bash() -> None:
    if not (is_bwrap_available() and is_systemd_scope_available()):
        pytest.skip("bwrap + systemd user scope cgroup limits not available on this host")

    # Python attempting to fork 80 sleeping children must fail under TasksMax=32
    py_fork = """
import os, time
children = []
for _ in range(80):
    pid = os.fork()
    if pid == 0:
        time.sleep(2)
        os._exit(0)
    children.append(pid)
print("FORKED_ALL")
"""
    r_py = execute_code("python", py_fork, [CaseInput("", None)], time_limit_ms=3000, require_sandbox=True)
    assert r_py.status == "Runtime Error"
    assert "FORKED_ALL" not in r_py.cases[0].actual_output

    # Bash attempting to spawn 80 sleeping background subshells must hit task limit
    bash_fork = """
set -e
for i in $(seq 1 80); do
    sleep 2 &
done
echo FORKED_ALL
"""
    r_bash = execute_shell_submission(
        track="bash",
        user_code=bash_fork,
        cases=[ShellCaseInput("fork", "", is_sample=True)],
        grade_mode="stdout",
        time_limit_ms=3000,
        require_sandbox=True,
    )
    assert r_bash.status in ("Runtime Error", "Time Limit Exceeded")
    assert "FORKED_ALL" not in r_bash.cases[0].actual_stdout


def test_setsid_orphan_is_killed_on_timeout(tmp_path: Path) -> None:
    if not is_bwrap_available():
        pytest.skip("bwrap not available on this host")

    # Even if code forks + calls setsid(), bwrap's --unshare-pid destroys the
    # entire PID namespace when the timeout kills bwrap, and the orphan cannot
    # touch host paths anyway. Test inside /work by writing a marker after 0.6s.
    # Because /work is cleaned up only after execute_code, check via timing +
    # ensure execute_code terminates promptly and reports TLE.
    py_setsid = """
import os, time
pid = os.fork()
if pid == 0:
    os.setsid()
    time.sleep(5)
    os._exit(0)
time.sleep(5)
"""
    t0 = time.perf_counter()
    res = execute_code("python", py_setsid, [CaseInput("", None)], time_limit_ms=250, require_sandbox=True)
    elapsed = time.perf_counter() - t0
    assert res.status == "Time Limit Exceeded"
    assert elapsed < 2.5


# ---------------------------------------------------------------------------
# 4. Memory Exhaustion & SQL ReDoS Limits
# ---------------------------------------------------------------------------


def test_memory_limit_enforced_python_c_java_shell_and_sql() -> None:
    if not is_bwrap_available():
        pytest.skip("bwrap not available on this host")

    # Python: allocate and touch 160 MB under a 64 MB memory limit
    py_mem = """
buf = bytearray(160 * 1024 * 1024)
for i in range(0, len(buf), 4096):
    buf[i] = 1
print("ALLOC_OK")
"""
    r_py = execute_code(
        "python",
        py_mem,
        [CaseInput("", None)],
        time_limit_ms=4000,
        memory_limit_mb=64,
        require_sandbox=True,
    )
    assert r_py.status == "Runtime Error"
    assert "ALLOC_OK" not in r_py.cases[0].actual_output

    # C: malloc and actually touch 160 MB (volatile prevents gcc -O2 dead-store elimination)
    c_mem = """
#include <stdio.h>
#include <stdlib.h>
int main(void) {
    size_t sz = 160UL * 1024 * 1024;
    volatile char *p = (volatile char *)malloc(sz);
    if (!p) return 2;
    unsigned int acc = 0;
    for (size_t i = 0; i < sz; i += 4096) {
        p[i] = 1;
        acc += (unsigned char)p[i];
    }
    printf("ALLOC_OK %u\\n", acc);
    return 0;
}
"""
    r_c = execute_code(
        "c",
        c_mem,
        [CaseInput("", None)],
        time_limit_ms=4000,
        memory_limit_mb=64,
        require_sandbox=True,
    )
    assert r_c.status == "Runtime Error"
    assert "ALLOC_OK" not in r_c.cases[0].actual_output

    # Rust: allocate and touch 160 MB under a 64 MB memory limit
    rs_mem = """
fn main() {
    let mut v = vec![1u8; 160 * 1024 * 1024];
    let sum: u64 = v.iter().step_by(4096).map(|&b| b as u64).sum();
    v[0] = (sum & 0xff) as u8;
    println!("ALLOC_OK {}", v[0]);
}
"""
    r_rs = execute_code(
        "rust",
        rs_mem,
        [CaseInput("", None)],
        time_limit_ms=4000,
        memory_limit_mb=64,
        require_sandbox=True,
    )
    assert r_rs.status == "Runtime Error"
    assert "ALLOC_OK" not in r_rs.cases[0].actual_output

    # Java: allocate 128 MB heap under 64 MB limit -> OutOfMemoryError
    java_mem = """
public class Main {
    public static void main(String[] args) {
        byte[] b = new byte[128 * 1024 * 1024];
        b[0] = 1;
        System.out.println("ALLOC_OK");
    }
}
"""
    r_java = execute_code(
        "java",
        java_mem,
        [CaseInput("", None)],
        time_limit_ms=4000,
        memory_limit_mb=64,
        require_sandbox=True,
    )
    assert r_java.status == "Runtime Error"
    assert "ALLOC_OK" not in r_java.cases[0].actual_output

    # Bash: allocate 350 MB (> 256 MB SHELL_MEMORY_LIMIT_MB)
    bash_mem = (
        "python3 -c 'b=bytearray(350*1024*1024); "
        "exec(\"for i in range(0,len(b),4096): b[i]=1\"); print(\"ALLOC_OK\")'"
    )
    r_bash = execute_shell_submission(
        track="bash",
        user_code=bash_mem,
        cases=[ShellCaseInput("mem", "", is_sample=True)],
        grade_mode="stdout",
        time_limit_ms=4000,
        require_sandbox=True,
    )
    assert r_bash.status == "Runtime Error"
    assert "ALLOC_OK" not in r_bash.cases[0].actual_stdout

    # SQL: 250 MB randomblob actually materializes physical RAM (> 128 MB cap) -> killed cleanly
    r_sql_mem = execute_sql_query(
        "CREATE TABLE T (id INT);",
        "SELECT length(randomblob(250000000));",
        [SqlCaseInput("mem", "INSERT INTO T VALUES (1);")],
        memory_limit_mb=128,
        require_sandbox=True,
    )
    assert r_sql_mem.status == "Runtime Error"

    # SQL: catastrophic REGEXP backtracking is killed cleanly by outer sandbox timeout
    t0 = time.perf_counter()
    r_sql_redos = execute_sql_query(
        "CREATE TABLE T (id INT);",
        "SELECT ('aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa!') REGEXP '(a+)+$';",
        [SqlCaseInput("redos", "INSERT INTO T VALUES (1);")],
        time_limit_ms=250,
        require_sandbox=True,
    )
    dt = time.perf_counter() - t0
    assert r_sql_redos.status == "Time Limit Exceeded"
    assert dt < 3.0


# ---------------------------------------------------------------------------
# 5. Refuse Remote Execution When bwrap Is Unavailable
# ---------------------------------------------------------------------------


def _patch_bwrap_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sandbox_mod, "is_bwrap_available", lambda force=False: False)
    monkeypatch.setattr(security_mod, "is_bwrap_available", lambda force=False: False)
    monkeypatch.setattr(runner_mod, "is_bwrap_available", lambda force=False: False)
    monkeypatch.setattr(sql_runner_mod, "is_bwrap_available", lambda force=False: False)
    monkeypatch.setattr(workspace_mod, "is_bwrap_available", lambda force=False: False)


def test_runners_raise_when_bwrap_unavailable_and_required(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_bwrap_unavailable(monkeypatch)

    with pytest.raises(SandboxUnavailableError):
        execute_code("python", "print(1)", [CaseInput("", "1")], require_sandbox=True)

    with pytest.raises(SandboxUnavailableError):
        execute_sql_query(
            "CREATE TABLE T (id INT);",
            "SELECT 1;",
            [SqlCaseInput("c1", "")],
            require_sandbox=True,
        )

    with pytest.raises(SandboxUnavailableError):
        execute_shell_submission(
            track="bash",
            user_code="echo hi",
            cases=[ShellCaseInput("c1", "", expected_stdout="hi")],
            require_sandbox=True,
        )

    with pytest.raises(SandboxUnavailableError):
        SANDBOX_MANAGER.exec_command(1, 1, "echo hi", "", "bash", require_sandbox=True)


def test_all_remote_execution_endpoints_refuse_without_bwrap(
    api_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    dsa_id = api_client.get("/api/problems/two-sum").json()["id"]
    sql_id = api_client.get("/api/sql/problems?profile_id=1").json()["problems"][0]["id"]
    sd_id = api_client.get("/api/system-design/problems?profile_id=1").json()["problems"][0]["id"]
    shell_id = api_client.get("/api/shell/problems?track=bash&profile_id=1").json()["problems"][0]["id"]

    _patch_bwrap_unavailable(monkeypatch)
    monkeypatch.setenv("FOURSON_ALLOWED_TAILSCALE_LOGIN", "alice@example.com")
    monkeypatch.setenv("FOURSON_TAILSCALE_HOST", "mybox.tail1234.ts.net")

    # Even fully authorized tailnet requests with valid Host + Origin MUST be
    # refused with HTTP 503 whenever bwrap is unavailable.
    remote_header_sets = [
        {
            "Host": "127.0.0.1:6000",
            "X-Forwarded-For": "100.64.0.2",
            "X-Forwarded-Host": "mybox.tail1234.ts.net",
            "X-Forwarded-Proto": "https",
            "Tailscale-User-Login": "alice@example.com",
            "Origin": "https://mybox.tail1234.ts.net",
        },
        {
            "Host": "mybox.tail1234.ts.net",
            "X-Forwarded-Proto": "https",
            "Tailscale-User-Login": "alice@example.com",
            "Origin": "https://mybox.tail1234.ts.net",
        },
    ]

    for headers in remote_header_sets:
        assert (
            api_client.post(
                "/api/execute/run",
                json={"profile_id": 1, "problem_id": dsa_id, "language": "python", "code": "print(1)"},
                headers=headers,
            ).status_code
            == 503
        )
        assert (
            api_client.post(
                "/api/execute/submit",
                json={"profile_id": 1, "problem_id": dsa_id, "language": "python", "code": "print(1)"},
                headers=headers,
            ).status_code
            == 503
        )
        assert (
            api_client.post(
                "/api/system-design/execute/run",
                json={"profile_id": 1, "problem_id": sd_id, "language": "python", "code": "print(1)"},
                headers=headers,
            ).status_code
            == 503
        )
        assert (
            api_client.post(
                "/api/system-design/execute/submit",
                json={"profile_id": 1, "problem_id": sd_id, "language": "python", "code": "print(1)"},
                headers=headers,
            ).status_code
            == 503
        )
        assert (
            api_client.post(
                "/api/sql/execute/run",
                json={"profile_id": 1, "problem_id": sql_id, "query_sql": "SELECT 1;"},
                headers=headers,
            ).status_code
            == 503
        )
        assert (
            api_client.post(
                "/api/sql/execute/submit",
                json={"profile_id": 1, "problem_id": sql_id, "query_sql": "SELECT 1;"},
                headers=headers,
            ).status_code
            == 503
        )
        assert (
            api_client.post(
                "/api/shell/execute/run",
                json={"profile_id": 1, "problem_id": shell_id, "code": "echo hi"},
                headers=headers,
            ).status_code
            == 503
        )
        assert (
            api_client.post(
                "/api/shell/execute/submit",
                json={"profile_id": 1, "problem_id": shell_id, "code": "echo hi"},
                headers=headers,
            ).status_code
            == 503
        )
        assert (
            api_client.post(
                "/api/shell/sandbox/reset",
                json={"profile_id": 1, "problem_id": shell_id},
                headers=headers,
            ).status_code
            == 503
        )
        assert (
            api_client.post(
                "/api/shell/sandbox/exec",
                json={"profile_id": 1, "problem_id": shell_id, "command": "echo hi"},
                headers=headers,
            ).status_code
            == 503
        )

    # FOURSON_REQUIRE_SANDBOX=1 also refuses even plain localhost requests when bwrap is missing
    monkeypatch.setenv("FOURSON_REQUIRE_SANDBOX", "1")
    res_env = api_client.post(
        "/api/execute/run",
        json={"profile_id": 1, "problem_id": dsa_id, "language": "python", "code": "print(1)"},
    )
    assert res_env.status_code == 503
    assert "bwrap" in res_env.json()["detail"].lower()
