"""SQLite database initialization and tuned connection helpers for 4Son."""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "4son.db"
SEED_FULL_PATH = PROJECT_ROOT / "data" / "4son_200_problems.json"
SEED_SAMPLE_PATH = PROJECT_ROOT / "data" / "seed_sample.json"
SQL_SEED_FULL_PATH = PROJECT_ROOT / "data" / "4son_100_sql_problems.json"
SQL_SEED_SAMPLE_PATH = PROJECT_ROOT / "data" / "seed_sql_sample.json"
SD_SEED_FULL_PATH = PROJECT_ROOT / "data" / "4son_system_design_20.json"
BASH_SEED_FULL_PATH = PROJECT_ROOT / "data" / "4son_100_bash_problems.json"
GIT_SEED_FULL_PATH = PROJECT_ROOT / "data" / "4son_40_git_problems.json"
SHELL_SEED_SAMPLE_PATH = PROJECT_ROOT / "data" / "seed_shell_sample.json"

SUPPORTED_LANGUAGES = ("python", "c", "rust", "java")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    avatar_color TEXT DEFAULT '#ffa116',
    preferred_lang TEXT DEFAULT 'python' CHECK(preferred_lang IN ('python','c','rust','java')),
    current_streak INTEGER DEFAULT 0,
    longest_streak INTEGER DEFAULT 0,
    last_solved_date TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS problems (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    number INTEGER UNIQUE NOT NULL,
    slug TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    difficulty TEXT NOT NULL CHECK(difficulty IN ('Easy','Medium','Hard')),
    source TEXT NOT NULL CHECK(source IN ('LeetCode','HackerRank','CodeChef')),
    source_url TEXT,
    description_md TEXT NOT NULL,
    constraints_md TEXT NOT NULL,
    examples_json TEXT NOT NULL,
    hints_json TEXT DEFAULT '[]',
    io_mode TEXT NOT NULL DEFAULT 'stdio' CHECK(io_mode IN ('stdio','driver')),
    time_limit_ms INTEGER DEFAULT 2000,
    memory_limit_mb INTEGER DEFAULT 256
);

CREATE TABLE IF NOT EXISTS topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS problem_topics (
    problem_id INTEGER NOT NULL REFERENCES problems(id) ON DELETE CASCADE,
    topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    PRIMARY KEY (problem_id, topic_id)
);

CREATE TABLE IF NOT EXISTS problem_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id INTEGER NOT NULL REFERENCES problems(id) ON DELETE CASCADE,
    language TEXT NOT NULL CHECK(language IN ('python','c','rust','java')),
    starter_code TEXT NOT NULL,
    driver_code TEXT,
    reference_solution TEXT,
    UNIQUE(problem_id, language)
);

CREATE TABLE IF NOT EXISTS test_cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id INTEGER NOT NULL REFERENCES problems(id) ON DELETE CASCADE,
    input_data TEXT NOT NULL,
    expected_output TEXT NOT NULL,
    is_sample INTEGER NOT NULL DEFAULT 0,
    order_index INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES problems(id) ON DELETE CASCADE,
    language TEXT NOT NULL CHECK(language IN ('python','c','rust','java')),
    code TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('Accepted','Wrong Answer','Time Limit Exceeded','Compilation Error','Runtime Error')),
    runtime_ms INTEGER,
    passed_cases INTEGER NOT NULL DEFAULT 0,
    total_cases INTEGER NOT NULL DEFAULT 0,
    error_output TEXT,
    failed_case_json TEXT,
    submitted_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS user_drafts (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES problems(id) ON DELETE CASCADE,
    language TEXT NOT NULL CHECK(language IN ('python','c','rust','java')),
    code TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (profile_id, problem_id, language)
);

CREATE TABLE IF NOT EXISTS user_notes (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES problems(id) ON DELETE CASCADE,
    notes_md TEXT DEFAULT '',
    is_bookmarked INTEGER DEFAULT 0,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (profile_id, problem_id)
);

