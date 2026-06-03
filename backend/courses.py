"""Course module: structured learning with video + quiz + practice per chapter.

Data files:
  - data/courses.json          (static course content)
  - backend/outputs/progress.json  (per-user chapter progress)
"""
import copy
import json
import os
from datetime import datetime

from utils import DATA_DIR, OUTPUT_DIR, ensure_dir


COURSES_PATH = os.path.join(DATA_DIR, "courses.json")
PROGRESS_PATH = os.path.join(OUTPUT_DIR, "progress.json")
COURSE_VIDEOS_DIR = os.path.join(DATA_DIR, "course_videos")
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
    """Return the full course object, with a safe default if no file yet."""
    data = read_json(COURSES_PATH, None)
    if not data or not isinstance(data, dict):
        return copy.deepcopy(DEFAULT_COURSE)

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
    return data


def save_courses(payload):
    ensure_dir(DATA_DIR)
    chapters = payload.get("chapters") or []
    payload = dict(payload)
    payload["chapters"] = sorted(
        [c for c in chapters if isinstance(c, dict) and c.get("id") is not None],
        key=lambda c: c.get("id", 0),
    )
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
        })
    score = round((correct / total) * 100.0, 2)
    return score, per_question, total, correct


def load_progress():
    return read_json(PROGRESS_PATH, {})


def save_progress(progress):
    ensure_dir(OUTPUT_DIR)
    write_json(PROGRESS_PATH, progress)


def user_progress(progress, username):
    if not username:
        return {"chapters": {}, "achievements": []}
    return progress.get(username, {"chapters": {}, "achievements": []})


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
    user_p = progress.setdefault(username, {"chapters": {}, "achievements": []})
    chapters = user_p.setdefault("chapters", {})
    state = chapters.setdefault(str(chapter_id), {})
    if not state.get("video_completed_at"):
        state["video_completed_at"] = _now_iso()
    return user_p, state


def record_quiz_attempt(progress, username, chapter_id, score, per_question):
    user_p = progress.setdefault(username, {"chapters": {}, "achievements": []})
    chapters = user_p.setdefault("chapters", {})
    state = chapters.setdefault(str(chapter_id), {})
    state["quiz_score"] = score
    state.setdefault("quiz_attempts", [])
    state["quiz_attempts"].append({
        "score": score,
        "taken_at": _now_iso(),
        "per_question": per_question,
    })
    return user_p, state


def mark_quiz_passed(state):
    state["quiz_passed"] = True
    state["quiz_passed_at"] = _now_iso()


def record_practice_completion(progress, username, chapter_id, accuracy):
    user_p = progress.setdefault(username, {"chapters": {}, "achievements": []})
    chapters = user_p.setdefault("chapters", {})
    state = chapters.setdefault(str(chapter_id), {})
    state["practice_completed_at"] = _now_iso()
    state["practice_accuracy"] = round(float(accuracy), 2)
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


def recompute_achievements(course, user_p):
    chapters = user_p.get("chapters", {})
    earned = set(user_p.get("achievements", []))

    completed_ids = sorted(
        int(cid) for cid, state in chapters.items() if chapter_completed(state)
    )

    for cid in completed_ids:
        key = f"chapter_master_{cid}"
        if key in ACHIEVEMENTS:
            earned.add(key)

    # Swara expert: passed the practice for chapter 1 (Sa Ri Ga Ma Pa)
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
    return COURSE_VIDEOS_DIR
