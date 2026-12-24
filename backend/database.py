import sqlite3
import os
import shutil
import json
import uuid
from datetime import datetime, timezone
from utils import OUTPUT_DIR, DATA_DIR, ensure_dir

DB_PATH = os.path.join(OUTPUT_DIR, "yana.db")
SEED_DB_PATH = os.path.join(DATA_DIR, "seed_yana.db")


def ensure_seeded_db():
    ensure_dir(OUTPUT_DIR)
    needs_seed = False
    if not os.path.exists(DB_PATH) or os.path.getsize(DB_PATH) == 0:
        needs_seed = True
    else:
        try:
            temp_conn = sqlite3.connect(DB_PATH, timeout=5.0)
            cur = temp_conn.cursor()
            cur.execute("SELECT count(*) FROM users")
            user_count = cur.fetchone()[0]
            temp_conn.close()
            if user_count == 0:
                needs_seed = True
        except Exception:
            needs_seed = True

    if needs_seed and os.path.isfile(SEED_DB_PATH):
        try:
            shutil.copyfile(SEED_DB_PATH, DB_PATH)
            print(f"[db] Successfully restored seed database from {SEED_DB_PATH}")
        except Exception as e:
            print(f"[db] Warning: could not restore seed database: {e}")


def _now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def get_conn(timeout=15.0):
    ensure_seeded_db()
    conn = sqlite3.connect(DB_PATH, timeout=timeout)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=15000")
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
            swaras TEXT DEFAULT '[]',
            lesson_meta TEXT DEFAULT '{}',
            results TEXT DEFAULT '[]',
            attempts TEXT DEFAULT '[]',
            adaptive TEXT,
            raga TEXT,
            exercise TEXT DEFAULT '[]',
            step_index INTEGER DEFAULT 0,
            updated_at TEXT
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

        CREATE TABLE IF NOT EXISTS courses (
            id TEXT PRIMARY KEY,
            course_name TEXT NOT NULL,
            description TEXT,
            pass_threshold INTEGER DEFAULT 70,
            data TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tasks (
            task_id TEXT PRIMARY KEY,
            task_type TEXT NOT NULL,
            username TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            progress INTEGER DEFAULT 0,
            result TEXT,
            error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
    """)
    conn.commit()

    # Migrate existing database: add columns if they don't exist
    for col_sql in [
        "ALTER TABLE users ADD COLUMN email TEXT UNIQUE",
        "ALTER TABLE users ADD COLUMN name TEXT",
        "ALTER TABLE users ADD COLUMN avatar_url TEXT",
        "ALTER TABLE users ADD COLUMN auth_provider TEXT NOT NULL DEFAULT 'email'",
        "ALTER TABLE sessions ADD COLUMN swaras TEXT DEFAULT '[]'",
        "ALTER TABLE sessions ADD COLUMN lesson_meta TEXT DEFAULT '{}'",
        "ALTER TABLE sessions ADD COLUMN attempts TEXT DEFAULT '[]'",
        "ALTER TABLE sessions ADD COLUMN raga TEXT",
        "ALTER TABLE sessions ADD COLUMN exercise TEXT DEFAULT '[]'",
        "ALTER TABLE sessions ADD COLUMN step_index INTEGER DEFAULT 0",
        "ALTER TABLE sessions ADD COLUMN updated_at TEXT",
    ]:
        try:
            conn.execute(col_sql)
            conn.commit()
        except sqlite3.OperationalError:
            pass

    # Ensure admin role for configured admin accounts
    try:
        conn.execute(
            "UPDATE users SET role = 'admin' WHERE LOWER(email) = 'shreyab232@gmail.com' OR LOWER(username) = 'shreyab232'"
        )
        conn.commit()
    except Exception:
        pass

    # Ensure default course has latest external Cloudinary video URLs from courses.json
    try:
        courses_file = os.path.join(DATA_DIR, "courses.json")
        if os.path.isfile(courses_file):
            with open(courses_file, "r", encoding="utf-8") as f:
                c_json = json.load(f)
            row = conn.execute("SELECT data FROM courses WHERE id = 'default'").fetchone()
            if not row:
                conn.execute(
                    "INSERT INTO courses (id, course_name, description, pass_threshold, data, updated_at) VALUES ('default', ?, ?, ?, ?, ?)",
                    (
                        c_json.get("course_name", "Carnatic Violin Basics"),
                        c_json.get("description", ""),
                        c_json.get("pass_threshold", 70),
                        json.dumps(c_json),
                        _now_iso(),
                    ),
                )
                conn.commit()
            else:
                existing = json.loads(row[0]) if row[0] else {}
                existing_chapters = existing.get("chapters", [])
                st_chapters = {
                    int(c["id"]): c
                    for c in c_json.get("chapters", [])
                    if isinstance(c, dict) and "id" in c
                }
                updated = False
                for ch in existing_chapters:
                    cid = int(ch.get("id", -1))
                    if cid in st_chapters:
                        st_url = st_chapters[cid].get("video_external_url") or st_chapters[cid].get("video_url")
                        if st_url and (str(st_url).startswith("http://") or str(st_url).startswith("https://")):
                            if ch.get("video_external_url") != st_url or ch.get("video_url") != st_url:
                                ch["video_external_url"] = st_url
                                ch["video_url"] = st_url
                                updated = True
                if updated:
                    existing["chapters"] = existing_chapters
                    conn.execute(
                        "UPDATE courses SET data = ?, updated_at = ? WHERE id = 'default'",
                        (json.dumps(existing), _now_iso()),
                    )
                    conn.commit()
    except Exception:
        pass

    conn.close()


# --- Users ---

def update_user_role(username, role="admin"):
    conn = get_conn()
    conn.execute("UPDATE users SET role = ? WHERE username = ? OR email = ?", (role, username, username))
    conn.commit()
    conn.close()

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
    now = _now_iso()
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

def _row_to_session_dict(row):
    if not row:
        return None
    d = dict(row)
    for json_col in ("results", "attempts", "swaras", "exercise"):
        raw = d.get(json_col)
        if isinstance(raw, str):
            try:
                d[json_col] = json.loads(raw)
            except Exception:
                d[json_col] = []
        elif raw is None:
            d[json_col] = []

    for obj_col in ("lesson_meta", "adaptive"):
        raw = d.get(obj_col)
        if isinstance(raw, str):
            try:
                d[obj_col] = json.loads(raw)
            except Exception:
                d[obj_col] = None
    return d


def create_session(record):
    conn = get_conn()
    now = _now_iso()
    session_id = record.get("session_id") or uuid.uuid4().hex
    record["session_id"] = session_id
    conn.execute(
        """INSERT OR REPLACE INTO sessions
           (session_id, username, start_time, end_time, duration_seconds, lesson,
            accuracy, status, swaras, lesson_meta, results, attempts, adaptive,
            raga, exercise, step_index, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            session_id,
            record.get("username"),
            record.get("start_time") or now,
            record.get("end_time"),
            record.get("duration_seconds"),
            record.get("lesson"),
            record.get("accuracy"),
            record.get("status", "active"),
            json.dumps(record.get("swaras", [])),
            json.dumps(record.get("lesson_meta", {})),
            json.dumps(record.get("results", [])),
            json.dumps(record.get("attempts", [])),
            json.dumps(record.get("adaptive")) if record.get("adaptive") else None,
            record.get("raga"),
            json.dumps(record.get("exercise", [])),
            record.get("step_index", 0),
            now,
        ),
    )
    conn.commit()
    conn.close()
    return get_session(session_id)


def get_session(session_id):
    if not session_id:
        return None
    conn = get_conn()
    row = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
    conn.close()
    return _row_to_session_dict(row)


def get_latest_active_session(username=None, raga=None):
    conn = get_conn()
    query = "SELECT * FROM sessions WHERE status = 'active'"
    params = []
    if username and username != "guest":
        query += " AND username = ?"
        params.append(username)
    if raga:
        query += " AND raga = ?"
        params.append(raga)
    elif raga is False:
        query += " AND raga IS NULL"
    query += " ORDER BY start_time DESC LIMIT 1"

    row = conn.execute(query, tuple(params)).fetchone()
    conn.close()
    return _row_to_session_dict(row)


def update_session(session_id, **updates):
    if not session_id or not updates:
        return None
    conn = get_conn()
    now = _now_iso()
    updates["updated_at"] = now

    set_clauses = []
    params = []
    for k, v in updates.items():
        set_clauses.append(f"{k} = ?")
        if isinstance(v, (list, dict)):
            params.append(json.dumps(v))
        else:
            params.append(v)
    params.append(session_id)

    sql = f"UPDATE sessions SET {', '.join(set_clauses)} WHERE session_id = ?"
    conn.execute(sql, tuple(params))
    conn.commit()
    conn.close()
    return get_session(session_id)


def save_session_record(record):
    conn = get_conn()
    now = _now_iso()
    conn.execute(
        """INSERT OR REPLACE INTO sessions
           (session_id, username, start_time, end_time, duration_seconds, lesson,
            accuracy, status, results, adaptive, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            record["session_id"],
            record.get("username"),
            record.get("start_time") or now,
            record.get("end_time"),
            record.get("duration_seconds"),
            record.get("lesson"),
            record.get("accuracy"),
            record.get("status", "completed"),
            json.dumps(record.get("results", [])),
            json.dumps(record.get("adaptive")) if record.get("adaptive") else None,
            now,
        ),
    )
    conn.commit()
    conn.close()


save_session = save_session_record


def list_sessions(username=None, limit=50):
    conn = get_conn()
    if username and username != "guest":
        rows = conn.execute(
            "SELECT * FROM sessions WHERE username = ? ORDER BY start_time DESC LIMIT ?",
            (username, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM sessions ORDER BY start_time DESC LIMIT ?", (limit,)
        ).fetchall()
    conn.close()
    return [_row_to_session_dict(r) for r in rows]


# --- Courses ---

def db_save_course(course_id, course_dict):
    conn = get_conn()
    now = _now_iso()
    conn.execute(
        """INSERT OR REPLACE INTO courses (id, course_name, description, pass_threshold, data, updated_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            course_id,
            course_dict.get("course_name", "Carnatic Violin Basics"),
            course_dict.get("description", ""),
            course_dict.get("pass_threshold", 70),
            json.dumps(course_dict),
            now,
        ),
    )
    conn.commit()
    conn.close()


def db_get_course(course_id="default"):
    conn = get_conn()
    row = conn.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
    conn.close()
    if not row:
        return None
    try:
        return json.loads(row["data"])
    except Exception:
        return None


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
    now = _now_iso()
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
    now = _now_iso()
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
    now = _now_iso()
    conn.execute(
        "UPDATE progress SET quiz_passed = 1, quiz_passed_at = ? WHERE username = ? AND chapter_id = ?",
        (now, username, str(chapter_id)),
    )
    conn.commit()
    conn.close()


def record_practice_completion(username, chapter_id, accuracy):
    conn = get_conn()
    now = _now_iso()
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
    now = _now_iso()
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
            record.get("saved_at", _now_iso()),
        ),
    )
    conn.commit()
    conn.close()


