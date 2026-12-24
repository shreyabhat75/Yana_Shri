"""Course module: structured learning with video + quiz + practice per chapter.

Data files:
  - data/courses.json          (static course content)
  - SQLite database            (per-user chapter progress)
"""
import copy
import io
import json
import mimetypes
import os
import re
import zipfile
from datetime import datetime

from utils import DATA_DIR, OUTPUT_DIR, ensure_dir
from database import get_progress, update_video_completion as db_video
from database import record_quiz_attempt as db_quiz_attempt
from database import mark_quiz_passed as db_quiz_passed
from database import record_practice_completion as db_practice
from database import set_achievements as db_set_achievements
from database import db_save_course, db_get_course


COURSES_PATH = os.path.join(DATA_DIR, "courses.json")
COURSE_VIDEOS_DIR = os.path.join(DATA_DIR, "course_videos")
COURSE_VIDEOS_ZIP = os.path.join(COURSE_VIDEOS_DIR, "Course.zip")
COURSE_ZIP_CACHE_DIR = os.path.join(OUTPUT_DIR, "zip_video_cache")
QUIZZES_PATH = os.path.join(DATA_DIR, "quizzes.json")

DEFAULT_COURSE = {
    "course_name": "Carnatic Violin Basics",
    "description": "",
    "pass_threshold": 70,
    "chapters": [],
}


def read_json(path, default):
    if not os.path.isfile(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError):
        return default


def write_json(path, payload):
    ensure_dir(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)


def _now_iso():
    return datetime.utcnow().isoformat() + "Z"


def load_courses():
    """Return the full course object, querying DB first or seeding from courses.json.
    Always synchronizes Cloudinary/external video URLs and new chapters from courses.json
    so stale database records never fall back to synthetic sample videos.
    """
    static_data = read_json(COURSES_PATH, None) or copy.deepcopy(DEFAULT_COURSE)
    static_chapters = {
        int(c.get("id")): c
        for c in static_data.get("chapters", [])
        if isinstance(c, dict) and c.get("id") is not None
    }

    data = db_get_course("default")
    need_db_sync = False

    if not data or not isinstance(data, dict):
        data = copy.deepcopy(static_data)
        need_db_sync = True
    else:
        # DB row exists: verify and sync external video URLs from courses.json
        db_chapters = data.get("chapters") or []
        db_chapter_ids = set()

        for chapter in db_chapters:
            if not isinstance(chapter, dict) or chapter.get("id") is None:
                continue
            cid = int(chapter.get("id"))
            db_chapter_ids.add(cid)
            if cid in static_chapters:
                st = static_chapters[cid]
                st_ext = st.get("video_external_url") or st.get("video_url")
                # If static courses.json defines a real external/cloud video URL, ensure DB has it
                if st_ext and (str(st_ext).startswith("http://") or str(st_ext).startswith("https://")):
                    if chapter.get("video_external_url") != st_ext or chapter.get("video_url") != st_ext:
                        chapter["video_external_url"] = st_ext
                        chapter["video_url"] = st_ext
                        need_db_sync = True
                for field in ("video_duration_seconds", "lesson_group", "swara"):
                    if field in st and field not in chapter:
                        chapter[field] = st[field]
                        need_db_sync = True

        # If static data has newer chapters not present in DB, add them
        for cid, st_ch in static_chapters.items():
            if cid not in db_chapter_ids:
                db_chapters.append(copy.deepcopy(st_ch))
                need_db_sync = True

        data["chapters"] = db_chapters

    chapters = data.get("chapters") or []
    quizzes = load_quizzes()

    merged = []
    for chapter in chapters:
        if not isinstance(chapter, dict) or chapter.get("id") is None:
            continue
        cid = int(chapter.get("id"))
        if (not chapter.get("quiz")) and cid in quizzes:
            chapter = {**chapter, "quiz": quizzes[cid]}
        merged.append(chapter)

    data["chapters"] = sorted(
        merged,
        key=lambda c: c.get("id", 0),
    )
    if "pass_threshold" not in data:
        data["pass_threshold"] = 70

    if need_db_sync:
        try:
            db_save_course("default", data)
        except Exception:
            pass

    return data