CREATE TABLE IF NOT EXISTS daily_activity (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    activity_date TEXT NOT NULL,
    submissions_count INTEGER DEFAULT 0,
    accepted_count INTEGER DEFAULT 0,
    unique_solved_count INTEGER DEFAULT 0,
    PRIMARY KEY (profile_id, activity_date)
);

CREATE INDEX IF NOT EXISTS idx_problems_difficulty ON problems(difficulty);
CREATE INDEX IF NOT EXISTS idx_problems_source ON problems(source);
CREATE INDEX IF NOT EXISTS idx_test_cases_problem_order ON test_cases(problem_id, order_index);
CREATE INDEX IF NOT EXISTS idx_submissions_profile_problem ON submissions(profile_id, problem_id, submitted_at DESC);
CREATE INDEX IF NOT EXISTS idx_submissions_profile_status ON submissions(profile_id, status, problem_id, language);
CREATE INDEX IF NOT EXISTS idx_submissions_profile_date ON submissions(profile_id, status, submitted_at);
CREATE INDEX IF NOT EXISTS idx_user_notes_profile_bm ON user_notes(profile_id, is_bookmarked);
CREATE INDEX IF NOT EXISTS idx_daily_activity_profile_date ON daily_activity(profile_id, activity_date);
"""

SQL_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sql_problems (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    number INTEGER UNIQUE NOT NULL,
    slug TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    difficulty TEXT NOT NULL CHECK(difficulty IN ('Easy','Medium','Hard')),
    source TEXT NOT NULL,
    source_url TEXT,
    description_md TEXT NOT NULL,
    schema_sql TEXT NOT NULL,
    schema_meta_json TEXT NOT NULL DEFAULT '[]',
    examples_json TEXT NOT NULL DEFAULT '[]',
    hints_json TEXT NOT NULL DEFAULT '[]',
    starter_sql TEXT NOT NULL DEFAULT '-- Write your SQLite query below.\n',
    reference_sql TEXT,
    order_sensitive INTEGER NOT NULL DEFAULT 0,
    query_mode TEXT NOT NULL DEFAULT 'select' CHECK(query_mode IN ('select','dml')),
    verify_sql TEXT,
    time_limit_ms INTEGER NOT NULL DEFAULT 2000
);

CREATE TABLE IF NOT EXISTS sql_topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS sql_problem_topics (
    problem_id INTEGER NOT NULL REFERENCES sql_problems(id) ON DELETE CASCADE,
    topic_id INTEGER NOT NULL REFERENCES sql_topics(id) ON DELETE CASCADE,
    PRIMARY KEY (problem_id, topic_id)
);

CREATE TABLE IF NOT EXISTS sql_test_cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id INTEGER NOT NULL REFERENCES sql_problems(id) ON DELETE CASCADE,
    case_name TEXT NOT NULL DEFAULT '',
    seed_sql TEXT NOT NULL,
    expected_columns_json TEXT NOT NULL,
    expected_rows_json TEXT NOT NULL,
    is_sample INTEGER NOT NULL DEFAULT 0,
    order_index INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sql_submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES sql_problems(id) ON DELETE CASCADE,
    query_sql TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('Accepted','Wrong Answer','Time Limit Exceeded','Runtime Error')),
    runtime_ms INTEGER,
    passed_cases INTEGER NOT NULL DEFAULT 0,
    total_cases INTEGER NOT NULL DEFAULT 0,
    error_output TEXT,
    failed_case_json TEXT,
    submitted_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sql_drafts (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES sql_problems(id) ON DELETE CASCADE,
    query_sql TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (profile_id, problem_id)
);

CREATE TABLE IF NOT EXISTS sql_notes (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES sql_problems(id) ON DELETE CASCADE,
    notes_md TEXT DEFAULT '',
    is_bookmarked INTEGER DEFAULT 0,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (profile_id, problem_id)
);

CREATE INDEX IF NOT EXISTS idx_sql_problems_difficulty ON sql_problems(difficulty);
CREATE INDEX IF NOT EXISTS idx_sql_problems_source ON sql_problems(source);
CREATE INDEX IF NOT EXISTS idx_sql_test_cases_problem_order ON sql_test_cases(problem_id, order_index);
CREATE INDEX IF NOT EXISTS idx_sql_submissions_profile_problem ON sql_submissions(profile_id, problem_id, submitted_at DESC);
CREATE INDEX IF NOT EXISTS idx_sql_submissions_profile_status ON sql_submissions(profile_id, status, problem_id);
CREATE INDEX IF NOT EXISTS idx_sql_notes_profile_bm ON sql_notes(profile_id, is_bookmarked);
"""

