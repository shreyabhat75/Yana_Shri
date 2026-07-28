import sqlite3
import os
import json
from datetime import datetime
from utils import OUTPUT_DIR, ensure_dir

DB_PATH = os.path.join(OUTPUT_DIR, "yana.db")


def get_conn():
    ensure_dir(OUTPUT_DIR)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TEXT NOT NULL,
            email TEXT UNIQUE,
            name TEXT,
            avatar_url TEXT,
            auth_provider TEXT NOT NULL DEFAULT 'email'
        );

        CREATE TABLE IF NOT EXISTS sessions (
            session_id TEXT PRIMARY KEY,
            username TEXT,
            start_time TEXT NOT NULL,
            end_time TEXT,
            duration_seconds INTEGER,
            lesson TEXT,
            accuracy REAL,
            status TEXT DEFAULT 'active',
            results TEXT DEFAULT '[]',
            adaptive TEXT
        );

        CREATE TABLE IF NOT EXISTS progress (
            username TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            video_completed_at TEXT,
            quiz_score REAL,
            quiz_passed INTEGER DEFAULT 0,
            quiz_passed_at TEXT,
            quiz_attempts TEXT DEFAULT '[]',
            practice_completed_at TEXT,
            practice_accuracy REAL,
            PRIMARY KEY (username, chapter_id)
        );

        CREATE TABLE IF NOT EXISTS achievements (
            username TEXT NOT NULL,
            achievement_key TEXT NOT NULL,
            earned_at TEXT NOT NULL,
            PRIMARY KEY (username, achievement_key)
        );

        CREATE TABLE IF NOT EXISTS calibrations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            sa_freq REAL NOT NULL,
            note_name TEXT,
            stability REAL,
            saved_at TEXT NOT NULL
        );
    """)
    conn.commit()

    # Migrate existing database: add columns if they don't exist
    for col_sql in [
        "ALTER TABLE users ADD COLUMN email TEXT UNIQUE",
        "ALTER TABLE users ADD COLUMN name TEXT",
        "ALTER TABLE users ADD COLUMN avatar_url TEXT",
        "ALTER TABLE users ADD COLUMN auth_provider TEXT NOT NULL DEFAULT 'email'",
    ]:
        try:
            conn.execute(col_sql)
            conn.commit()
        except sqlite3.OperationalError:
            pass
    conn.close()


# --- Users ---

def get_user(username):
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def get_user_by_email(email):
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


def create_user(username, password_hash=None, role="user", email=None, name=None, avatar_url=None, auth_provider="email"):
    conn = get_conn()
    now = datetime.utcnow().isoformat() + "Z"
    try:
        conn.execute(
            "INSERT INTO users (username, password_hash, role, created_at, email, name, avatar_url, auth_provider) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (username, password_hash, role, now, email, name, avatar_url, auth_provider),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def list_users():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM users").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_or_create_google_user(google_id, email, name, avatar_url):
    user = get_user_by_email(email)
    if user:
        return user
    safe_username = email.split("@")[0].replace(".", "_")
    base = safe_username
    suffix = 1
    while get_user(safe_username):
        safe_username = f"{base}_{suffix}"
        suffix += 1
    ok = create_user(safe_username, password_hash=None, email=email, name=name, avatar_url=avatar_url, auth_provider="google")
    if not ok:
        return None
    return get_user_by_email(email)


# --- Sessions ---

def save_session(record):
    conn = get_conn()
    conn.execute(
        """INSERT OR REPLACE INTO sessions
           (session_id, username, start_time, end_time, duration_seconds, lesson, accuracy, status, results, adaptive)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            record["session_id"],
            record.get("username"),
            record["start_time"],
            record.get("end_time"),
            record.get("duration_seconds"),
            record.get("lesson"),
            record.get("accuracy"),
            record.get("status", "completed"),
            json.dumps(record.get("results", [])),
            json.dumps(record.get("adaptive")) if record.get("adaptive") else None,
        ),
    )
    conn.commit()
    conn.close()