def save_courses(payload):
    ensure_dir(DATA_DIR)
    chapters = payload.get("chapters") or []
    payload = dict(payload)
    payload["chapters"] = sorted(
        [c for c in chapters if isinstance(c, dict) and c.get("id") is not None],
        key=lambda c: c.get("id", 0),
    )
    try:
        db_save_course("default", payload)
    except Exception:
        pass
    write_json(COURSES_PATH, payload)
    save_quizzes_from_course(payload)


def load_quizzes():
    data = read_json(QUIZZES_PATH, [])
    out = {}
    if isinstance(data, dict):
        data = data.get("chapters", [])
    if not isinstance(data, list):
        return out
    for row in data:
        if not isinstance(row, dict):
            continue
        try:
            chapter = int(row.get("chapter"))
        except (TypeError, ValueError):
            continue
        questions = row.get("questions")
        if isinstance(questions, list):
            out[chapter] = questions
    return out


def save_quizzes_from_course(course):
    rows = []
    for chapter in course.get("chapters", []):
        if not isinstance(chapter, dict) or chapter.get("id") is None:
            continue
        rows.append({
            "chapter": int(chapter.get("id")),
            "questions": chapter.get("quiz") or [],
        })
    write_json(QUIZZES_PATH, rows)


def find_chapter(course, chapter_id):
    try:
        cid = int(chapter_id)
    except (TypeError, ValueError):
        return None
    for chapter in course.get("chapters", []):
        if int(chapter.get("id", -1)) == cid:
            return chapter
    return None


def normalize_question(question):
    """Coerce question into a stable shape with a string id and type."""
    if not isinstance(question, dict):
        return None
    qid = str(question.get("id") or question.get("question", "")[:24])
    qtype = (question.get("type") or "mcq").lower()
    out = {
        "id": qid,
        "type": qtype,
        "question": question.get("question", ""),
    }
    if "options" in question:
        out["options"] = list(question["options"])
    if "answer" in question:
        out["answer"] = question["answer"]
    if "pairs" in question:
        out["pairs"] = list(question["pairs"])
    return out


def score_answer(question, response):
    """Return True/False for a single question vs the user's response.

    Supports: mcq, truefalse, match_swara, raga.
    """
    if not isinstance(question, dict):
        return False
    qtype = (question.get("type") or "mcq").lower()
    answer = question.get("answer")

    if qtype in ("mcq", "raga"):
        return str(response).strip().lower() == str(answer).strip().lower()

    if qtype == "truefalse":
        truthy = {"true", "t", "1", "yes"}
        falsy = {"false", "f", "0", "no"}
        response_norm = str(response).strip().lower()
        if isinstance(answer, bool):
            target = "true" if answer else "false"
        else:
            target = str(answer).strip().lower()
        if target in truthy:
            return response_norm in truthy
        if target in falsy:
            return response_norm in falsy
        return response_norm == target

    if qtype == "match_swara":
        if not isinstance(response, dict) or not isinstance(answer, dict):
            return False
        if not answer:
            return False
        correct = 0
        for key, expected in answer.items():
            if str(response.get(key, "")).strip().lower() == str(expected).strip().lower():
                correct += 1
        return correct == len(answer)

    return False


def score_quiz(chapter, answers):
    """Return (score_percent, per_question_results, total_questions, correct_count)."""
    quiz = chapter.get("quiz") or []
    total = len(quiz)
    if total == 0:
        return 0.0, [], 0, 0
    answers_map = answers if isinstance(answers, dict) else {}
    per_question = []
    correct = 0
    for question in quiz:
        qid = str(question.get("id"))
        result = score_answer(question, answers_map.get(qid))
        if result:
            correct += 1
        per_question.append({
            "id": qid,
            "question": question.get("question", ""),
            "type": question.get("type", "mcq"),
            "correct": result,
            "response": answers_map.get(qid),
        })
    score = round((correct / total) * 100.0, 2)
    return score, per_question, total, correct


def saved_quiz_result(chapter, state):
    """Return the submitted answers and marks, never the answer key."""
    attempts = state.get("quiz_attempts") or []
    if not attempts:
        return None
    attempt = attempts[-1]
    marks = attempt.get("per_question") or []
    quiz = chapter.get("quiz") or []
    same_quiz = (len(marks) == len(quiz) and all(
        mark["id"] == str(question.get("id"))
        and mark.get("question") == question.get("question", "")
        for mark, question in zip(marks, quiz)
    ))
    return {
        "score": attempt["score"],
        "passed": bool(state.get("quiz_passed")),
        "correct": sum(bool(mark.get("correct")) for mark in marks),
        "total_questions": len(marks),
        "per_question": marks if same_quiz else [],
    }