SYSTEM_DESIGN_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sd_problems (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    number INTEGER UNIQUE NOT NULL,
    slug TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    difficulty TEXT NOT NULL CHECK(difficulty IN ('Easy','Medium','Hard')),
    domains_json TEXT NOT NULL DEFAULT '[]',
    summary TEXT NOT NULL,
    scale_specs_json TEXT NOT NULL DEFAULT '[]',
    description_md TEXT NOT NULL,
    requirements_json TEXT NOT NULL DEFAULT '{}',
    core_focus_json TEXT NOT NULL DEFAULT '[]',
    curveball_md TEXT NOT NULL DEFAULT '',
    mermaid_overview TEXT NOT NULL DEFAULT '',
    mermaid_reference TEXT NOT NULL DEFAULT '',
    reference_md TEXT NOT NULL DEFAULT '',
    hints_json TEXT NOT NULL DEFAULT '[]',
    rubric_json TEXT NOT NULL DEFAULT '[]',
    starter_doc_md TEXT NOT NULL DEFAULT '',
    starter_diagram_json TEXT NOT NULL DEFAULT '{}',
    code_prompt_md TEXT NOT NULL DEFAULT '',
    time_limit_ms INTEGER NOT NULL DEFAULT 2000
);

CREATE TABLE IF NOT EXISTS sd_topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS sd_problem_topics (
    problem_id INTEGER NOT NULL REFERENCES sd_problems(id) ON DELETE CASCADE,
    topic_id INTEGER NOT NULL REFERENCES sd_topics(id) ON DELETE CASCADE,
    PRIMARY KEY (problem_id, topic_id)
);

CREATE TABLE IF NOT EXISTS sd_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id INTEGER NOT NULL REFERENCES sd_problems(id) ON DELETE CASCADE,
    language TEXT NOT NULL CHECK(language IN ('python','c','rust','java')),
    starter_code TEXT NOT NULL,
    UNIQUE(problem_id, language)
);

CREATE TABLE IF NOT EXISTS sd_test_cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id INTEGER NOT NULL REFERENCES sd_problems(id) ON DELETE CASCADE,
    case_name TEXT NOT NULL DEFAULT '',
    input_data TEXT NOT NULL,
    expected_output TEXT NOT NULL,
    is_sample INTEGER NOT NULL DEFAULT 0,
    order_index INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sd_drafts (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES sd_problems(id) ON DELETE CASCADE,
    doc_md TEXT NOT NULL DEFAULT '',
    diagram_json TEXT NOT NULL DEFAULT '',
    whiteboard_json TEXT NOT NULL DEFAULT '',
    rubric_checks_json TEXT NOT NULL DEFAULT '[]',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (profile_id, problem_id)
);

CREATE TABLE IF NOT EXISTS sd_code_drafts (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES sd_problems(id) ON DELETE CASCADE,
    language TEXT NOT NULL CHECK(language IN ('python','c','rust','java')),
    code TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (profile_id, problem_id, language)
);