def latest_calibration(username):
    conn = get_conn()
    row = conn.execute(
        "SELECT sa_freq, note_name, stability, saved_at FROM calibrations "
        "WHERE username = ? ORDER BY id DESC LIMIT 1", (username,)
    ).fetchone()
    conn.close()
    if row:
        return dict(row)
    return None


# --- Background Tasks ---

def _row_to_task_dict(row):
    if not row:
        return None
    d = dict(row)
    if d.get("result"):
        try:
            d["result"] = json.loads(d["result"])
        except Exception:
            pass
    return d


def db_create_task(task_id, task_type, username=None):
    conn = get_conn()
    now = _now_iso()
    conn.execute(
        """INSERT INTO tasks (task_id, task_type, username, status, progress, created_at, updated_at)
           VALUES (?, ?, ?, 'pending', 0, ?, ?)""",
        (task_id, task_type, username, now, now),
    )
    conn.commit()
    conn.close()
    return db_get_task(task_id)


def db_update_task(task_id, status=None, progress=None, result=None, error=None):
    conn = get_conn()
    now = _now_iso()
    clauses = ["updated_at = ?"]
    params = [now]
    if status is not None:
        clauses.append("status = ?")
        params.append(status)
    if progress is not None:
        clauses.append("progress = ?")
        params.append(int(progress))
    if result is not None:
        clauses.append("result = ?")
        params.append(json.dumps(result) if isinstance(result, (dict, list)) else str(result))
    if error is not None:
        clauses.append("error = ?")
        params.append(str(error))
    params.append(task_id)
    conn.execute(f"UPDATE tasks SET {', '.join(clauses)} WHERE task_id = ?", tuple(params))
    conn.commit()
    conn.close()
    return db_get_task(task_id)


def db_get_task(task_id):
    if not task_id:
        return None
    conn = get_conn()
    row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    conn.close()
    return _row_to_task_dict(row)


def db_list_tasks(username=None, limit=20):
    conn = get_conn()
    if username and username != "guest":
        rows = conn.execute(
            "SELECT * FROM tasks WHERE username = ? ORDER BY created_at DESC LIMIT ?",
            (username, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    conn.close()
    return [_row_to_task_dict(r) for r in rows]


def db_get_task_stats():
    """Returns count of tasks grouped by status."""
    conn = get_conn()
    rows = conn.execute("SELECT status, COUNT(*) FROM tasks GROUP BY status").fetchall()
    conn.close()
    stats = {"pending": 0, "processing": 0, "completed": 0, "failed": 0}
    for row in rows:
        if row[0] in stats:
            stats[row[0]] = row[1]
    return stats