def load_progress(username=""):
    """Return the user's progress record from the database.

    Falls back to an empty default when ``username`` is empty. The previous
    implementation returned ``{}`` unconditionally, which meant every request
    for /courses, /progress, /achievements started from a blank slate and
    progress never appeared in the UI.

    When called inside a Flask request without a username argument, the
    current request's username is resolved automatically so existing route
    handlers work unchanged.
    """
    if not username:
        try:
            from flask import request
            username = _resolve_request_username(request)
        except Exception:
            username = ""
    if not username:
        return {"chapters": {}, "achievements": []}
    return get_progress(username)


def save_progress(progress, username=""):
    """Persist the user's achievements set.

    Chapter fields are already saved by ``record_video_completion``,
    ``record_quiz_attempt`` etc. via direct database calls; this helper is
    kept so callers that need to flush achievement updates have a single
    entry point.
    """
    if not username:
        try:
            from flask import request
            username = _resolve_request_username(request)
        except Exception:
            username = ""
    if not username:
        return
    achievements = progress.get("achievements", []) if isinstance(progress, dict) else []
    db_set_achievements(username, sorted(set(achievements)))


def _resolve_request_username(req):
    """Resolve the current username from a Flask request.

    Mirrors ``api._resolve_username`` but kept here so this module stays
    independent of the Flask app instance.
    """
    if not req:
        return ""
    payload = {}
    raw = ""
    try:
        raw = (req.args.get("username") or "").strip()
    except Exception:
        raw = ""
    if raw:
        return raw[:64]
    try:
        user_header = req.headers.get("X-User") or ""
        if user_header:
            payload = json.loads(user_header)
            raw = (payload.get("username") or "").strip()
            if raw:
                return raw[:64]
    except Exception:
        pass
    try:
        raw = (req.cookies.get("yana_user") or "").strip()
    except Exception:
        raw = ""
    if raw:
        return raw[:64]
    return ""


def user_progress(progress, username):
    if not username:
        return {"chapters": {}, "achievements": []}
    return get_progress(username)


def chapter_state(user_p, chapter_id):
    cid = str(chapter_id)
    return user_p.get("chapters", {}).get(cid, {})


def is_chapter_unlocked(course, user_p, chapter_id):
    """Chapter 1 is always unlocked. Subsequent chapters require prev chapter done."""
    try:
        cid = int(chapter_id)
    except (TypeError, ValueError):
        return False
    if cid <= 1:
        return True
    prev_state = chapter_state(user_p, cid - 1)
    return chapter_completed(prev_state)


def chapter_completed(state):
    if not state:
        return False
    return bool(
        state.get("video_completed_at")
        and state.get("quiz_passed")
        and state.get("practice_completed_at")
    )


def chapter_step_unlocked(state, step):
    """step in {'video','quiz','practice'} returns whether that step is open."""
    if not state:
        return step == "video"
    if step == "video":
        return True
    if step == "quiz":
        return bool(state.get("video_completed_at"))
    if step == "practice":
        return bool(state.get("video_completed_at") and state.get("quiz_passed"))
    return False


def record_video_completion(progress, username, chapter_id):
    db_video(username, chapter_id)
    user_p = get_progress(username)
    state = chapter_state(user_p, chapter_id)
    return user_p, state


def record_quiz_attempt(progress, username, chapter_id, score, per_question):
    db_quiz_attempt(username, chapter_id, score, per_question)
    user_p = get_progress(username)
    state = chapter_state(user_p, chapter_id)
    return user_p, state


def mark_quiz_passed(state, username=None, chapter_id=None):
    if username and chapter_id:
        db_quiz_passed(username, chapter_id)


def record_practice_completion(progress, username, chapter_id, accuracy):
    db_practice(username, chapter_id, round(float(accuracy), 2))
    user_p = get_progress(username)
    state = chapter_state(user_p, chapter_id)
    return user_p, state