def list_sessions(limit=50):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM sessions ORDER BY start_time DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    result = []
    for r in rows:
        d = dict(r)
        d["results"] = json.loads(d.get("results") or "[]")
        d["adaptive"] = json.loads(d.get("adaptive")) if d.get("adaptive") else None
        result.append(d)
    return result


# --- Progress ---

def get_progress(username):
    conn = get_conn()
    rows = conn.execute("SELECT * FROM progress WHERE username = ?", (username,)).fetchall()
    achievements = conn.execute(
        "SELECT achievement_key FROM achievements WHERE username = ?", (username,)
    ).fetchall()
    conn.close()

    chapters = {}
    for r in rows:
        d = dict(r)
        d.pop("username")
        d["quiz_attempts"] = json.loads(d.get("quiz_attempts") or "[]")
        d["quiz_passed"] = bool(d["quiz_passed"])
        chapters[d.pop("chapter_id")] = d

    return {
        "chapters": chapters,
        "achievements": [a["achievement_key"] for a in achievements],
    }


def update_video_completion(username, chapter_id):
    conn = get_conn()
    now = datetime.utcnow().isoformat() + "Z"
    conn.execute(
        """INSERT INTO progress (username, chapter_id, video_completed_at)
           VALUES (?, ?, ?)
           ON CONFLICT(username, chapter_id) DO UPDATE SET video_completed_at = COALESCE(progress.video_completed_at, ?)""",
        (username, str(chapter_id), now, now),
    )
    conn.commit()
    conn.close()


def record_quiz_attempt(username, chapter_id, score, per_question):
    conn = get_conn()
    now = datetime.utcnow().isoformat() + "Z"
    row = conn.execute(
        "SELECT quiz_attempts FROM progress WHERE username = ? AND chapter_id = ?",
        (username, str(chapter_id)),
    ).fetchone()
    attempts = json.loads(row["quiz_attempts"]) if row else []
    attempts.append({"score": score, "taken_at": now, "per_question": per_question})
    conn.execute(
        """INSERT INTO progress (username, chapter_id, quiz_score, quiz_attempts)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(username, chapter_id) DO UPDATE SET quiz_score = ?, quiz_attempts = ?""",
        (username, str(chapter_id), score, json.dumps(attempts), score, json.dumps(attempts)),
    )
    conn.commit()
    conn.close()


def mark_quiz_passed(username, chapter_id):
    conn = get_conn()
    now = datetime.utcnow().isoformat() + "Z"
    conn.execute(
        "UPDATE progress SET quiz_passed = 1, quiz_passed_at = ? WHERE username = ? AND chapter_id = ?",
        (now, username, str(chapter_id)),
    )
    conn.commit()
    conn.close()


def record_practice_completion(username, chapter_id, accuracy):
    conn = get_conn()
    now = datetime.utcnow().isoformat() + "Z"
    conn.execute(
        """INSERT INTO progress (username, chapter_id, practice_completed_at, practice_accuracy)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(username, chapter_id) DO UPDATE SET practice_completed_at = ?, practice_accuracy = ?""",
        (username, str(chapter_id), now, accuracy, now, accuracy),
    )
    conn.commit()
    conn.close()


def set_achievements(username, achievement_keys):
    conn = get_conn()
    now = datetime.utcnow().isoformat() + "Z"
    conn.execute("DELETE FROM achievements WHERE username = ?", (username,))
    for key in achievement_keys:
        conn.execute(
            "INSERT INTO achievements (username, achievement_key, earned_at) VALUES (?, ?, ?)",
            (username, key, now),
        )
    conn.commit()
    conn.close()


# --- Calibrations ---

def save_calibration(record):
    conn = get_conn()
    conn.execute(
        "INSERT INTO calibrations (username, sa_freq, note_name, stability, saved_at) VALUES (?, ?, ?, ?, ?)",
        (
            record.get("username"),
            record["sa_freq"],
            record.get("note_name"),
            record.get("stability"),
            record.get("saved_at", datetime.utcnow().isoformat() + "Z"),
        ),
    )
    conn.commit()
    conn.close()


def latest_calibration():
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM calibrations ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    if row:
        return dict(row)
    return None
