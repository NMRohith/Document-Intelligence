"""Remembers who uses the app, in a small SQLite database (one file: users.db).

Firebase stores the accounts and passwords. Here we keep the profile that a user fills in,
when they were last here, and how many questions they asked and files they uploaded.
"""

import sqlite3
from contextlib import closing
from datetime import UTC, date, datetime

from app import config
from app.schemas import Profile

CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,            -- the user ID from Firebase
    email TEXT NOT NULL,
    sign_in_method TEXT NOT NULL,
    name TEXT NOT NULL,
    birth_date TEXT NOT NULL,
    profession TEXT NOT NULL,
    joined_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    questions_total INTEGER NOT NULL DEFAULT 0,
    questions_today INTEGER NOT NULL DEFAULT 0,
    last_question_day TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS uploads (   -- one row per uploaded file
    user_id TEXT NOT NULL,
    day TEXT NOT NULL
);
"""


def run(sql: str, *values: object) -> list[sqlite3.Row]:
    """Run one SQL command. The ? marks in it are filled in safely with the values."""
    with closing(sqlite3.connect(config.USERS_DB)) as database, database:
        database.row_factory = sqlite3.Row  # rows can be used like dictionaries
        database.executescript(CREATE_TABLES)
        return database.execute(sql, values).fetchall()


def now() -> str:
    return datetime.now(UTC).isoformat()


def today() -> str:
    return date.today().isoformat()


def save_profile(user_id: str, email: str, sign_in_method: str, profile: Profile) -> None:
    """Add a new user, or change the profile of an existing one."""
    run(
        """
        INSERT INTO users (id, email, sign_in_method, name, birth_date, profession,
                           joined_at, last_seen_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (id) DO UPDATE SET
            email = excluded.email, name = excluded.name,
            birth_date = excluded.birth_date, profession = excluded.profession
        """,
        user_id, email, sign_in_method, profile.name, profile.birth_date.isoformat(),
        profile.profession, now(), now(),
    )  # fmt: skip


def get_user(user_id: str) -> sqlite3.Row | None:
    rows = run("SELECT * FROM users WHERE id = ?", user_id)
    return rows[0] if rows else None


def list_users() -> list[sqlite3.Row]:
    """Return everyone, most recently active first."""
    return run("SELECT * FROM users ORDER BY last_seen_at DESC")


def mark_seen(user_id: str) -> None:
    run("UPDATE users SET last_seen_at = ? WHERE id = ?", now(), user_id)


def count_question(user_id: str) -> None:
    """Add one question. The first question of a new day starts the daily count again."""
    run(
        """
        UPDATE users SET
            questions_total = questions_total + 1,
            questions_today = CASE WHEN last_question_day = ? THEN questions_today + 1 ELSE 1 END,
            last_question_day = ?,
            last_seen_at = ?
        WHERE id = ?
        """,
        today(), today(), now(), user_id,
    )  # fmt: skip


def questions_today(user: sqlite3.Row) -> int:
    return user["questions_today"] if user["last_question_day"] == today() else 0


def questions_left(user: sqlite3.Row) -> int:
    return max(0, config.DAILY_QUESTION_LIMIT - questions_today(user))


def count_upload(user_id: str) -> None:
    run("INSERT INTO uploads (user_id, day) VALUES (?, ?)", user_id, today())


def uploads_today(user_id: str) -> int:
    """Deleted documents count too: reading them already used some of the Gemini quota."""
    return len(run("SELECT day FROM uploads WHERE user_id = ? AND day = ?", user_id, today()))


def age_on(birth_date: date, day: date) -> int:
    """Full years between two dates. Before this year's birthday, it is one year less."""
    had_birthday = (day.month, day.day) >= (birth_date.month, birth_date.day)
    return day.year - birth_date.year - (0 if had_birthday else 1)