# -- Achievements --------------------------------------------------------

ACHIEVEMENTS = {
    "chapter_master_1": {"label": "Chapter Master · Swaras", "icon": "📚", "description": "Completed Chapter 1 end to end."},
    "chapter_master_2": {"label": "Chapter Master · Sarali", "icon": "📚", "description": "Completed Chapter 2 end to end."},
    "chapter_master_3": {"label": "Chapter Master · Mohanam", "icon": "📚", "description": "Completed Chapter 3 end to end."},
    "swara_expert": {"label": "Swara Expert", "icon": "🎻", "description": "Passed the practice for the foundational Sa-Ri-Ga-Ma chapter."},
    "quiz_champion": {"label": "Quiz Champion", "icon": "🧠", "description": "Scored 100% on any quiz."},
    "consistent_learner": {"label": "Consistent Learner", "icon": "🔥", "description": "Completed 3 chapters."},
    "course_finisher": {"label": "Course Finisher", "icon": "🏆", "description": "Completed every chapter in the course."},
}


def recompute_achievements(course, user_p, username=""):
    chapters = user_p.get("chapters", {})
    earned = set(user_p.get("achievements", []))

    completed_ids = sorted(
        int(cid) for cid, state in chapters.items() if chapter_completed(state)
    )

    for cid in completed_ids:
        key = f"chapter_master_{cid}"
        if key in ACHIEVEMENTS:
            earned.add(key)

    state1 = chapters.get("1", {})
    if state1.get("practice_completed_at") and state1.get("practice_accuracy", 0) >= 80:
        earned.add("swara_expert")

    if any(state.get("quiz_score") == 100 for state in chapters.values()):
        earned.add("quiz_champion")

    if len(completed_ids) >= 3:
        earned.add("consistent_learner")

    total_chapters = len(course.get("chapters", []))
    if total_chapters and len(completed_ids) >= total_chapters:
        earned.add("course_finisher")

    user_p["achievements"] = sorted(earned)
    if username:
        db_set_achievements(username, sorted(earned))


def decorate_progress(course, user_p):
    """Add derived fields (current chapter, completion %, badges) for the UI."""
    chapters = user_p.get("chapters", {})
    completed = sum(1 for state in chapters.values() if chapter_completed(state))
    total = len(course.get("chapters", []))
    completion_percent = round((completed / total) * 100.0, 1) if total else 0.0

    # current chapter = first one not completed (or 0 if done)
    current = 0
    for chapter in course.get("chapters", []):
        if not chapter_completed(chapters.get(str(chapter["id"]), {})):
            current = chapter["id"]
            break

    # per-chapter flags
    chapter_view = []
    for chapter in course.get("chapters", []):
        cid = str(chapter["id"])
        state = chapters.get(cid, {})
        chapter_view.append({
            "id": chapter["id"],
            "title": chapter.get("title", ""),
            "video_completed": bool(state.get("video_completed_at")),
            "quiz_score": state.get("quiz_score"),
            "quiz_passed": bool(state.get("quiz_passed")),
            "practice_completed": bool(state.get("practice_completed_at")),
            "practice_accuracy": state.get("practice_accuracy"),
            "completed": chapter_completed(state),
            "unlocked": is_chapter_unlocked(course, user_p, chapter["id"]),
            "step_unlocked": {
                "video": True,
                "quiz": chapter_step_unlocked(state, "quiz"),
                "practice": chapter_step_unlocked(state, "practice"),
            },
        })

    badges = [
        {**ACHIEVEMENTS[key], "id": key}
        for key in user_p.get("achievements", [])
        if key in ACHIEVEMENTS
    ]

    return {
        "chapters": chapter_view,
        "achievements": badges,
        "completed_chapters": completed,
        "total_chapters": total,
        "completion_percent": completion_percent,
        "current_chapter_id": current,
    }


def ensure_video_dir():
    ensure_dir(COURSE_VIDEOS_DIR)


# ---------------------------------------------------------------------------
# Zip-backed video streaming.
#
# Course videos live in data/course_videos/Course.zip to avoid filling the
# filesystem. We never extract the whole archive. For each request we:
#   1. Look up the chapter's `video_zip_entry` in courses.json.
#   2. Find that entry inside the zip's central directory.
#   3. Stream its bytes (HTTP Range aware) directly from the archive.
#   4. Optionally cache the extracted file to backend/outputs/zip_video_cache/
#      so subsequent plays are served from disk with no zip overhead.
# ---------------------------------------------------------------------------