CREATE TABLE IF NOT EXISTS sd_code_submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES sd_problems(id) ON DELETE CASCADE,
    language TEXT NOT NULL CHECK(language IN ('python','c','rust','java')),
    code TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('Accepted','Wrong Answer','Time Limit Exceeded','Compilation Error','Runtime Error')),
    runtime_ms INTEGER,
    passed_cases INTEGER NOT NULL DEFAULT 0,
    total_cases INTEGER NOT NULL DEFAULT 0,
    error_output TEXT,
    failed_case_json TEXT,
    submitted_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sd_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES sd_problems(id) ON DELETE CASCADE,
    doc_md TEXT NOT NULL DEFAULT '',
    diagram_json TEXT NOT NULL DEFAULT '',
    whiteboard_json TEXT NOT NULL DEFAULT '',
    rubric_checks_json TEXT NOT NULL DEFAULT '[]',
    checked_count INTEGER NOT NULL DEFAULT 0,
    total_checks INTEGER NOT NULL DEFAULT 0,
    readiness TEXT NOT NULL DEFAULT 'Needs Review' CHECK(readiness IN ('Needs Review','Solid','Interview Ready')),
    duration_sec INTEGER NOT NULL DEFAULT 0,
    completed INTEGER NOT NULL DEFAULT 0,
    submitted_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sd_notes (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES sd_problems(id) ON DELETE CASCADE,
    notes_md TEXT DEFAULT '',
    is_bookmarked INTEGER DEFAULT 0,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (profile_id, problem_id)
);

CREATE INDEX IF NOT EXISTS idx_sd_problems_difficulty ON sd_problems(difficulty);
CREATE INDEX IF NOT EXISTS idx_sd_test_cases_problem_order ON sd_test_cases(problem_id, order_index);
CREATE INDEX IF NOT EXISTS idx_sd_code_submissions_profile_problem ON sd_code_submissions(profile_id, problem_id, submitted_at DESC);
CREATE INDEX IF NOT EXISTS idx_sd_code_submissions_profile_status ON sd_code_submissions(profile_id, status, problem_id, language);
CREATE INDEX IF NOT EXISTS idx_sd_attempts_profile_problem ON sd_attempts(profile_id, problem_id, submitted_at DESC);
CREATE INDEX IF NOT EXISTS idx_sd_notes_profile_bm ON sd_notes(profile_id, is_bookmarked);
"""

SHELL_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS shell_problems (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    track TEXT NOT NULL CHECK(track IN ('bash', 'git')),
    number INTEGER NOT NULL,
    slug TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    difficulty TEXT NOT NULL CHECK(difficulty IN ('Easy', 'Medium', 'Hard')),
    source TEXT NOT NULL,
    source_url TEXT,
    grade_mode TEXT NOT NULL DEFAULT 'stdout' CHECK(grade_mode IN ('stdout', 'workspace', 'both')),
    stdout_order_sensitive INTEGER NOT NULL DEFAULT 1,
    expected_exit_code INTEGER NOT NULL DEFAULT 0,
    allow_nonzero_user_exit INTEGER NOT NULL DEFAULT 0,
    time_limit_ms INTEGER NOT NULL DEFAULT 3000,
    description_md TEXT NOT NULL,
    constraints_md TEXT NOT NULL,
    constraints_json TEXT NOT NULL DEFAULT '{}',
    examples_json TEXT NOT NULL,
    hints_json TEXT NOT NULL DEFAULT '[]',
    starter_code TEXT NOT NULL,
    reference_solution TEXT NOT NULL,
    UNIQUE(track, number)
);

CREATE TABLE IF NOT EXISTS shell_topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    track TEXT NOT NULL CHECK(track IN ('bash', 'git')),
    name TEXT NOT NULL,
    UNIQUE(track, name)
);

CREATE TABLE IF NOT EXISTS shell_problem_topics (
    problem_id INTEGER NOT NULL REFERENCES shell_problems(id) ON DELETE CASCADE,
    topic_id INTEGER NOT NULL REFERENCES shell_topics(id) ON DELETE CASCADE,
    PRIMARY KEY (problem_id, topic_id)
);

CREATE TABLE IF NOT EXISTS shell_test_cases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    problem_id INTEGER NOT NULL REFERENCES shell_problems(id) ON DELETE CASCADE,
    case_name TEXT NOT NULL,
    setup_sh TEXT NOT NULL DEFAULT '',
    stdin_data TEXT,
    expected_stdout TEXT,
    verify_sh TEXT,
    is_sample INTEGER NOT NULL DEFAULT 0,
    order_index INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS shell_submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES shell_problems(id) ON DELETE CASCADE,
    track TEXT NOT NULL CHECK(track IN ('bash', 'git')),
    code TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('Accepted', 'Wrong Answer', 'Runtime Error', 'Time Limit Exceeded', 'Constraint Violation')),
    runtime_ms INTEGER,
    passed_cases INTEGER NOT NULL DEFAULT 0,
    total_cases INTEGER NOT NULL DEFAULT 0,
    error_output TEXT,
    failed_case_json TEXT,
    submitted_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS shell_drafts (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES shell_problems(id) ON DELETE CASCADE,
    code TEXT NOT NULL,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (profile_id, problem_id)
);

CREATE TABLE IF NOT EXISTS shell_notes (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    problem_id INTEGER NOT NULL REFERENCES shell_problems(id) ON DELETE CASCADE,
    notes_md TEXT DEFAULT '',
    is_bookmarked INTEGER DEFAULT 0,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (profile_id, problem_id)
);

CREATE INDEX IF NOT EXISTS idx_shell_problems_track_diff ON shell_problems(track, difficulty);
CREATE INDEX IF NOT EXISTS idx_shell_test_cases_problem_order ON shell_test_cases(problem_id, order_index);
CREATE INDEX IF NOT EXISTS idx_shell_submissions_profile_problem ON shell_submissions(profile_id, problem_id, submitted_at DESC);
CREATE INDEX IF NOT EXISTS idx_shell_submissions_profile_track_status ON shell_submissions(profile_id, track, status, problem_id);
CREATE INDEX IF NOT EXISTS idx_shell_notes_profile_bm ON shell_notes(profile_id, is_bookmarked);
"""

