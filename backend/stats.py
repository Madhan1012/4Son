"""Streak calculation, daily activity tracking, and profile analytics for 4Son."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from typing import Any

from backend.database import SUPPORTED_LANGUAGES

TARGETS = {
    "Easy": 100,
    "Medium": 75,
    "Hard": 25,
    "Total": 200,
}


def compute_streaks_from_dates(
    solved_dates: list[str], today: date | None = None
) -> tuple[int, int, str | None]:
    """Compute (current_streak, longest_streak, last_solved_date) from ISO YYYY-MM-DD dates."""
    ref_today = today or date.today()
    parsed = sorted({date.fromisoformat(d) for d in solved_dates if d})
    if not parsed:
        return 0, 0, None

    longest = 1
    run = 1
    for i in range(1, len(parsed)):
        if (parsed[i] - parsed[i - 1]).days == 1:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 1

    last_date = parsed[-1]
    gap_from_today = (ref_today - last_date).days
    if gap_from_today > 1:
        current = 0
    else:
        current = 1
        idx = len(parsed) - 1
        while idx > 0 and (parsed[idx] - parsed[idx - 1]).days == 1:
            current += 1
            idx -= 1

    return current, longest, last_date.isoformat()


def refresh_profile_streaks(
    conn: sqlite3.Connection, profile_id: int, today: date | None = None
) -> tuple[int, int, str | None]:
    """Recompute streak fields and persist only when values actually changed (avoiding write locks)."""
    rows = conn.execute(
        """
        SELECT activity_date
        FROM daily_activity
        WHERE profile_id = ? AND accepted_count > 0
        ORDER BY activity_date ASC
        """,
        (profile_id,),
    ).fetchall()
    solved_dates = [str(r["activity_date"]) for r in rows]
    current, longest, last_solved = compute_streaks_from_dates(solved_dates, today=today)

    existing = conn.execute(
        "SELECT current_streak, longest_streak, last_solved_date FROM profiles WHERE id = ?",
        (profile_id,),
    ).fetchone()
    if existing is not None:
        longest = max(longest, int(existing["longest_streak"] or 0))
        if (
            int(existing["current_streak"] or 0) == current
            and int(existing["longest_streak"] or 0) == longest
            and existing["last_solved_date"] == last_solved
        ):
            return current, longest, last_solved

    conn.execute(
        """
        UPDATE profiles
        SET current_streak = ?, longest_streak = ?, last_solved_date = ?
        WHERE id = ?
        """,
        (current, longest, last_solved, profile_id),
    )
    return current, longest, last_solved


def record_submission_activity(
    conn: sqlite3.Connection,
    profile_id: int,
    problem_id: int,
    is_accepted: bool,
    solved_today_already: bool,
    today: date | None = None,
) -> tuple[int, int]:
    """Update daily_activity and streaks after a submission is recorded."""
    del problem_id  # tracked via solved_today_already check before insert
    ref_today = today or date.today()
    today_iso = ref_today.isoformat()

    acc_inc = 1 if is_accepted else 0
    unique_inc = 1 if (is_accepted and not solved_today_already) else 0

    conn.execute(
        """
        INSERT INTO daily_activity (
            profile_id, activity_date, submissions_count, accepted_count, unique_solved_count
        )
        VALUES (?, ?, 1, ?, ?)
        ON CONFLICT(profile_id, activity_date) DO UPDATE SET
            submissions_count = daily_activity.submissions_count + 1,
            accepted_count = daily_activity.accepted_count + excluded.accepted_count,
            unique_solved_count = daily_activity.unique_solved_count + excluded.unique_solved_count
        """,
        (profile_id, today_iso, acc_inc, unique_inc),
    )

    if is_accepted:
        current, longest, _ = refresh_profile_streaks(conn, profile_id, today=ref_today)
        return current, longest

    row = conn.execute(
        "SELECT current_streak, longest_streak FROM profiles WHERE id = ?",
        (profile_id,),
    ).fetchone()
    return int(row["current_streak"]), int(row["longest_streak"])


def _activity_level(submissions_count: int, accepted_count: int) -> int:
    """Map daily activity count to GitHub-style intensity bucket 0..4."""
    score = submissions_count + accepted_count
    if score <= 0:
        return 0
    if score <= 2:
        return 1
    if score <= 5:
        return 2
    if score <= 9:
        return 3
    return 4


def build_profile_stats(
    conn: sqlite3.Connection,
    profile_id: int,
    year: int | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """Assemble full Profile & Tracker Dashboard stats including 365-day heatmap."""
    ref_today = today or date.today()
    today_iso = ref_today.isoformat()

    current_streak, longest_streak, last_solved_date = refresh_profile_streaks(
        conn, profile_id, today=ref_today
    )

    profile_row = conn.execute(
        "SELECT * FROM profiles WHERE id = ?", (profile_id,)
    ).fetchone()
    if not profile_row:
        raise KeyError(f"Profile {profile_id} not found")

    # Problem totals by difficulty
    diff_totals = {"Easy": 0, "Medium": 0, "Hard": 0}
    for r in conn.execute(
        "SELECT difficulty, COUNT(*) AS cnt FROM problems GROUP BY difficulty"
    ).fetchall():
        diff_totals[str(r["difficulty"])] = int(r["cnt"])

    # Solved problems by difficulty for this profile
    diff_solved = {"Easy": 0, "Medium": 0, "Hard": 0}
    for r in conn.execute(
        """
        SELECT p.difficulty, COUNT(DISTINCT s.problem_id) AS cnt
        FROM submissions s
        JOIN problems p ON p.id = s.problem_id
        WHERE s.profile_id = ? AND s.status = 'Accepted'
        GROUP BY p.difficulty
        """,
        (profile_id,),
    ).fetchall():
        diff_solved[str(r["difficulty"])] = int(r["cnt"])

    # 4-Language mastery breakdown (distinct problems solved per language)
    lang_counts: dict[str, int] = {lang: 0 for lang in SUPPORTED_LANGUAGES}
    for r in conn.execute(
        """
        SELECT language, COUNT(DISTINCT problem_id) AS cnt
        FROM submissions
        WHERE profile_id = ? AND status = 'Accepted'
        GROUP BY language
        """,
        (profile_id,),
    ).fetchall():
        lang = str(r["language"])
        if lang in lang_counts:
            lang_counts[lang] = int(r["cnt"])

    # Topic mastery breakdown using O(N) CTE hash join instead of correlated subquery
    topic_rows = conn.execute(
        """
        WITH solved AS (
            SELECT DISTINCT problem_id
            FROM submissions
            WHERE profile_id = ? AND status = 'Accepted'
        )
        SELECT
            t.name AS name,
            COUNT(DISTINCT pt.problem_id) AS total,
            COUNT(DISTINCT solved.problem_id) AS solved
        FROM topics t
        JOIN problem_topics pt ON pt.topic_id = t.id
        LEFT JOIN solved ON solved.problem_id = pt.problem_id
        GROUP BY t.id, t.name
        ORDER BY total DESC, t.name ASC
        """,
        (profile_id,),
    ).fetchall()
    topics_mastery = [
        {"name": str(r["name"]), "solved": int(r["solved"]), "total": int(r["total"])}
        for r in topic_rows
    ]

    # Activity summary
    agg = conn.execute(
        """
        SELECT
            COUNT(*) AS total_active_days,
            COALESCE(SUM(submissions_count), 0) AS total_submissions,
            COALESCE(SUM(accepted_count), 0) AS total_accepted
        FROM daily_activity
        WHERE profile_id = ? AND submissions_count > 0
        """,
        (profile_id,),
    ).fetchone()

    solved_today_row = conn.execute(
        """
        SELECT accepted_count
        FROM daily_activity
        WHERE profile_id = ? AND activity_date = ?
        """,
        (profile_id, today_iso),
    ).fetchone()
    solved_today = bool(solved_today_row and int(solved_today_row["accepted_count"]) > 0)

    # Available years in daily_activity + current year
    year_rows = conn.execute(
        """
        SELECT DISTINCT CAST(substr(activity_date, 1, 4) AS INTEGER) AS yr
        FROM daily_activity
        WHERE profile_id = ?
        ORDER BY yr DESC
        """,
        (profile_id,),
    ).fetchall()
    available_years = sorted(
        {int(r["yr"]) for r in year_rows if r["yr"] is not None} | {ref_today.year},
        reverse=True,
    )

    if year is not None:
        start_date = date(year, 1, 1)
        end_date = date(year, 12, 31)
    else:
        end_date = ref_today
        start_date = ref_today - timedelta(days=364)

    act_rows = conn.execute(
        """
        SELECT activity_date, submissions_count, accepted_count, unique_solved_count
        FROM daily_activity
        WHERE profile_id = ? AND activity_date >= ? AND activity_date <= ?
        ORDER BY activity_date ASC
        """,
        (profile_id, start_date.isoformat(), end_date.isoformat()),
    ).fetchall()
    act_map = {str(r["activity_date"]): dict(r) for r in act_rows}

    heatmap_days: list[dict[str, Any]] = []
    cur = start_date
    window_submissions = 0
    window_active_days = 0
    while cur <= end_date:
        iso = cur.isoformat()
        rec = act_map.get(iso)
        sub_c = int(rec["submissions_count"]) if rec else 0
        acc_c = int(rec["accepted_count"]) if rec else 0
        uniq_c = int(rec["unique_solved_count"]) if rec else 0
        if sub_c > 0:
            window_submissions += sub_c
            window_active_days += 1
        heatmap_days.append(
            {
                "date": iso,
                "submissions_count": sub_c,
                "accepted_count": acc_c,
                "unique_solved_count": uniq_c,
                "level": _activity_level(sub_c, acc_c),
            }
        )
        cur += timedelta(days=1)

    total_solved = sum(diff_solved.values())
    total_problems = sum(diff_totals.values())

    # Separate SQL section stats (non-breaking additive block)
    sql_diff_totals = {"Easy": 0, "Medium": 0, "Hard": 0}
    for r in conn.execute(
        "SELECT difficulty, COUNT(*) AS cnt FROM sql_problems GROUP BY difficulty"
    ).fetchall():
        sql_diff_totals[str(r["difficulty"])] = int(r["cnt"])

    sql_diff_solved = {"Easy": 0, "Medium": 0, "Hard": 0}
    for r in conn.execute(
        """
        SELECT p.difficulty, COUNT(DISTINCT s.problem_id) AS cnt
        FROM sql_submissions s
        JOIN sql_problems p ON p.id = s.problem_id
        WHERE s.profile_id = ? AND s.status = 'Accepted'
        GROUP BY p.difficulty
        """,
        (profile_id,),
    ).fetchall():
        sql_diff_solved[str(r["difficulty"])] = int(r["cnt"])

    sql_topic_rows = conn.execute(
        """
        WITH solved AS (
            SELECT DISTINCT problem_id
            FROM sql_submissions
            WHERE profile_id = ? AND status = 'Accepted'
        )
        SELECT
            t.name AS name,
            COUNT(DISTINCT pt.problem_id) AS total,
            COUNT(DISTINCT solved.problem_id) AS solved
        FROM sql_topics t
        JOIN sql_problem_topics pt ON pt.topic_id = t.id
        LEFT JOIN solved ON solved.problem_id = pt.problem_id
        GROUP BY t.id, t.name
        ORDER BY total DESC, t.name ASC
        """,
        (profile_id,),
    ).fetchall()
    sql_topics_mastery = [
        {"name": str(r["name"]), "solved": int(r["solved"]), "total": int(r["total"])}
        for r in sql_topic_rows
    ]

    sql_sub_agg = conn.execute(
        """
        SELECT
            COUNT(*) AS total_submissions,
            COALESCE(SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END), 0) AS total_accepted
        FROM sql_submissions
        WHERE profile_id = ?
        """,
        (profile_id,),
    ).fetchone()

    # Separate System Design section stats (non-breaking additive block)
    sd_diff_totals = {"Easy": 0, "Medium": 0, "Hard": 0}
    for r in conn.execute(
        "SELECT difficulty, COUNT(*) AS cnt FROM sd_problems GROUP BY difficulty"
    ).fetchall():
        sd_diff_totals[str(r["difficulty"])] = int(r["cnt"])

    sd_diff_solved = {"Easy": 0, "Medium": 0, "Hard": 0}
    for r in conn.execute(
        """
        WITH solved_sd AS (
            SELECT problem_id FROM sd_attempts WHERE profile_id = ? AND completed = 1
            UNION
            SELECT problem_id FROM sd_code_submissions WHERE profile_id = ? AND status = 'Accepted'
        )
        SELECT p.difficulty, COUNT(DISTINCT solved_sd.problem_id) AS cnt
        FROM solved_sd
        JOIN sd_problems p ON p.id = solved_sd.problem_id
        GROUP BY p.difficulty
        """,
        (profile_id, profile_id),
    ).fetchall():
        sd_diff_solved[str(r["difficulty"])] = int(r["cnt"])

    sd_lang_counts: dict[str, int] = {lang: 0 for lang in SUPPORTED_LANGUAGES}
    for r in conn.execute(
        """
        SELECT language, COUNT(DISTINCT problem_id) AS cnt
        FROM sd_code_submissions
        WHERE profile_id = ? AND status = 'Accepted'
        GROUP BY language
        """,
        (profile_id,),
    ).fetchall():
        lang = str(r["language"])
        if lang in sd_lang_counts:
            sd_lang_counts[lang] = int(r["cnt"])

    sd_topic_rows = conn.execute(
        """
        WITH solved_sd AS (
            SELECT problem_id FROM sd_attempts WHERE profile_id = ? AND completed = 1
            UNION
            SELECT problem_id FROM sd_code_submissions WHERE profile_id = ? AND status = 'Accepted'
        )
        SELECT
            t.name AS name,
            COUNT(DISTINCT pt.problem_id) AS total,
            COUNT(DISTINCT solved_sd.problem_id) AS solved
        FROM sd_topics t
        JOIN sd_problem_topics pt ON pt.topic_id = t.id
        LEFT JOIN solved_sd ON solved_sd.problem_id = pt.problem_id
        GROUP BY t.id, t.name
        ORDER BY total DESC, t.name ASC
        """,
        (profile_id, profile_id),
    ).fetchall()
    sd_topics_mastery = [
        {"name": str(r["name"]), "solved": int(r["solved"]), "total": int(r["total"])}
        for r in sd_topic_rows
    ]

    sd_attempts_count = int(
        conn.execute(
            "SELECT COUNT(*) FROM sd_attempts WHERE profile_id = ?",
            (profile_id,),
        ).fetchone()[0]
    )
    sd_code_sub_agg = conn.execute(
        """
        SELECT
            COUNT(*) AS total_submissions,
            COALESCE(SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END), 0) AS total_accepted
        FROM sd_code_submissions
        WHERE profile_id = ?
        """,
        (profile_id,),
    ).fetchone()

    def _build_shell_track_stats(track_name: str, targets_map: dict[str, int]) -> dict[str, Any]:
        t_totals = {"Easy": 0, "Medium": 0, "Hard": 0}
        for r in conn.execute(
            "SELECT difficulty, COUNT(*) AS cnt FROM shell_problems WHERE track = ? GROUP BY difficulty",
            (track_name,),
        ).fetchall():
            t_totals[str(r["difficulty"])] = int(r["cnt"])

        t_solved = {"Easy": 0, "Medium": 0, "Hard": 0}
        for r in conn.execute(
            """
            SELECT p.difficulty, COUNT(DISTINCT s.problem_id) AS cnt
            FROM shell_submissions s
            JOIN shell_problems p ON p.id = s.problem_id
            WHERE s.profile_id = ? AND s.track = ? AND s.status = 'Accepted'
            GROUP BY p.difficulty
            """,
            (profile_id, track_name),
        ).fetchall():
            t_solved[str(r["difficulty"])] = int(r["cnt"])

        t_topic_rows = conn.execute(
            """
            WITH solved_sh AS (
                SELECT DISTINCT problem_id
                FROM shell_submissions
                WHERE profile_id = ? AND track = ? AND status = 'Accepted'
            )
            SELECT
                t.name AS name,
                COUNT(DISTINCT pt.problem_id) AS total,
                COUNT(DISTINCT solved_sh.problem_id) AS solved
            FROM shell_topics t
            JOIN shell_problem_topics pt ON pt.topic_id = t.id
            LEFT JOIN solved_sh ON solved_sh.problem_id = pt.problem_id
            WHERE t.track = ?
            GROUP BY t.id, t.name
            ORDER BY total DESC, t.name ASC
            """,
            (profile_id, track_name, track_name),
        ).fetchall()
        t_topics = [
            {"name": str(r["name"]), "solved": int(r["solved"]), "total": int(r["total"])}
            for r in t_topic_rows
        ]

        t_sub_agg = conn.execute(
            """
            SELECT
                COUNT(*) AS total_submissions,
                COALESCE(SUM(CASE WHEN status = 'Accepted' THEN 1 ELSE 0 END), 0) AS total_accepted
            FROM shell_submissions
            WHERE profile_id = ? AND track = ?
            """,
            (profile_id, track_name),
        ).fetchone()

        return {
            "difficulty": {
                "Easy": {
                    "solved": t_solved["Easy"],
                    "available": t_totals["Easy"],
                    "target": targets_map["Easy"],
                },
                "Medium": {
                    "solved": t_solved["Medium"],
                    "available": t_totals["Medium"],
                    "target": targets_map["Medium"],
                },
                "Hard": {
                    "solved": t_solved["Hard"],
                    "available": t_totals["Hard"],
                    "target": targets_map["Hard"],
                },
            },
            "total_solved": sum(t_solved.values()),
            "total_available": sum(t_totals.values()),
            "total_target": targets_map["Total"],
            "topics": t_topics,
            "total_submissions": int(t_sub_agg["total_submissions"]),
            "total_accepted": int(t_sub_agg["total_accepted"]),
        }

    bash_stats = _build_shell_track_stats(
        "bash", {"Easy": 50, "Medium": 30, "Hard": 20, "Total": 100}
    )
    git_stats = _build_shell_track_stats(
        "git", {"Easy": 15, "Medium": 15, "Hard": 10, "Total": 40}
    )

    return {
        "profile": {
            "id": int(profile_row["id"]),
            "username": str(profile_row["username"]),
            "display_name": str(profile_row["display_name"]),
            "avatar_color": str(profile_row["avatar_color"]),
            "preferred_lang": str(profile_row["preferred_lang"]),
            "current_streak": current_streak,
            "longest_streak": longest_streak,
            "last_solved_date": last_solved_date,
            "created_at": str(profile_row["created_at"]),
        },
        "difficulty": {
            "Easy": {
                "solved": diff_solved["Easy"],
                "available": diff_totals["Easy"],
                "target": TARGETS["Easy"],
            },
            "Medium": {
                "solved": diff_solved["Medium"],
                "available": diff_totals["Medium"],
                "target": TARGETS["Medium"],
            },
            "Hard": {
                "solved": diff_solved["Hard"],
                "available": diff_totals["Hard"],
                "target": TARGETS["Hard"],
            },
            "total_solved": total_solved,
            "total_available": total_problems,
            "total_target": TARGETS["Total"],
        },
        "languages": lang_counts,
        "topics": topics_mastery,
        "sql": {
            "difficulty": {
                "Easy": {"solved": sql_diff_solved["Easy"], "available": sql_diff_totals["Easy"]},
                "Medium": {"solved": sql_diff_solved["Medium"], "available": sql_diff_totals["Medium"]},
                "Hard": {"solved": sql_diff_solved["Hard"], "available": sql_diff_totals["Hard"]},
            },
            "total_solved": sum(sql_diff_solved.values()),
            "total_available": sum(sql_diff_totals.values()),
            "total_target": 100,
            "topics": sql_topics_mastery,
            "total_submissions": int(sql_sub_agg["total_submissions"]),
            "total_accepted": int(sql_sub_agg["total_accepted"]),
        },
        "system_design": {
            "difficulty": {
                "Easy": {"solved": sd_diff_solved["Easy"], "available": sd_diff_totals["Easy"]},
                "Medium": {"solved": sd_diff_solved["Medium"], "available": sd_diff_totals["Medium"]},
                "Hard": {"solved": sd_diff_solved["Hard"], "available": sd_diff_totals["Hard"]},
            },
            "total_solved": sum(sd_diff_solved.values()),
            "total_available": sum(sd_diff_totals.values()),
            "total_target": max(20, sum(sd_diff_totals.values())),
            "languages": sd_lang_counts,
            "topics": sd_topics_mastery,
            "total_attempts": sd_attempts_count,
            "total_code_submissions": int(sd_code_sub_agg["total_submissions"]),
            "total_code_accepted": int(sd_code_sub_agg["total_accepted"]),
        },
        "bash": bash_stats,
        "git": git_stats,
        "activity": {
            "current_streak": current_streak,
            "longest_streak": longest_streak,
            "total_active_days": int(agg["total_active_days"]),
            "total_submissions": int(agg["total_submissions"]),
            "total_accepted": int(agg["total_accepted"]),
            "solved_today": solved_today,
            "window_submissions": window_submissions,
            "window_active_days": window_active_days,
        },
        "available_years": available_years,
        "selected_year": year,
        "heatmap": heatmap_days,
    }
