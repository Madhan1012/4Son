"""Spaced repetition (SM-2), weak-topics analytics, and timed DSA+SQL mock test engine."""

from __future__ import annotations

import json
import random
import sqlite3
from datetime import date, datetime, timedelta
from typing import Any

from backend.database import SUPPORTED_LANGUAGES
from backend.judge import preview_case_tables

ALL_TRACKS = ("dsa", "sql", "bash", "git", "sd")
TRACK_HREF_PREFIX: dict[str, str] = {
    "dsa": "/problems",
    "sql": "/sql",
    "bash": "/bash",
    "git": "/git",
    "sd": "/system-design",
}
DIFFICULTY_RANK = {"Easy": 0, "Medium": 1, "Hard": 2}
MAX_INTERVAL_DAYS = 180


def _parse_iso_date(value: str | None, fallback: date) -> date:
    if not value:
        return fallback
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return fallback


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    raw = str(value).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw[:19], fmt)
        except ValueError:
            continue
    return None


# ---------------------------------------------------------------------------
# 1. SM-2 Spaced Repetition Engine
# ---------------------------------------------------------------------------


def apply_sm2_step(
    *,
    repetitions: int,
    interval_days: int,
    ease_factor: float,
    lapses: int,
    quality: int,
    review_date: date,
    immediate_on_fail: bool = False,
) -> tuple[int, int, float, int, str]:
    """Compute next (repetitions, interval_days, ease_factor, lapses, due_date_iso).

    Quality scale:
      1 = Again (failed / lapse)
      3 = Hard  (solved with struggle or multiple failed attempts)
      4 = Good  (clean solve)
      5 = Easy  (effortless recall)
    """
    q = max(1, min(5, int(quality)))
    ef = float(ease_factor)

    if q < 3:
        new_reps = 0
        new_interval = 1
        new_lapses = lapses + 1
        new_ef = round(max(1.3, ef - 0.2), 2)
        due = review_date if immediate_on_fail else (review_date + timedelta(days=1))
        return new_reps, new_interval, new_ef, new_lapses, due.isoformat()

    if q == 3:
        if repetitions == 0:
            new_interval = 1
        elif repetitions == 1:
            new_interval = 4
        else:
            new_interval = max(interval_days + 1, int(round(interval_days * 1.2)))
        new_ef = round(max(1.3, ef - 0.14), 2)
    elif q == 4:
        if repetitions == 0:
            new_interval = 2
        elif repetitions == 1:
            new_interval = 6
        else:
            new_interval = max(interval_days + 1, int(round(interval_days * ef)))
        new_ef = round(max(1.3, ef), 2)
    else:  # q == 5 (Easy)
        if repetitions == 0:
            new_interval = 4
        elif repetitions == 1:
            new_interval = 10
        else:
            new_interval = max(interval_days + 2, int(round(interval_days * ef * 1.3)))
        new_ef = round(min(3.0, ef + 0.1), 2)

    new_interval = min(MAX_INTERVAL_DAYS, max(1, new_interval))
    new_reps = repetitions + 1
    due = review_date + timedelta(days=new_interval)
    return new_reps, new_interval, new_ef, lapses, due.isoformat()


def _fetch_track_submission_events(
    conn: sqlite3.Connection,
    profile_id: int,
    track: str,
    problem_id: int | None = None,
) -> list[tuple[int, str, str]]:
    """Return chronological (problem_id, status, submitted_at) events for a track."""
    prob_filter = "AND problem_id = ?" if problem_id is not None else ""
    params: list[Any] = [profile_id]
    if problem_id is not None:
        params.append(problem_id)

    if track == "dsa":
        rows = conn.execute(
            f"""
            SELECT problem_id, status, submitted_at
            FROM submissions
            WHERE profile_id = ? {prob_filter}
            ORDER BY submitted_at ASC, id ASC
            """,
            params,
        ).fetchall()
        return [(int(r["problem_id"]), str(r["status"]), str(r["submitted_at"])) for r in rows]

    if track == "sql":
        rows = conn.execute(
            f"""
            SELECT problem_id, status, submitted_at
            FROM sql_submissions
            WHERE profile_id = ? {prob_filter}
            ORDER BY submitted_at ASC, id ASC
            """,
            params,
        ).fetchall()
        return [(int(r["problem_id"]), str(r["status"]), str(r["submitted_at"])) for r in rows]

    if track in ("bash", "git"):
        shell_params: list[Any] = [profile_id, track]
        if problem_id is not None:
            shell_params.append(problem_id)
        rows = conn.execute(
            f"""
            SELECT problem_id, status, submitted_at
            FROM shell_submissions
            WHERE profile_id = ? AND track = ? {prob_filter}
            ORDER BY submitted_at ASC, id ASC
            """,
            shell_params,
        ).fetchall()
        return [(int(r["problem_id"]), str(r["status"]), str(r["submitted_at"])) for r in rows]

    if track == "sd":
        code_rows = conn.execute(
            f"""
            SELECT problem_id, status, submitted_at
            FROM sd_code_submissions
            WHERE profile_id = ? {prob_filter}
            """,
            params,
        ).fetchall()
        att_rows = conn.execute(
            f"""
            SELECT problem_id,
                   CASE WHEN completed = 1 THEN 'Accepted' ELSE 'Attempted' END AS status,
                   submitted_at
            FROM sd_attempts
            WHERE profile_id = ? {prob_filter}
            """,
            params,
        ).fetchall()
        combined = [
            (int(r["problem_id"]), str(r["status"]), str(r["submitted_at"]))
            for r in (*code_rows, *att_rows)
        ]
        combined.sort(key=lambda x: x[2])
        return combined

    return []


def _replay_daily_sessions(
    events: list[tuple[str, str]],
    today: date,
) -> dict[str, Any]:
    """Group chronological (status, submitted_at) events by day and replay SM-2."""
    by_day: dict[str, list[tuple[str, str]]] = {}
    for status, ts in events:
        day_key = str(ts)[:10] if ts else today.isoformat()
        by_day.setdefault(day_key, []).append((status, ts))

    reps = 0
    interval = 1
    ef = 2.5
    lapses = 0
    due_iso = today.isoformat()
    last_ts = events[-1][1]
    last_verdict = events[-1][0]
    last_quality = 1

    for day_key in sorted(by_day.keys()):
        day_events = by_day[day_key]
        day_date = _parse_iso_date(day_key, today)
        had_accept = any(st == "Accepted" for st, _ in day_events)
        if had_accept:
            fails_before_accept = 0
            for st, _ in day_events:
                if st == "Accepted":
                    break
                fails_before_accept += 1
            q = 4 if fails_before_accept == 0 else 3
            reps, interval, ef, lapses, due_iso = apply_sm2_step(
                repetitions=reps,
                interval_days=interval,
                ease_factor=ef,
                lapses=lapses,
                quality=q,
                review_date=day_date,
                immediate_on_fail=False,
            )
            last_quality = q
            last_verdict = "Accepted"
        else:
            q = 1
            reps, interval, ef, lapses, due_iso = apply_sm2_step(
                repetitions=reps,
                interval_days=interval,
                ease_factor=ef,
                lapses=lapses,
                quality=q,
                review_date=day_date,
                immediate_on_fail=True,
            )
            last_quality = q
            last_verdict = day_events[-1][0]
        last_ts = day_events[-1][1]

    return {
        "repetitions": reps,
        "interval_days": interval,
        "ease_factor": ef,
        "due_date": due_iso,
        "last_reviewed_at": last_ts,
        "last_verdict": last_verdict,
        "last_quality": last_quality,
        "lapses": lapses,
    }