LEARNING_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS srs_cards (
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    track TEXT NOT NULL CHECK(track IN ('dsa', 'sql', 'bash', 'git', 'sd')),
    problem_id INTEGER NOT NULL,
    repetitions INTEGER NOT NULL DEFAULT 0,
    interval_days INTEGER NOT NULL DEFAULT 1,
    ease_factor REAL NOT NULL DEFAULT 2.5,
    due_date TEXT NOT NULL,
    last_reviewed_at DATETIME,
    last_verdict TEXT,
    last_quality INTEGER,
    lapses INTEGER NOT NULL DEFAULT 0,
    suspended INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (profile_id, track, problem_id)
);

CREATE TABLE IF NOT EXISTS mock_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    duration_sec INTEGER NOT NULL,
    difficulty_mix TEXT NOT NULL DEFAULT 'balanced',
    selection_mode TEXT NOT NULL DEFAULT 'smart',
    status TEXT NOT NULL DEFAULT 'in_progress' CHECK(status IN ('in_progress', 'completed', 'abandoned')),
    started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at DATETIME,
    elapsed_sec INTEGER NOT NULL DEFAULT 0,
    total_questions INTEGER NOT NULL DEFAULT 0,
    solved_count INTEGER NOT NULL DEFAULT 0,
    score_pct REAL NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS mock_session_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES mock_sessions(id) ON DELETE CASCADE,
    order_index INTEGER NOT NULL,
    track TEXT NOT NULL CHECK(track IN ('dsa', 'sql')),
    problem_id INTEGER NOT NULL,
    language TEXT,
    code TEXT NOT NULL DEFAULT '',
    attempts INTEGER NOT NULL DEFAULT 0,
    best_status TEXT NOT NULL DEFAULT 'Unattempted',
    passed_cases INTEGER NOT NULL DEFAULT 0,
    total_cases INTEGER NOT NULL DEFAULT 0,
    runtime_ms INTEGER,
    solved_at DATETIME,
    time_spent_sec INTEGER NOT NULL DEFAULT 0,
    submission_id INTEGER,
    UNIQUE(session_id, order_index)
);