_VIDEO_EXT_RE = re.compile(r"\.(mp4|m4v|mov|webm|mkv|avi)$", re.IGNORECASE)


def ensure_zip_cache_dir():
    ensure_dir(COURSE_ZIP_CACHE_DIR)


def list_zip_videos():
    """Return a metadata list of every .mp4 (etc.) inside the course videos zip.

    Skips macOS resource forks (``__MACOSX``) and ``.DS_Store`` entries.
    """
    if not os.path.isfile(COURSE_VIDEOS_ZIP):
        return []
    out = []
    try:
        with zipfile.ZipFile(COURSE_VIDEOS_ZIP, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                name = info.filename
                base = os.path.basename(name)
                if name.startswith("__MACOSX/") or base.startswith("._") or base == ".DS_Store":
                    continue
                if not _VIDEO_EXT_RE.search(base):
                    continue
                out.append({
                    "entry": name,
                    "filename": base,
                    "size_bytes": info.file_size,
                })
    except (zipfile.BadZipFile, OSError):
        return []
    out.sort(key=lambda r: r["filename"].lower())
    return out


def _cache_key(entry):
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(entry))
    return safe


def cached_video_path(entry):
    return os.path.join(COURSE_ZIP_CACHE_DIR, _cache_key(entry))


def ensure_video_extracted(entry):
    """Extract a single zip entry to the cache directory if not already there.

    Returns the path on disk. Raises FileNotFoundError if the entry isn't in
    the archive.
    """
    if not os.path.isfile(COURSE_VIDEOS_ZIP):
        raise FileNotFoundError(f"Course video archive missing: {COURSE_VIDEOS_ZIP}")
    target = cached_video_path(entry)
    if os.path.isfile(target) and os.path.getsize(target) > 0:
        return target
    ensure_zip_cache_dir()
    with zipfile.ZipFile(COURSE_VIDEOS_ZIP, "r") as zf:
        try:
            with zf.open(entry, "r") as src, open(target, "wb") as dst:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    dst.write(chunk)
        except KeyError as exc:
            raise FileNotFoundError(f"Entry not found in zip: {entry}") from exc
    return target


def open_zip_video(entry, mode="rb"):
    """Return an open file-like for ``entry`` inside the zip without extracting.

    Caller is responsible for closing the returned object.
    """
    if not os.path.isfile(COURSE_VIDEOS_ZIP):
        raise FileNotFoundError(f"Course video archive missing: {COURSE_VIDEOS_ZIP}")
    zf = zipfile.ZipFile(COURSE_VIDEOS_ZIP, "r")
    try:
        info = zf.getinfo(entry)
    except KeyError as exc:
        zf.close()
        raise FileNotFoundError(f"Entry not found in zip: {entry}") from exc
    stream = zf.open(info, mode)
    # Expose the underlying zip so the caller can close both atomically.
    stream._zip = zf  # type: ignore[attr-defined]
    return stream


def video_mimetype(filename):
    mime, _ = mimetypes.guess_type(filename)
    return mime or "video/mp4"


def chapter_video_url(chapter):
    """Return the URL the frontend should put in <video src=...> for this chapter.
    Prefers external cloud storage URLs (Cloudinary/YouTube/S3), then zip-backed route,
    then local filesystem route.
    """
    if not isinstance(chapter, dict):
        return None
    ext_url = chapter.get("video_external_url") or chapter.get("video_url")
    if ext_url and (str(ext_url).startswith("http://") or str(ext_url).startswith("https://")):
        return ext_url
    zip_entry = chapter.get("video_zip_entry")
    if zip_entry:
        try:
            cid = int(chapter.get("id"))
        except (TypeError, ValueError):
            return None
        return f"/uploads/zip-video/{cid}"
    legacy = chapter.get("video")
    if legacy:
        return f"/uploads/course_videos/{legacy}"
    return None


def find_chapter_video_zip_entry(course, chapter_id):
    chapter = find_chapter(course, chapter_id)
    if not chapter:
        return None
    return chapter.get("video_zip_entry")