def record_srs_submission(
    conn: sqlite3.Connection,
    *,
    profile_id: int,
    track: str,
    problem_id: int,
    verdict: str,
    submitted_at: str,
) -> None:
    """Update a problem's spaced-repetition card live when a submission is recorded."""
    if track not in ALL_TRACKS:
        return
    sub_date = _parse_iso_date(submitted_at, date.today())
    is_accepted = verdict == "Accepted"

    existing = conn.execute(
        """
        SELECT repetitions, interval_days, ease_factor, due_date,
               last_reviewed_at, last_verdict, last_quality, lapses, suspended
        FROM srs_cards
        WHERE profile_id = ? AND track = ? AND problem_id = ?
        """,
        (profile_id, track, problem_id),
    ).fetchone()

    if existing is None:
        # Build from complete history (including the submission just inserted)
        events = [
            (st, ts)
            for _pid, st, ts in _fetch_track_submission_events(
                conn, profile_id, track, problem_id=problem_id
            )
        ]
        if not events:
            events = [(verdict, submitted_at)]
        state = _replay_daily_sessions(events, today=sub_date)
        conn.execute(
            """
            INSERT INTO srs_cards (
                profile_id, track, problem_id, repetitions, interval_days,
                ease_factor, due_date, last_reviewed_at, last_verdict,
                last_quality, lapses, suspended
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                profile_id,
                track,
                problem_id,
                state["repetitions"],
                state["interval_days"],
                state["ease_factor"],
                state["due_date"],
                state["last_reviewed_at"],
                state["last_verdict"],
                state["last_quality"],
                state["lapses"],
            ),
        )
        return

    reps = int(existing["repetitions"])
    interval = int(existing["interval_days"])
    ef = float(existing["ease_factor"])
    lapses = int(existing["lapses"])
    last_ts = str(existing["last_reviewed_at"] or "")
    last_day = last_ts[:10] if last_ts else ""
    last_verdict = str(existing["last_verdict"] or "")
    today_str = sub_date.isoformat()

    # Same-day submission handling: avoid inflating repetitions multiple times in one day
    if last_day == today_str:
        if is_accepted and last_verdict != "Accepted":
            # Upgraded from a failed attempt earlier today -> schedule as Hard (q=3)
            new_reps, new_interval, new_ef, new_lapses, new_due = apply_sm2_step(
                repetitions=reps,
                interval_days=interval,
                ease_factor=ef,
                lapses=lapses,
                quality=3,
                review_date=sub_date,
                immediate_on_fail=False,
            )
            conn.execute(
                """
                UPDATE srs_cards
                SET repetitions = ?, interval_days = ?, ease_factor = ?,
                    due_date = ?, last_reviewed_at = ?, last_verdict = ?,
                    last_quality = 3, lapses = ?
                WHERE profile_id = ? AND track = ? AND problem_id = ?
                """,
                (
                    new_reps,
                    new_interval,
                    new_ef,
                    new_due,
                    submitted_at,
                    "Accepted",
                    new_lapses,
                    profile_id,
                    track,
                    problem_id,
                ),
            )
        else:
            # Already accepted today (or repeated fail today): keep interval, update timestamp
            keep_verdict = "Accepted" if last_verdict == "Accepted" else verdict
            conn.execute(
                """
                UPDATE srs_cards
                SET last_reviewed_at = ?, last_verdict = ?
                WHERE profile_id = ? AND track = ? AND problem_id = ?
                """,
                (submitted_at, keep_verdict, profile_id, track, problem_id),
            )
        return

    # New practice day
    q = 4 if is_accepted else 1
    new_reps, new_interval, new_ef, new_lapses, new_due = apply_sm2_step(
        repetitions=reps,
        interval_days=interval,
        ease_factor=ef,
        lapses=lapses,
        quality=q,
        review_date=sub_date,
        immediate_on_fail=not is_accepted,
    )
    conn.execute(
        """
        UPDATE srs_cards
        SET repetitions = ?, interval_days = ?, ease_factor = ?,
            due_date = ?, last_reviewed_at = ?, last_verdict = ?,
            last_quality = ?, lapses = ?
        WHERE profile_id = ? AND track = ? AND problem_id = ?
        """,
        (
            new_reps,
            new_interval,
            new_ef,
            new_due,
            submitted_at,
            verdict,
            q,
            new_lapses,
            profile_id,
            track,
            problem_id,
        ),
    )


def sync_srs_from_history(
    conn: sqlite3.Connection,
    profile_id: int,
    today: date | None = None,
) -> int:
    """Backfill or catch up srs_cards from existing submission tables across all tracks.

    Returns the number of cards inserted or updated.
    """
    ref_today = today or date.today()
    existing_rows = conn.execute(
        """
        SELECT track, problem_id, last_reviewed_at
        FROM srs_cards
        WHERE profile_id = ?
        """,
        (profile_id,),
    ).fetchall()
    existing_map: dict[tuple[str, int], str] = {
        (str(r["track"]), int(r["problem_id"])): str(r["last_reviewed_at"] or "")
        for r in existing_rows
    }

    changed = 0
    for track in ALL_TRACKS:
        events = _fetch_track_submission_events(conn, profile_id, track)
        grouped: dict[int, list[tuple[str, str]]] = {}
        for prob_id, status, ts in events:
            grouped.setdefault(prob_id, []).append((status, ts))

        for prob_id, prob_events in grouped.items():
            key = (track, prob_id)
            latest_ts = prob_events[-1][1]
            if key not in existing_map:
                state = _replay_daily_sessions(prob_events, today=ref_today)
                conn.execute(
                    """
                    INSERT INTO srs_cards (
                        profile_id, track, problem_id, repetitions, interval_days,
                        ease_factor, due_date, last_reviewed_at, last_verdict,
                        last_quality, lapses, suspended
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                    """,
                    (
                        profile_id,
                        track,
                        prob_id,
                        state["repetitions"],
                        state["interval_days"],
                        state["ease_factor"],
                        state["due_date"],
                        state["last_reviewed_at"],
                        state["last_verdict"],
                        state["last_quality"],
                        state["lapses"],
                    ),
                )
                changed += 1
            elif latest_ts > existing_map[key]:
                # Catch up any submission recorded directly outside live hook (e.g. imports/tests)
                last_recorded = existing_map[key]
                new_events = [(st, ts) for st, ts in prob_events if ts > last_recorded]
                for st, ts in new_events:
                    record_srs_submission(
                        conn,
                        profile_id=profile_id,
                        track=track,
                        problem_id=prob_id,
                        verdict=st,
                        submitted_at=ts,
                    )
                changed += 1

    return changed


def rate_srs_card(
    conn: sqlite3.Connection,
    *,
    profile_id: int,
    track: str,
    problem_id: int,
    quality: int,
    today: date | None = None,
) -> dict[str, Any]:
    """Manually record a spaced-repetition recall rating (1=Again, 3=Hard, 4=Good, 5=Easy)."""
    if track not in ALL_TRACKS:
        raise ValueError(f"Unsupported track: {track}")
    if quality not in (1, 3, 4, 5):
        raise ValueError("Quality must be 1 (Again), 3 (Hard), 4 (Good), or 5 (Easy)")

    ref_today = today or date.today()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    existing = conn.execute(
        """
        SELECT repetitions, interval_days, ease_factor, lapses, last_verdict
        FROM srs_cards
        WHERE profile_id = ? AND track = ? AND problem_id = ?
        """,
        (profile_id, track, problem_id),
    ).fetchone()

    reps = int(existing["repetitions"]) if existing else 0
    interval = int(existing["interval_days"]) if existing else 1
    ef = float(existing["ease_factor"]) if existing else 2.5
    lapses = int(existing["lapses"]) if existing else 0
    verdict = "Accepted" if quality >= 3 else (
        str(existing["last_verdict"]) if existing and existing["last_verdict"] else "Needs Review"
    )

    new_reps, new_interval, new_ef, new_lapses, new_due = apply_sm2_step(
        repetitions=reps,
        interval_days=interval,
        ease_factor=ef,
        lapses=lapses,
        quality=quality,
        review_date=ref_today,
        immediate_on_fail=False,
    )

    conn.execute(
        """
        INSERT INTO srs_cards (
            profile_id, track, problem_id, repetitions, interval_days,
            ease_factor, due_date, last_reviewed_at, last_verdict,
            last_quality, lapses, suspended
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
        ON CONFLICT(profile_id, track, problem_id) DO UPDATE SET
            repetitions = excluded.repetitions,
            interval_days = excluded.interval_days,
            ease_factor = excluded.ease_factor,
            due_date = excluded.due_date,
            last_reviewed_at = excluded.last_reviewed_at,
            last_verdict = excluded.last_verdict,
            last_quality = excluded.last_quality,
            lapses = excluded.lapses,
            suspended = 0
        """,
        (
            profile_id,
            track,
            problem_id,
            new_reps,
            new_interval,
            new_ef,
            new_due,
            now_str,
            verdict,
            quality,
            new_lapses,
        ),
    )

    return {
        "track": track,
        "problem_id": problem_id,
        "repetitions": new_reps,
        "interval_days": new_interval,
        "ease_factor": new_ef,
        "due_date": new_due,
        "lapses": new_lapses,
        "last_quality": quality,
        "last_reviewed_at": now_str,
    }


def _load_problem_metadata_map(
    conn: sqlite3.Connection,
) -> dict[tuple[str, int], dict[str, Any]]:
    """Load unified metadata (number, slug, title, difficulty, topics, href) across all tracks."""
    meta: dict[tuple[str, int], dict[str, Any]] = {}

    # DSA
    dsa_topics: dict[int, list[str]] = {}
    for r in conn.execute(
        """
        SELECT pt.problem_id, t.name
        FROM problem_topics pt
        JOIN topics t ON t.id = pt.topic_id
        ORDER BY t.name ASC
        """
    ).fetchall():
        dsa_topics.setdefault(int(r["problem_id"]), []).append(str(r["name"]))
    for r in conn.execute("SELECT id, number, slug, title, difficulty FROM problems").fetchall():
        pid = int(r["id"])
        slug = str(r["slug"])
        meta[("dsa", pid)] = {
            "track": "dsa",
            "problem_id": pid,
            "number": int(r["number"]),
            "slug": slug,
            "title": str(r["title"]),
            "difficulty": str(r["difficulty"]),
            "topics": dsa_topics.get(pid, []),
            "href": f"/problems/{slug}",
        }

    # SQL
    sql_topics: dict[int, list[str]] = {}
    for r in conn.execute(
        """
        SELECT pt.problem_id, t.name
        FROM sql_problem_topics pt
        JOIN sql_topics t ON t.id = pt.topic_id
        ORDER BY t.name ASC
        """
    ).fetchall():
        sql_topics.setdefault(int(r["problem_id"]), []).append(str(r["name"]))
    for r in conn.execute(
        "SELECT id, number, slug, title, difficulty FROM sql_problems"
    ).fetchall():
        pid = int(r["id"])
        slug = str(r["slug"])
        meta[("sql", pid)] = {
            "track": "sql",
            "problem_id": pid,
            "number": int(r["number"]),
            "slug": slug,
            "title": str(r["title"]),
            "difficulty": str(r["difficulty"]),
            "topics": sql_topics.get(pid, []),
            "href": f"/sql/{slug}",
        }

    # Bash & Git
    shell_topics: dict[int, list[str]] = {}
    for r in conn.execute(
        """
        SELECT pt.problem_id, t.name
        FROM shell_problem_topics pt
        JOIN shell_topics t ON t.id = pt.topic_id
        ORDER BY t.name ASC
        """
    ).fetchall():
        shell_topics.setdefault(int(r["problem_id"]), []).append(str(r["name"]))
    for r in conn.execute(
        "SELECT id, track, number, slug, title, difficulty FROM shell_problems"
    ).fetchall():
        pid = int(r["id"])
        tr = str(r["track"])
        slug = str(r["slug"])
        meta[(tr, pid)] = {
            "track": tr,
            "problem_id": pid,
            "number": int(r["number"]),
            "slug": slug,
            "title": str(r["title"]),
            "difficulty": str(r["difficulty"]),
            "topics": shell_topics.get(pid, []),
            "href": f"/{tr}/{slug}",
        }

    # System Design
    sd_topics: dict[int, list[str]] = {}
    for r in conn.execute(
        """
        SELECT pt.problem_id, t.name
        FROM sd_problem_topics pt
        JOIN sd_topics t ON t.id = pt.topic_id
        ORDER BY t.name ASC
        """
    ).fetchall():
        sd_topics.setdefault(int(r["problem_id"]), []).append(str(r["name"]))
    for r in conn.execute(
        "SELECT id, number, slug, title, difficulty FROM sd_problems"
    ).fetchall():
        pid = int(r["id"])
        slug = str(r["slug"])
        meta[("sd", pid)] = {
            "track": "sd",
            "problem_id": pid,
            "number": int(r["number"]),
            "slug": slug,
            "title": str(r["title"]),
            "difficulty": str(r["difficulty"]),
            "topics": sd_topics.get(pid, []),
            "href": f"/system-design/{slug}",
        }

    return meta


def _load_attempt_counts(
    conn: sqlite3.Connection, profile_id: int
) -> dict[tuple[str, int], tuple[int, int]]:
    """Return {(track, problem_id): (total_attempts, accepted_attempts)}."""
    counts: dict[tuple[str, int], tuple[int, int]] = {}
    queries = [
        (
            "dsa",
            "SELECT problem_id, COUNT(*) AS tot, SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END) AS acc FROM submissions WHERE profile_id = ? GROUP BY problem_id",
            (profile_id,),
        ),
        (
            "sql",
            "SELECT problem_id, COUNT(*) AS tot, SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END) AS acc FROM sql_submissions WHERE profile_id = ? GROUP BY problem_id",
            (profile_id,),
        ),
        (
            "bash",
            "SELECT problem_id, COUNT(*) AS tot, SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END) AS acc FROM shell_submissions WHERE profile_id = ? AND track = 'bash' GROUP BY problem_id",
            (profile_id,),
        ),
        (
            "git",
            "SELECT problem_id, COUNT(*) AS tot, SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END) AS acc FROM shell_submissions WHERE profile_id = ? AND track = 'git' GROUP BY problem_id",
            (profile_id,),
        ),
    ]
    for tr, sql, params in queries:
        for r in conn.execute(sql, params).fetchall():
            counts[(tr, int(r["problem_id"]))] = (int(r["tot"]), int(r["acc"] or 0))

    # System Design combines code submissions and completed design attempts
    sd_tot: dict[int, int] = {}
    sd_acc: dict[int, int] = {}
    for r in conn.execute(
        "SELECT problem_id, COUNT(*) AS tot, SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END) AS acc FROM sd_code_submissions WHERE profile_id = ? GROUP BY problem_id",
        (profile_id,),
    ).fetchall():
        pid = int(r["problem_id"])
        sd_tot[pid] = sd_tot.get(pid, 0) + int(r["tot"])
        sd_acc[pid] = sd_acc.get(pid, 0) + int(r["acc"] or 0)
    for r in conn.execute(
        "SELECT problem_id, COUNT(*) AS tot, SUM(CASE WHEN completed = 1 THEN 1 ELSE 0 END) AS acc FROM sd_attempts WHERE profile_id = ? GROUP BY problem_id",
        (profile_id,),
    ).fetchall():
        pid = int(r["problem_id"])
        sd_tot[pid] = sd_tot.get(pid, 0) + int(r["tot"])
        sd_acc[pid] = sd_acc.get(pid, 0) + int(r["acc"] or 0)
    for pid, tot in sd_tot.items():
        counts[("sd", pid)] = (tot, sd_acc.get(pid, 0))

    return counts


def build_review_queue(
    conn: sqlite3.Connection,
    profile_id: int,
    *,
    track: str = "all",
    include_suspended: bool = False,
    today: date | None = None,
) -> dict[str, Any]:
    """Sync submission history into SRS cards and build due + upcoming review queues."""
    ref_today = today or date.today()
    today_iso = ref_today.isoformat()
    week_end_iso = (ref_today + timedelta(days=7)).isoformat()

    sync_srs_from_history(conn, profile_id, today=ref_today)
    meta_map = _load_problem_metadata_map(conn)
    attempt_counts = _load_attempt_counts(conn, profile_id)

    track_clause = ""
    params: list[Any] = [profile_id]
    if track != "all" and track in ALL_TRACKS:
        track_clause = "AND track = ?"
        params.append(track)

    susp_clause = "" if include_suspended else "AND suspended = 0"
    rows = conn.execute(
        f"""
        SELECT *
        FROM srs_cards
        WHERE profile_id = ? {track_clause} {susp_clause}
        ORDER BY due_date ASC, lapses DESC, last_reviewed_at ASC
        """,
        params,
    ).fetchall()

    due_cards: list[dict[str, Any]] = []
    upcoming_cards: list[dict[str, Any]] = []
    overdue_count = 0
    due_this_week = 0
    mastered_count = 0
    struggling_count = 0
    track_due_counts: dict[str, int] = {t: 0 for t in ALL_TRACKS}

    for r in rows:
        tr = str(r["track"])
        pid = int(r["problem_id"])
        info = meta_map.get((tr, pid))
        if not info:
            continue

        due_date_str = str(r["due_date"])
        due_d = _parse_iso_date(due_date_str, ref_today)
        days_overdue = (ref_today - due_d).days
        interval_days = int(r["interval_days"])
        lapses = int(r["lapses"])
        last_verdict = str(r["last_verdict"] or "")
        tot_att, acc_att = attempt_counts.get((tr, pid), (0, 0))

        is_due = due_date_str <= today_iso and not bool(r["suspended"])
        if is_due:
            track_due_counts[tr] = track_due_counts.get(tr, 0) + 1
            if days_overdue > 0:
                overdue_count += 1
        if today_iso < due_date_str <= week_end_iso and not bool(r["suspended"]):
            due_this_week += 1
        if interval_days >= 21 and last_verdict == "Accepted":
            mastered_count += 1
        if last_verdict != "Accepted" or lapses >= 2:
            struggling_count += 1

        if last_verdict and last_verdict != "Accepted":
            reason = f"Last attempt: {last_verdict}"
        elif days_overdue > 1:
            reason = f"{days_overdue} days overdue"
        elif days_overdue == 1:
            reason = "1 day overdue"
        elif days_overdue == 0:
            reason = f"Due today · {interval_days}d interval"
        else:
            days_until = -days_overdue
            reason = f"In {days_until}d · {interval_days}d interval"

        card = {
            **info,
            "repetitions": int(r["repetitions"]),
            "interval_days": interval_days,
            "ease_factor": round(float(r["ease_factor"]), 2),
            "due_date": due_date_str,
            "days_overdue": days_overdue,
            "last_reviewed_at": r["last_reviewed_at"],
            "last_verdict": last_verdict or None,
            "last_quality": r["last_quality"],
            "lapses": lapses,
            "suspended": bool(r["suspended"]),
            "total_attempts": tot_att,
            "accepted_attempts": acc_att,
            "reason": reason,
        }

        if is_due:
            due_cards.append(card)
        else:
            upcoming_cards.append(card)

    # Sort due cards: unresolved failures first, then most overdue, then most lapses
    due_cards.sort(
        key=lambda c: (
            0 if c["last_verdict"] != "Accepted" else 1,
            -c["days_overdue"],
            -c["lapses"],
            c["number"],
        )
    )
    upcoming_cards.sort(key=lambda c: (c["due_date"], c["number"]))

    return {
        "today": today_iso,
        "summary": {
            "due_now": len(due_cards),
            "overdue": overdue_count,
            "due_this_week": len(due_cards) + due_this_week,
            "total_tracked": len(due_cards) + len(upcoming_cards),
            "mastered": mastered_count,
            "struggling": struggling_count,
            "by_track_due": track_due_counts,
        },
        "due_cards": due_cards,
        "upcoming_cards": upcoming_cards[:40],
    }


# ---------------------------------------------------------------------------
# 2. Weak-Topics Analytics Engine
# ---------------------------------------------------------------------------


def build_weak_topics(
    conn: sqlite3.Connection,
    profile_id: int,
    *,
    track: str = "all",
    today: date | None = None,
) -> dict[str, Any]:
    """Rank topics by weakness across tracks using submission accuracy, failures, and SRS lapses."""
    ref_today = today or date.today()
    today_iso = ref_today.isoformat()
    sync_srs_from_history(conn, profile_id, today=ref_today)

    meta_map = _load_problem_metadata_map(conn)
    attempt_counts = _load_attempt_counts(conn, profile_id)

    due_set: set[tuple[str, int]] = set()
    last_ts_map: dict[tuple[str, int], str] = {}
    for r in conn.execute(
        """
        SELECT track, problem_id, due_date, last_reviewed_at, suspended
        FROM srs_cards
        WHERE profile_id = ?
        """,
        (profile_id,),
    ).fetchall():
        key = (str(r["track"]), int(r["problem_id"]))
        if not bool(r["suspended"]) and str(r["due_date"]) <= today_iso:
            due_set.add(key)
        if r["last_reviewed_at"]:
            last_ts_map[key] = str(r["last_reviewed_at"])

    # Group problems by (track, topic_name)
    topic_problems: dict[tuple[str, str], list[dict[str, Any]]] = {}
    selected_tracks = ALL_TRACKS if track == "all" else (track,)
    for (tr, _pid), info in meta_map.items():
        if tr not in selected_tracks:
            continue
        for topic_name in info["topics"]:
            topic_problems.setdefault((tr, topic_name), []).append(info)

    entries: list[dict[str, Any]] = []
    total_all_subs = 0
    total_all_acc = 0

    for (tr, topic_name), probs in topic_problems.items():
        total_p = len(probs)
        solved_p = 0
        attempted_p = 0
        failed_only_p = 0
        topic_subs = 0
        topic_acc = 0
        due_cnt = 0
        last_practiced: str | None = None

        rec_candidates: list[tuple[tuple[int, int, int], dict[str, Any]]] = []

        for info in probs:
            key = (tr, int(info["problem_id"]))
            tot_a, acc_a = attempt_counts.get(key, (0, 0))
            is_due = key in due_set
            ts = last_ts_map.get(key)
            if ts and (last_practiced is None or ts > last_practiced):
                last_practiced = ts

            topic_subs += tot_a
            topic_acc += acc_a
            if tot_a > 0:
                attempted_p += 1
            if acc_a > 0:
                solved_p += 1
            elif tot_a > 0:
                failed_only_p += 1
            if is_due:
                due_cnt += 1

            # Build recommendation priority for this problem
            diff_rank = DIFFICULTY_RANK.get(info["difficulty"], 1)
            if tot_a > 0 and acc_a == 0:
                rec_candidates.append(
                    ((0, diff_rank, info["number"]), {**info, "reason": "Unresolved failure"})
                )
            elif is_due:
                rec_candidates.append(
                    ((1, diff_rank, info["number"]), {**info, "reason": "Due for review"})
                )
            elif tot_a == 0:
                rec_candidates.append(
                    ((2, diff_rank, info["number"]), {**info, "reason": "Next to practice"})
                )

        total_all_subs += topic_subs
        total_all_acc += topic_acc

        solve_rate = round(100.0 * solved_p / total_p, 1) if total_p > 0 else 0.0
        acceptance_rate = (
            round(100.0 * topic_acc / topic_subs, 1) if topic_subs > 0 else None
        )
        failed_subs = topic_subs - topic_acc

        if attempted_p == 0:
            status = "Unexplored"
            weakness_score = 35.0
        else:
            fail_ratio = 1.0 - (topic_acc / topic_subs) if topic_subs > 0 else 0.0
            unresolved_ratio = failed_only_p / attempted_p
            due_penalty = min(15.0, due_cnt * 7.5)
            coverage_penalty = (1.0 - (solved_p / max(1, total_p))) * 10.0
            weakness_score = round(
                min(100.0, fail_ratio * 45.0 + unresolved_ratio * 30.0 + due_penalty + coverage_penalty),
                1,
            )
            if failed_only_p > 0 or (acceptance_rate is not None and acceptance_rate < 60.0) or weakness_score >= 45.0:
                status = "Needs Work"
            elif due_cnt > 0:
                status = "Rusty"
            else:
                status = "Strong"

        rec_candidates.sort(key=lambda pair: pair[0])
        recommended = [
            {
                "track": c["track"],
                "problem_id": c["problem_id"],
                "number": c["number"],
                "slug": c["slug"],
                "title": c["title"],
                "difficulty": c["difficulty"],
                "href": c["href"],
                "reason": c["reason"],
            }
            for _, c in rec_candidates[:3]
        ]

        entries.append(
            {
                "track": tr,
                "topic": topic_name,
                "status": status,
                "weakness_score": weakness_score,
                "total_problems": total_p,
                "solved_problems": solved_p,
                "attempted_problems": attempted_p,
                "failed_only_problems": failed_only_p,
                "total_submissions": topic_subs,
                "accepted_submissions": topic_acc,
                "failed_submissions": failed_subs,
                "acceptance_rate": acceptance_rate,
                "solve_rate": solve_rate,
                "due_review_count": due_cnt,
                "last_practiced_at": last_practiced,
                "recommended_problems": recommended,
            }
        )

    status_rank = {"Needs Work": 0, "Rusty": 1, "Unexplored": 2, "Strong": 3}
    entries.sort(
        key=lambda e: (
            status_rank.get(e["status"], 9),
            -e["weakness_score"],
            -e["failed_submissions"],
            -e["total_problems"],
            e["topic"],
        )
    )

    needs_work = [e for e in entries if e["status"] == "Needs Work"]
    rusty = [e for e in entries if e["status"] == "Rusty"]
    strong = [e for e in entries if e["status"] == "Strong"]
    unexplored = [e for e in entries if e["status"] == "Unexplored"]
    weakest = (
        needs_work[0]
        if needs_work
        else (rusty[0] if rusty else (unexplored[0] if unexplored else (entries[0] if entries else None)))
    )

    return {
        "summary": {
            "total_topics": len(entries),
            "needs_work_count": len(needs_work),
            "rusty_count": len(rusty),
            "strong_count": len(strong),
            "unexplored_count": len(unexplored),
            "overall_acceptance_rate": (
                round(100.0 * total_all_acc / total_all_subs, 1)
                if total_all_subs > 0
                else None
            ),
            "weakest_topic": (
                {
                    "track": weakest["track"],
                    "topic": weakest["topic"],
                    "status": weakest["status"],
                    "weakness_score": weakest["weakness_score"],
                }
                if weakest
                else None
            ),
        },
        "topics": entries,
    }


# ---------------------------------------------------------------------------
# 3. Timed Mock Tests Mixing DSA & SQL
# ---------------------------------------------------------------------------


def _target_difficulties(count: int, mix: str) -> list[str | None]:
    if count <= 0:
        return []
    m = mix.lower()
    if m == "easy":
        return ["Easy"] * count
    if m == "medium":
        return ["Medium"] * count
    if m == "hard":
        return ["Hard"] * count
    if m == "any":
        return [None] * count
    # "balanced" default interview curve
    if count == 1:
        return ["Medium"]
    if count == 2:
        return ["Easy", "Medium"]
    if count == 3:
        return ["Easy", "Medium", "Hard"]
    pattern = ["Easy", "Medium", "Medium", "Hard"]
    return [pattern[i % len(pattern)] for i in range(count)]


def _pick_mock_problems_for_track(
    conn: sqlite3.Connection,
    profile_id: int,
    *,
    track: str,
    count: int,
    difficulty_mix: str,
    selection_mode: str,
    focus_topics: list[str] | None,
    today: date,
) -> list[int]:
    if count <= 0:
        return []

    meta_map = _load_problem_metadata_map(conn)
    attempt_counts = _load_attempt_counts(conn, profile_id)
    today_iso = today.isoformat()

    due_ids = {
        int(r["problem_id"])
        for r in conn.execute(
            """
            SELECT problem_id FROM srs_cards
            WHERE profile_id = ? AND track = ? AND suspended = 0 AND due_date <= ?
            """,
            (profile_id, track, today_iso),
        ).fetchall()
    }

    weak_topic_names: set[str] = set(focus_topics or [])
    if not weak_topic_names and selection_mode in ("smart", "weak_topics"):
        wt = build_weak_topics(conn, profile_id, track=track, today=today)
        for item in wt["topics"]:
            if item["status"] in ("Needs Work", "Rusty"):
                weak_topic_names.add(str(item["topic"]))

    pool = [info for (tr, _pid), info in meta_map.items() if tr == track]
    if not pool:
        return []

    rng = random.Random()
    rng.shuffle(pool)

    def candidate_priority(info: dict[str, Any]) -> tuple[int, int]:
        pid = int(info["problem_id"])
        tot_a, acc_a = attempt_counts.get((track, pid), (0, 0))
        is_solved = acc_a > 0
        is_failed_only = tot_a > 0 and acc_a == 0
        is_due = pid in due_ids
        matches_focus = bool(weak_topic_names and (set(info["topics"]) & weak_topic_names))

        if selection_mode == "due_review":
            return (0 if is_due else (1 if is_failed_only else 2), 0 if matches_focus else 1)
        if selection_mode == "weak_topics":
            return (
                0 if matches_focus and not is_solved else (1 if matches_focus else (2 if not is_solved else 3)),
                0 if is_failed_only or is_due else 1,
            )
        if selection_mode == "unsolved":
            return (0 if not is_solved else 1, 0 if is_failed_only else 1)
        if selection_mode == "random":
            return (0, 0)
        # "smart": prioritize unresolved failures & due cards & weak topics & unsolved
        if matches_focus and (is_failed_only or is_due or not is_solved):
            return (0, 0 if is_failed_only else 1)
        if is_failed_only or is_due:
            return (1, 0 if is_failed_only else 1)
        if not is_solved:
            return (2, 0 if matches_focus else 1)
        return (3, 0)

    chosen: list[int] = []
    chosen_set: set[int] = set()
    targets = _target_difficulties(count, difficulty_mix)

    for target_diff in targets:
        remaining = [p for p in pool if int(p["problem_id"]) not in chosen_set]
        if not remaining:
            break
        diff_matches = (
            [p for p in remaining if p["difficulty"] == target_diff]
            if target_diff is not None
            else remaining
        )
        candidates = diff_matches if diff_matches else remaining
        candidates.sort(key=candidate_priority)
        picked = int(candidates[0]["problem_id"])
        chosen.append(picked)
        chosen_set.add(picked)

    return chosen


def create_mock_session(
    conn: sqlite3.Connection,
    *,
    profile_id: int,
    title: str | None = None,
    dsa_count: int = 2,
    sql_count: int = 2,
    duration_min: int = 60,
    difficulty_mix: str = "balanced",
    selection_mode: str = "smart",
    focus_topics: list[str] | None = None,
) -> int:
    """Create a timed mock session mixing DSA and SQL problems, returning session_id."""
    if dsa_count + sql_count <= 0:
        raise ValueError("Mock test must include at least 1 DSA or SQL question.")

    today = date.today()
    sync_srs_from_history(conn, profile_id, today=today)

    prof = conn.execute(
        "SELECT preferred_lang FROM profiles WHERE id = ?", (profile_id,)
    ).fetchone()
    pref_lang = str(prof["preferred_lang"]) if prof else "python"
    if pref_lang not in SUPPORTED_LANGUAGES:
        pref_lang = "python"

    dsa_ids = _pick_mock_problems_for_track(
        conn,
        profile_id,
        track="dsa",
        count=dsa_count,
        difficulty_mix=difficulty_mix,
        selection_mode=selection_mode,
        focus_topics=focus_topics,
        today=today,
    )
    sql_ids = _pick_mock_problems_for_track(
        conn,
        profile_id,
        track="sql",
        count=sql_count,
        difficulty_mix=difficulty_mix,
        selection_mode=selection_mode,
        focus_topics=focus_topics,
        today=today,
    )

    items_spec: list[tuple[str, int]] = [
        *[("dsa", pid) for pid in dsa_ids],
        *[("sql", pid) for pid in sql_ids],
    ]
    if not items_spec:
        raise ValueError("No problems available in the local bank to create a mock test.")

    session_title = (title or "").strip() or (
        f"Mixed Mock ({len(dsa_ids)} DSA + {len(sql_ids)} SQL)"
        if dsa_ids and sql_ids
        else (f"DSA Timed Mock ({len(dsa_ids)})" if dsa_ids else f"SQL Timed Mock ({len(sql_ids)})")
    )
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    duration_sec = max(60, int(duration_min) * 60)

    cur = conn.execute(
        """
        INSERT INTO mock_sessions (
            profile_id, title, duration_sec, difficulty_mix, selection_mode,
            status, started_at, total_questions
        )
        VALUES (?, ?, ?, ?, ?, 'in_progress', ?, ?)
        """,
        (
            profile_id,
            session_title,
            duration_sec,
            difficulty_mix,
            selection_mode,
            now_str,
            len(items_spec),
        ),
    )
    session_id = int(cur.lastrowid)

    for order_idx, (tr, pid) in enumerate(items_spec):
        if tr == "dsa":
            tpl = conn.execute(
                "SELECT starter_code FROM problem_templates WHERE problem_id = ? AND language = ?",
                (pid, pref_lang),
            ).fetchone()
            starter = str(tpl["starter_code"]) if tpl else ""
            total_tc = int(
                conn.execute(
                    "SELECT COUNT(*) FROM test_cases WHERE problem_id = ?", (pid,)
                ).fetchone()[0]
            )
            lang_val: str | None = pref_lang
        else:
            row = conn.execute(
                "SELECT starter_sql FROM sql_problems WHERE id = ?", (pid,)
            ).fetchone()
            starter = str(row["starter_sql"]) if row else "-- Write your SQLite query below.\n"
            total_tc = int(
                conn.execute(
                    "SELECT COUNT(*) FROM sql_test_cases WHERE problem_id = ?", (pid,)
                ).fetchone()[0]
            )
            lang_val = None

        conn.execute(
            """
            INSERT INTO mock_session_items (
                session_id, order_index, track, problem_id, language, code,
                total_cases
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (session_id, order_idx, tr, pid, lang_val, starter, total_tc),
        )

    return session_id


def recompute_mock_session_metrics(
    conn: sqlite3.Connection,
    session_id: int,
    *,
    finalize: bool = False,
    now_dt: datetime | None = None,
) -> dict[str, Any]:
    """Recalculate solved_count, score_pct, elapsed_sec, and optionally finalize a mock session."""
    sess = conn.execute(
        "SELECT * FROM mock_sessions WHERE id = ?", (session_id,)
    ).fetchone()
    if not sess:
        raise KeyError(f"Mock session {session_id} not found")

    items = conn.execute(
        "SELECT * FROM mock_session_items WHERE session_id = ? ORDER BY order_index ASC",
        (session_id,),
    ).fetchall()

    now = now_dt or datetime.now()
    started = _parse_dt(str(sess["started_at"])) or now
    duration_sec = int(sess["duration_sec"])
    raw_elapsed = max(0, int((now - started).total_seconds()))

    total_q = len(items)
    solved_q = 0
    credit_sum = 0.0
    for it in items:
        st = str(it["best_status"])
        passed = int(it["passed_cases"] or 0)
        tot = int(it["total_cases"] or 0)
        if st == "Accepted":
            solved_q += 1
            credit_sum += 1.0
        elif tot > 0 and passed > 0:
            credit_sum += 0.5 * (passed / tot)

    score_pct = round(100.0 * credit_sum / total_q, 1) if total_q > 0 else 0.0
    current_status = str(sess["status"])
    elapsed_sec = int(sess["elapsed_sec"] or 0)
    finished_at = sess["finished_at"]

    if current_status == "in_progress":
        elapsed_sec = min(duration_sec, raw_elapsed)
        if finalize or raw_elapsed >= duration_sec:
            current_status = "completed"
            finished_at = now.strftime("%Y-%m-%d %H:%M:%S")

    conn.execute(
        """
        UPDATE mock_sessions
        SET status = ?, finished_at = ?, elapsed_sec = ?,
            total_questions = ?, solved_count = ?, score_pct = ?
        WHERE id = ?
        """,
        (current_status, finished_at, elapsed_sec, total_q, solved_q, score_pct, session_id),
    )

    remaining_sec = (
        0 if current_status != "in_progress" else max(0, duration_sec - raw_elapsed)
    )
    return {
        "status": current_status,
        "elapsed_sec": elapsed_sec,
        "remaining_sec": remaining_sec,
        "finished_at": finished_at,
        "total_questions": total_q,
        "solved_count": solved_q,
        "score_pct": score_pct,
    }


def _hydrate_mock_item(
    conn: sqlite3.Connection, item_row: sqlite3.Row
) -> dict[str, Any]:
    tr = str(item_row["track"])
    pid = int(item_row["problem_id"])

    if tr == "dsa":
        prob = conn.execute("SELECT * FROM problems WHERE id = ?", (pid,)).fetchone()
        topics = [
            str(r["name"])
            for r in conn.execute(
                """
                SELECT t.name FROM problem_topics pt
                JOIN topics t ON t.id = pt.topic_id
                WHERE pt.problem_id = ?
                ORDER BY t.name ASC
                """,
                (pid,),
            ).fetchall()
        ]
        templates = {
            str(r["language"]): {
                "language": str(r["language"]),
                "starter_code": str(r["starter_code"]),
                "has_driver": bool(r["driver_code"]),
            }
            for r in conn.execute(
                "SELECT language, starter_code, driver_code FROM problem_templates WHERE problem_id = ?",
                (pid,),
            ).fetchall()
        }
        samples = [
            {
                "id": int(r["id"]),
                "input_data": str(r["input_data"]),
                "expected_output": str(r["expected_output"]),
                "is_sample": True,
                "order_index": int(r["order_index"]),
            }
            for r in conn.execute(
                """
                SELECT id, input_data, expected_output, order_index
                FROM test_cases
                WHERE problem_id = ? AND is_sample = 1
                ORDER BY order_index ASC, id ASC
                """,
                (pid,),
            ).fetchall()
        ]
        problem_payload: dict[str, Any] = {
            "id": pid,
            "number": int(prob["number"]),
            "slug": str(prob["slug"]),
            "title": str(prob["title"]),
            "difficulty": str(prob["difficulty"]),
            "source": str(prob["source"]),
            "description_md": str(prob["description_md"]),
            "constraints_md": str(prob["constraints_md"]),
            "examples": json.loads(prob["examples_json"] or "[]"),
            "io_mode": str(prob["io_mode"]),
            "time_limit_ms": int(prob["time_limit_ms"]),
            "memory_limit_mb": int(prob["memory_limit_mb"]),
            "topics": topics,
            "templates": templates,
            "sample_cases": samples,
            "href": f"/problems/{prob['slug']}",
        }
    else:
        prob = conn.execute("SELECT * FROM sql_problems WHERE id = ?", (pid,)).fetchone()
        schema_sql = str(prob["schema_sql"])
        topics = [
            str(r["name"])
            for r in conn.execute(
                """
                SELECT t.name FROM sql_problem_topics pt
                JOIN sql_topics t ON t.id = pt.topic_id
                WHERE pt.problem_id = ?
                ORDER BY t.name ASC
                """,
                (pid,),
            ).fetchall()
        ]
        samples = [
            {
                "id": int(r["id"]),
                "case_name": str(r["case_name"]) or f"Case {idx + 1}",
                "seed_sql": str(r["seed_sql"]),
                "input_tables": preview_case_tables(schema_sql, str(r["seed_sql"])),
                "expected_columns": json.loads(r["expected_columns_json"]),
                "expected_rows": json.loads(r["expected_rows_json"]),
                "is_sample": True,
                "order_index": int(r["order_index"]),
            }
            for idx, r in enumerate(
                conn.execute(
                    """
                    SELECT id, case_name, seed_sql, expected_columns_json, expected_rows_json, order_index
                    FROM sql_test_cases
                    WHERE problem_id = ? AND is_sample = 1
                    ORDER BY order_index ASC, id ASC
                    """,
                    (pid,),
                ).fetchall()
            )
        ]
        problem_payload = {
            "id": pid,
            "number": int(prob["number"]),
            "slug": str(prob["slug"]),
            "title": str(prob["title"]),
            "difficulty": str(prob["difficulty"]),
            "source": str(prob["source"]),
            "description_md": str(prob["description_md"]),
            "schema_sql": schema_sql,
            "schema_meta": json.loads(prob["schema_meta_json"] or "[]"),
            "examples": json.loads(prob["examples_json"] or "[]"),
            "starter_sql": str(prob["starter_sql"]),
            "order_sensitive": bool(prob["order_sensitive"]),
            "query_mode": str(prob["query_mode"]),
            "time_limit_ms": int(prob["time_limit_ms"]),
            "topics": topics,
            "sample_cases": samples,
            "href": f"/sql/{prob['slug']}",
        }

    return {
        "id": int(item_row["id"]),
        "order_index": int(item_row["order_index"]),
        "track": tr,
        "problem_id": pid,
        "language": item_row["language"],
        "code": str(item_row["code"]),
        "attempts": int(item_row["attempts"]),
        "best_status": str(item_row["best_status"]),
        "passed_cases": int(item_row["passed_cases"]),
        "total_cases": int(item_row["total_cases"]),
        "runtime_ms": item_row["runtime_ms"],
        "solved_at": item_row["solved_at"],
        "time_spent_sec": int(item_row["time_spent_sec"]),
        "submission_id": item_row["submission_id"],
        "problem": problem_payload,
    }


def build_mock_session_detail(
    conn: sqlite3.Connection, session_id: int, *, now_dt: datetime | None = None
) -> dict[str, Any]:
    """Return full hydrated mock session including live timer and result summary breakdown."""
    metrics = recompute_mock_session_metrics(conn, session_id, finalize=False, now_dt=now_dt)
    sess = conn.execute("SELECT * FROM mock_sessions WHERE id = ?", (session_id,)).fetchone()
    item_rows = conn.execute(
        "SELECT * FROM mock_session_items WHERE session_id = ? ORDER BY order_index ASC",
        (session_id,),
    ).fetchall()
    items = [_hydrate_mock_item(conn, r) for r in item_rows]

    by_track: dict[str, dict[str, int]] = {
        "dsa": {"total": 0, "solved": 0, "attempted": 0, "passed_cases": 0, "total_cases": 0},
        "sql": {"total": 0, "solved": 0, "attempted": 0, "passed_cases": 0, "total_cases": 0},
    }
    topic_breakdown: dict[tuple[str, str], dict[str, Any]] = {}

    total_passed_cases = 0
    total_all_cases = 0
    total_attempts = 0

    for it in items:
        tr = it["track"]
        bt = by_track[tr]
        bt["total"] += 1
        if it["best_status"] == "Accepted":
            bt["solved"] += 1
        if it["attempts"] > 0:
            bt["attempted"] += 1
        bt["passed_cases"] += it["passed_cases"]
        bt["total_cases"] += it["total_cases"]
        total_passed_cases += it["passed_cases"]
        total_all_cases += it["total_cases"]
        total_attempts += it["attempts"]

        for topic in it["problem"]["topics"]:
            tkey = (tr, topic)
            rec = topic_breakdown.setdefault(
                tkey, {"track": tr, "topic": topic, "total": 0, "solved": 0, "attempts": 0}
            )
            rec["total"] += 1
            if it["best_status"] == "Accepted":
                rec["solved"] += 1
            rec["attempts"] += it["attempts"]

    summary = {
        "solved_count": metrics["solved_count"],
        "total_questions": metrics["total_questions"],
        "score_pct": metrics["score_pct"],
        "total_attempts": total_attempts,
        "passed_cases": total_passed_cases,
        "total_cases": total_all_cases,
        "case_pass_rate": (
            round(100.0 * total_passed_cases / total_all_cases, 1)
            if total_all_cases > 0
            else 0.0
        ),
        "elapsed_sec": metrics["elapsed_sec"],
        "duration_sec": int(sess["duration_sec"]),
        "by_track": by_track,
        "topics": sorted(
            topic_breakdown.values(),
            key=lambda x: (x["solved"] / max(1, x["total"]), -x["total"], x["topic"]),
        ),
    }

    return {
        "id": int(sess["id"]),
        "profile_id": int(sess["profile_id"]),
        "title": str(sess["title"]),
        "duration_sec": int(sess["duration_sec"]),
        "difficulty_mix": str(sess["difficulty_mix"]),
        "selection_mode": str(sess["selection_mode"]),
        "status": metrics["status"],
        "started_at": str(sess["started_at"]),
        "finished_at": metrics["finished_at"],
        "elapsed_sec": metrics["elapsed_sec"],
        "remaining_sec": metrics["remaining_sec"],
        "total_questions": metrics["total_questions"],
        "solved_count": metrics["solved_count"],
        "score_pct": metrics["score_pct"],
        "items": items,
        "summary": summary,
    }


def list_mock_sessions(
    conn: sqlite3.Connection, profile_id: int, *, limit: int = 25
) -> list[dict[str, Any]]:
    """List past and active mock sessions for a profile."""
    rows = conn.execute(
        """
        SELECT * FROM mock_sessions
        WHERE profile_id = ?
        ORDER BY started_at DESC, id DESC
        LIMIT ?
        """,
        (profile_id, limit),
    ).fetchall()

    results: list[dict[str, Any]] = []
    for r in rows:
        sid = int(r["id"])
        # Auto-finalize expired in-progress sessions so list reflects real state
        if str(r["status"]) == "in_progress":
            m = recompute_mock_session_metrics(conn, sid, finalize=False)
            status = m["status"]
            elapsed_sec = m["elapsed_sec"]
            remaining_sec = m["remaining_sec"]
            solved_count = m["solved_count"]
            score_pct = m["score_pct"]
            finished_at = m["finished_at"]
        else:
            status = str(r["status"])
            elapsed_sec = int(r["elapsed_sec"] or 0)
            remaining_sec = 0
            solved_count = int(r["solved_count"] or 0)
            score_pct = float(r["score_pct"] or 0.0)
            finished_at = r["finished_at"]

        track_counts = {"dsa": 0, "sql": 0}
        track_solved = {"dsa": 0, "sql": 0}
        for ir in conn.execute(
            "SELECT track, best_status FROM mock_session_items WHERE session_id = ?",
            (sid,),
        ).fetchall():
            tr = str(ir["track"])
            track_counts[tr] = track_counts.get(tr, 0) + 1
            if str(ir["best_status"]) == "Accepted":
                track_solved[tr] = track_solved.get(tr, 0) + 1

        results.append(
            {
                "id": sid,
                "title": str(r["title"]),
                "duration_sec": int(r["duration_sec"]),
                "difficulty_mix": str(r["difficulty_mix"]),
                "selection_mode": str(r["selection_mode"]),
                "status": status,
                "started_at": str(r["started_at"]),
                "finished_at": finished_at,
                "elapsed_sec": elapsed_sec,
                "remaining_sec": remaining_sec,
                "total_questions": int(r["total_questions"]),
                "solved_count": solved_count,
                "score_pct": score_pct,
                "dsa_count": track_counts["dsa"],
                "sql_count": track_counts["sql"],
                "dsa_solved": track_solved["dsa"],
                "sql_solved": track_solved["sql"],
            }
        )
    return results