CREATE INDEX IF NOT EXISTS idx_srs_cards_profile_due ON srs_cards(profile_id, suspended, due_date);
CREATE INDEX IF NOT EXISTS idx_mock_sessions_profile_started ON mock_sessions(profile_id, started_at DESC);
CREATE INDEX IF NOT EXISTS idx_mock_session_items_session ON mock_session_items(session_id, order_index);
"""


def get_db_path() -> Path:
    """Resolve active database path, allowing override via FOURSON_DB_PATH."""
    env_path = os.environ.get("FOURSON_DB_PATH")
    if env_path:
        return Path(env_path).expanduser().resolve()
    return DEFAULT_DB_PATH


def open_connection(db_path: Path | None = None, *, enable_wal: bool = False) -> sqlite3.Connection:
    """Open a performance-tuned SQLite connection with foreign keys & memory cache enabled."""
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    if enable_wal:
        conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA temp_store = MEMORY;")
    conn.execute("PRAGMA cache_size = -16000;")
    conn.execute("PRAGMA mmap_size = 67108864;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    return conn


@contextmanager
def get_db(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Context manager yielding a SQLite connection and committing only if modified."""
    conn = open_connection(db_path)
    try:
        yield conn
        if conn.in_transaction:
            conn.commit()
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()


def init_db(
    db_path: Path | None = None,
    seed_if_empty: bool = True,
    seed_path: Path | None = None,
    seed_sql_if_empty: bool = True,
    sql_seed_path: Path | None = None,
    seed_sd_if_empty: bool = True,
    sd_seed_path: Path | None = None,
    seed_shell_if_empty: bool = True,
    shell_seed_path: Path | None = None,
) -> Path:
    """Initialize schema (with persistent WAL mode), default profile, and optional seed data."""
    target = db_path or get_db_path()
    conn = open_connection(target, enable_wal=True)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.executescript(SQL_SCHEMA_SQL)
        conn.executescript(SYSTEM_DESIGN_SCHEMA_SQL)
        conn.executescript(SHELL_SCHEMA_SQL)
        conn.executescript(LEARNING_SCHEMA_SQL)

        # Migrate legacy sql_problems table if it still has the old restricted source CHECK
        # or if child tables reference sql_problems_old from an earlier rename.
        sql_ddl = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'sql_problems'"
        ).fetchone()
        broken_fk = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND sql LIKE '%sql_problems_old%' LIMIT 1"
        ).fetchone()
        if (sql_ddl and "CHECK(source IN (" in str(sql_ddl["sql"])) or broken_fk:
            conn.execute("PRAGMA foreign_keys = OFF;")
            conn.execute("PRAGMA legacy_alter_table = ON;")
            if sql_ddl and "CHECK(source IN (" in str(sql_ddl["sql"]):
                conn.executescript(
                    """
                    ALTER TABLE sql_problems RENAME TO sql_problems_old;
                    CREATE TABLE sql_problems (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        number INTEGER UNIQUE NOT NULL,
                        slug TEXT UNIQUE NOT NULL,
                        title TEXT NOT NULL,
                        difficulty TEXT NOT NULL CHECK(difficulty IN ('Easy','Medium','Hard')),
                        source TEXT NOT NULL,
                        source_url TEXT,
                        description_md TEXT NOT NULL,
                        schema_sql TEXT NOT NULL,
                        schema_meta_json TEXT NOT NULL DEFAULT '[]',
                        examples_json TEXT NOT NULL DEFAULT '[]',
                        hints_json TEXT NOT NULL DEFAULT '[]',
                        starter_sql TEXT NOT NULL DEFAULT '-- Write your SQLite query below.\n',
                        reference_sql TEXT,
                        order_sensitive INTEGER NOT NULL DEFAULT 0,
                        query_mode TEXT NOT NULL DEFAULT 'select' CHECK(query_mode IN ('select','dml')),
                        verify_sql TEXT,
                        time_limit_ms INTEGER NOT NULL DEFAULT 2000
                    );
                    INSERT INTO sql_problems SELECT * FROM sql_problems_old;
                    DROP TABLE sql_problems_old;
                    """
                )
            if broken_fk:
                conn.executescript(
                    """
                    DROP TABLE IF EXISTS sql_problem_topics;
                    DROP TABLE IF EXISTS sql_test_cases;
                    DROP TABLE IF EXISTS sql_submissions;
                    DROP TABLE IF EXISTS sql_drafts;
                    DROP TABLE IF EXISTS sql_notes;
                    """
                )
                conn.executescript(SQL_SCHEMA_SQL)
            conn.execute("PRAGMA legacy_alter_table = OFF;")
            conn.execute("PRAGMA foreign_keys = ON;")

        profile_count = conn.execute("SELECT COUNT(*) FROM profiles").fetchone()[0]
        if profile_count == 0:
            conn.execute(
                """
                INSERT INTO profiles (username, display_name, avatar_color, preferred_lang)
                VALUES (?, ?, ?, ?)
                """,
                ("default", "Local Coder", "#ffa116", "python"),
            )

        if seed_if_empty:
            problem_count = conn.execute("SELECT COUNT(*) FROM problems").fetchone()[0]
            if problem_count == 0:
                chosen_seed = seed_path or (
                    SEED_FULL_PATH if SEED_FULL_PATH.exists() else SEED_SAMPLE_PATH
                )
                if chosen_seed.exists():
                    from backend.scripts.import_problems import import_file_with_conn

                    import_file_with_conn(conn, chosen_seed)

        if seed_sql_if_empty:
            sql_count = conn.execute("SELECT COUNT(*) FROM sql_problems").fetchone()[0]
            if sql_count == 0:
                chosen_sql_seed = sql_seed_path or (
                    SQL_SEED_FULL_PATH if SQL_SEED_FULL_PATH.exists() else SQL_SEED_SAMPLE_PATH
                )
                if chosen_sql_seed.exists():
                    from backend.scripts.import_sql_problems import import_sql_file_with_conn

                    import_sql_file_with_conn(conn, chosen_sql_seed)

        if seed_sd_if_empty:
            sd_count = conn.execute("SELECT COUNT(*) FROM sd_problems").fetchone()[0]
            if sd_count == 0:
                chosen_sd_seed = sd_seed_path or SD_SEED_FULL_PATH
                if chosen_sd_seed.exists():
                    from backend.scripts.import_system_design import import_sd_file_with_conn

                    import_sd_file_with_conn(conn, chosen_sd_seed)

        if seed_shell_if_empty:
            shell_count = conn.execute("SELECT COUNT(*) FROM shell_problems").fetchone()[0]
            if shell_count == 0:
                from backend.scripts.import_shell_problems import import_shell_file_with_conn

                if shell_seed_path is not None:
                    if shell_seed_path.exists():
                        import_shell_file_with_conn(conn, shell_seed_path)
                else:
                    loaded_any = False
                    for full_path in (BASH_SEED_FULL_PATH, GIT_SEED_FULL_PATH):
                        if full_path.exists():
                            import_shell_file_with_conn(conn, full_path)
                            loaded_any = True
                    if not loaded_any and SHELL_SEED_SAMPLE_PATH.exists():
                        import_shell_file_with_conn(conn, SHELL_SEED_SAMPLE_PATH)

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return target
