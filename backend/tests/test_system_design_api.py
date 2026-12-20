"""Integration tests for 4Son's System Design section (/api/system-design/*)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.database import init_db
from backend.main import app

DSA_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sample.json"
SQL_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "seed_sql_sample.json"
SD_SEED_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "4son_system_design_20.json"


@pytest.fixture()
def sd_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    db_file = tmp_path / "test_sd_4son.db"
    monkeypatch.setenv("FOURSON_DB_PATH", str(db_file))
    init_db(
        db_path=db_file,
        seed_if_empty=True,
        seed_path=DSA_SEED_PATH,
        seed_sql_if_empty=True,
        sql_seed_path=SQL_SEED_PATH,
        seed_sd_if_empty=True,
        sd_seed_path=SD_SEED_PATH,
    )
    with TestClient(app) as tc:
        yield tc


def test_sd_bank_20_questions_structure_and_filters(sd_client: TestClient) -> None:
    res = sd_client.get("/api/system-design/problems?profile_id=1")
    assert res.status_code == 200
    body = res.json()
    assert body["total_count"] == 20
    assert body["counts"]["Total"] == 20
    assert body["counts"]["Easy"] == 10
    assert body["counts"]["Medium"] == 10

    # Domain & search & difficulty filtering
    assert sd_client.get("/api/system-design/problems?difficulty=Easy").json()["total_count"] == 10
    assert sd_client.get("/api/system-design/problems?difficulty=Medium").json()["total_count"] == 10
    assert sd_client.get("/api/system-design/problems?domain=AI").json()["total_count"] >= 10
    assert sd_client.get("/api/system-design/problems?domain=Servers").json()["total_count"] >= 10
    assert sd_client.get("/api/system-design/problems?domain=Harnesses").json()["total_count"] >= 5
    assert sd_client.get("/api/system-design/problems?search=guardrails").json()["total_count"] == 1

    # Random prompt
    rnd = sd_client.get("/api/system-design/problems/random?profile_id=1&domain=AI")
    assert rnd.status_code == 200
    assert rnd.json()["slug"]

    # Every question has Mermaid charts, 4-language templates, starter diagram, rubric, and test cases
    for item in body["problems"]:
        detail = sd_client.get(f"/api/system-design/problems/{item['slug']}?profile_id=1").json()
        assert detail["mermaid_overview"].strip()
        assert detail["mermaid_reference"].strip()
        assert set(detail["templates"].keys()) == {"python", "c", "rust", "java"}
        assert len(detail["starter_diagram"]["nodes"]) >= 3
        assert len(detail["rubric"]) >= 5
        assert detail["total_test_cases"] >= 3


def test_sd_drafts_whiteboard_diagram_attempts_and_streak(sd_client: TestClient) -> None:
    detail = sd_client.get(
        "/api/system-design/problems/unified-llm-api-gateway-fallback-proxy?profile_id=1"
    ).json()
    pid = detail["id"]

    # Save design doc + node-arrow diagram + free whiteboard + rubric checks
    diag = json.dumps({"nodes": [{"id": "n1", "type": "gateway", "label": "GW", "subtitle": "15ms", "x": 40, "y": 40, "color": "violet"}], "edges": []})
    wb = json.dumps({"items": [{"id": "s1", "tool": "pen", "color": "ink", "width": 2, "points": [{"x": 10, "y": 10}, {"x": 50, "y": 50}]}]})
    save_res = sd_client.put(
        "/api/system-design/drafts",
        json={
            "profile_id": 1,
            "problem_id": pid,
            "doc_md": "# My Architecture\n- TTFB 2.5s guard",
            "diagram_json": diag,
            "whiteboard_json": wb,
            "rubric_checks": ["r1", "r2", "r3"],
        },
    )
    assert save_res.status_code == 200

    # Save notes & bookmark
    assert sd_client.put(
        "/api/system-design/notes",
        json={"profile_id": 1, "problem_id": pid, "notes_md": "Remember bulkheads", "is_bookmarked": True},
    ).status_code == 200

    # Reload and verify persistence
    reloaded = sd_client.get(
        "/api/system-design/problems/unified-llm-api-gateway-fallback-proxy?profile_id=1"
    ).json()
    assert reloaded["draft"]["doc_md"] == "# My Architecture\n- TTFB 2.5s guard"
    assert reloaded["draft"]["diagram_json"] == diag
    assert reloaded["draft"]["whiteboard_json"] == wb
    assert reloaded["draft"]["rubric_checks"] == ["r1", "r2", "r3"]
    assert reloaded["notes_md"] == "Remember bulkheads"
    assert reloaded["is_bookmarked"] is True
    assert reloaded["status"] == "Attempted"

    # Complete design attempt -> updates streak & profile stats
    att = sd_client.post(
        "/api/system-design/attempts",
        json={
            "profile_id": 1,
            "problem_id": pid,
            "doc_md": "# Final Architecture",
            "diagram_json": diag,
            "whiteboard_json": wb,
            "rubric_checks": ["r1", "r2", "r3", "r4", "r5"],
            "readiness": "Interview Ready",
            "duration_sec": 1245,
            "completed": True,
        },
    )
    assert att.status_code == 200
    att_body = att.json()
    assert att_body["checked_count"] == 5
    assert att_body["current_streak"] >= 1
    assert att_body["newly_completed"] is True

    stats = sd_client.get("/api/profiles/1/stats").json()
    assert stats["system_design"]["total_solved"] == 1
    assert stats["system_design"]["total_available"] == 20
    assert stats["system_design"]["total_attempts"] == 1


def test_sd_4_language_execution_run_and_submit(sd_client: TestClient) -> None:
    """Verify Python, C, Rust, and Java execution on SD #3 (Verdict Aggregator)."""
    detail = sd_client.get(
        "/api/system-design/problems/isolated-local-code-execution-sandbox?profile_id=1"
    ).json()
    pid = detail["id"]

    py_code = """
import sys
lines = sys.stdin.read().strip().splitlines()
lang, tl, ml, cok = lines[0].split()
tl, ml, cok = int(tl), int(ml), int(cok)
n = int(lines[1])
if cok == 0:
    print(f"CE 0/{n} 0")
else:
    if lang == "java":
        tl += 500
        ml += 128
    passed = 0
    max_rt = 0
    verdict = "AC"
    for line in lines[2:2+n]:
        ec, rt, pm, m = map(int, line.split())
        max_rt = max(max_rt, rt)
        if rt > tl:
            verdict = "TLE"; break
        if pm > ml:
            verdict = "MLE"; break
        if ec != 0:
            verdict = "RE"; break
        if m == 0:
            verdict = "WA"; break
        passed += 1
    print(f"{verdict} {passed}/{n} {max_rt}")
"""

    c_code = r"""
#include <stdio.h>
#include <string.h>
int main(void) {
    char lang[32];
    int tl, ml, cok, n;
    if (scanf("%31s %d %d %d %d", lang, &tl, &ml, &cok, &n) != 5) return 0;
    if (cok == 0) { printf("CE 0/%d 0\n", n); return 0; }
    if (strcmp(lang, "java") == 0) { tl += 500; ml += 128; }
    int passed = 0, max_rt = 0;
    const char *v = "AC";
    for (int i = 0; i < n; i++) {
        int ec, rt, pm, m;
        scanf("%d %d %d %d", &ec, &rt, &pm, &m);
        if (rt > max_rt) max_rt = rt;
        if (rt > tl) { v = "TLE"; break; }
        if (pm > ml) { v = "MLE"; break; }
        if (ec != 0) { v = "RE"; break; }
        if (m == 0) { v = "WA"; break; }
        passed++;
    }
    printf("%s %d/%d %d\n", v, passed, n, max_rt);
    return 0;
}
"""

    rust_code = """
use std::io::{self, Read};
fn main() {
    let mut s = String::new();
    io::stdin().read_to_string(&mut s).unwrap();
    let mut it = s.split_whitespace();
    let lang = it.next().unwrap();
    let mut tl: i64 = it.next().unwrap().parse().unwrap();
    let mut ml: i64 = it.next().unwrap().parse().unwrap();
    let cok: i64 = it.next().unwrap().parse().unwrap();
    let n: usize = it.next().unwrap().parse().unwrap();
    if cok == 0 {
        println!("CE 0/{} 0", n);
        return;
    }
    if lang == "java" { tl += 500; ml += 128; }
    let mut passed = 0usize;
    let mut max_rt = 0i64;
    let mut v = "AC";
    for _ in 0..n {
        let ec: i64 = it.next().unwrap().parse().unwrap();
        let rt: i64 = it.next().unwrap().parse().unwrap();
        let pm: i64 = it.next().unwrap().parse().unwrap();
        let m: i64 = it.next().unwrap().parse().unwrap();
        if rt > max_rt { max_rt = rt; }
        if rt > tl { v = "TLE"; break; }
        if pm > ml { v = "MLE"; break; }
        if ec != 0 { v = "RE"; break; }
        if m == 0 { v = "WA"; break; }
        passed += 1;
    }
    println!("{} {}/{} {}", v, passed, n, max_rt);
}
"""

    java_code = """
import java.io.*;
import java.util.*;
public class Main {
    public static void main(String[] args) throws Exception {
        Scanner sc = new Scanner(System.in);
        String lang = sc.next();
        int tl = sc.nextInt(), ml = sc.nextInt(), cok = sc.nextInt(), n = sc.nextInt();
        if (cok == 0) { System.out.println("CE 0/" + n + " 0"); return; }
        if (lang.equals("java")) { tl += 500; ml += 128; }
        int passed = 0, maxRt = 0;
        String v = "AC";
        for (int i = 0; i < n; i++) {
            int ec = sc.nextInt(), rt = sc.nextInt(), pm = sc.nextInt(), m = sc.nextInt();
            if (rt > maxRt) maxRt = rt;
            if (rt > tl) { v = "TLE"; break; }
            if (pm > ml) { v = "MLE"; break; }
            if (ec != 0) { v = "RE"; break; }
            if (m == 0) { v = "WA"; break; }
            passed++;
        }
        System.out.println(v + " " + passed + "/" + n + " " + maxRt);
    }
}
"""

    # Run sample cases first
    run_res = sd_client.post(
        "/api/system-design/execute/run",
        json={"profile_id": 1, "problem_id": pid, "language": "python", "code": py_code},
    )
    assert run_res.status_code == 200
    assert run_res.json()["status"] == "Accepted"

    # Submit all 4 languages!
    for lang, code in (
        ("python", py_code),
        ("c", c_code),
        ("rust", rust_code),
        ("java", java_code),
    ):
        assert sd_client.put(
            "/api/system-design/code-drafts",
            json={"profile_id": 1, "problem_id": pid, "language": lang, "code": code},
        ).status_code == 200

        sub = sd_client.post(
            "/api/system-design/execute/submit",
            json={"profile_id": 1, "problem_id": pid, "language": lang, "code": code},
        )
        assert sub.status_code == 200, f"{lang} failed: {sub.text}"
        assert sub.json()["status"] == "Accepted", f"{lang} verdict: {sub.json()}"

    # Confirm all 4 languages appear as solved on detail & profile stats
    refreshed = sd_client.get(
        "/api/system-design/problems/isolated-local-code-execution-sandbox?profile_id=1"
    ).json()
    assert refreshed["solved_languages"] == ["python", "c", "rust", "java"]
    assert refreshed["status"] == "Solved"

    stats = sd_client.get("/api/profiles/1/stats").json()
    assert stats["system_design"]["languages"] == {"python": 1, "c": 1, "rust": 1, "java": 1}
