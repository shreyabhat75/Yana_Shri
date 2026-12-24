"""Regression checks for reviewing a submitted quiz after a page reload."""
from uuid import uuid4

from api import app, make_token
from courses import saved_quiz_result


def test_quiz_review_survives_a_new_browser_and_matches_achievements(monkeypatch):
    import courses

    chapter = {"id": 1, "quiz": [
        {"id": "note", "type": "mcq", "question": "Note?", "answer": "Sa"},
        {"id": "bool", "type": "truefalse", "question": "True?", "answer": True},
        {"id": "string", "type": "mcq", "question": "String?", "answer": "G string"},
    ]}
    course = {"chapters": [chapter, {"id": 2}], "pass_threshold": 70}
    monkeypatch.setattr(courses, "load_courses", lambda: course)
    owner = "learner_" + uuid4().hex
    headers = {"Authorization": "Bearer " + make_token(owner)}
    client = app.test_client()
    assert client.post("/complete-video", headers=headers, json={"chapter_id": 1}).status_code == 200
    for score, choices in [
        (0, ("Ri", False, "A string")),
        (66.67, ("Sa", True, "A string")),
        (100, ("Sa", True, "G string")),
    ]:
        answers = dict(zip(("note", "bool", "string"), choices))
        reply = client.post("/submit-quiz", headers=headers,
                            json={"chapter_id": 1, "answers": answers})
        assert reply.status_code == 200
        client = app.test_client()
        restored = client.get("/course/1", headers=headers).get_json()
        assert all("answer" not in q for q in restored["chapter"]["quiz"])
        state = restored["state"]
        result = state["quiz_result"]
        assert result["score"] == state["quiz_score"] == score
        assert result["passed"] == state["step_unlocked"]["practice"] == (score >= 70)
        assert result["per_question"] == reply.get_json()["per_question"]
        assert {m["id"]: m["response"] for m in result["per_question"]} == answers
        progress = client.get("/progress", headers=headers).get_json()
        assert progress["chapters"][0]["quiz_score"] == score
        assert not progress["chapters"][1]["unlocked"]
        assert progress["completed_chapters"] == 0
        assert bool(progress["achievements"]) == (score == 100)
    other = {"Authorization": "Bearer " + make_token("other_" + uuid4().hex)}
    assert client.get("/course/1?username=" + owner, headers=other).get_json()["state"]["quiz_result"] is None


def test_earlier_quiz_marks_are_preserved_without_inventing_selections():
    chapter = {"quiz": [{"id": 1, "question": "Note?"}]}
    marks = [{"id": "1", "question": "Note?", "correct": True}]
    state = {"quiz_passed": True, "quiz_attempts": [{"score": 100, "per_question": marks}]}
    result = saved_quiz_result(chapter, state)
    assert result["correct"] == 1 and result["per_question"] == marks
    assert "response" not in result["per_question"][0]
    chapter["quiz"][0]["question"] = "Changed question"
    assert not saved_quiz_result(chapter, state)["per_question"]
