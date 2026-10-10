import io
import time
import wave
import uuid
import threading
import pytest
import numpy as np

from database import (
    create_session,
    get_session,
    get_latest_active_session,
    update_session,
    save_session_record,
    list_sessions,
    db_save_course,
    db_get_course,
)
import courses as courses_module
from api import app


def generate_wav_bytes(freq=220.0, duration=1.5, sr=22050):
    """Synthesize a pure sine wave in standard 16-bit PCM WAV format."""
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    audio = (np.sin(2 * np.pi * freq * t) * 0.5 * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(audio.tobytes())
    return buf.getvalue()


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_db_session_crud():
    sess_id = f"test_{uuid.uuid4().hex}"
    record = {
        "session_id": sess_id,
        "username": "tester",
        "lesson": "lesson1",
        "swaras": ["Sa", "Ri", "Ga"],
        "status": "active",
        "step_index": 0,
        "results": [],
        "attempts": [],
    }
    created = create_session(record)
    assert created is not None
    assert created["session_id"] == sess_id
    assert created["swaras"] == ["Sa", "Ri", "Ga"]
    assert created["status"] == "active"

    # Fetch
    fetched = get_session(sess_id)
    assert fetched is not None
    assert fetched["session_id"] == sess_id
    assert fetched["lesson"] == "lesson1"

    # Update
    updated = update_session(
        sess_id,
        step_index=1,
        results=[{"target": "Sa", "correct": True}],
    )
    assert updated["step_index"] == 1
    assert len(updated["results"]) == 1

    # Active lookup
    active = get_latest_active_session(username="tester")
    assert active is not None
    assert active["session_id"] == sess_id

    # Complete session
    update_session(sess_id, status="completed", accuracy=100.0)
    completed = get_session(sess_id)
    assert completed["status"] == "completed"
    assert completed["accuracy"] == 100.0

    # List sessions
    all_sess = list_sessions(username="tester", limit=10)
    assert any(s["session_id"] == sess_id for s in all_sess)


def test_db_course_crud():
    test_course_id = f"course_{uuid.uuid4().hex[:8]}"
    course_data = {
        "course_name": "Test Carnatic Course",
        "description": "A course for testing DB persistence",
        "pass_threshold": 75,
        "chapters": [
            {"id": 1, "title": "Intro to Sa", "swaras": ["Sa"]},
            {"id": 2, "title": "Intro to Ri", "swaras": ["Ri"]},
        ],
    }

    db_save_course(test_course_id, course_data)
    loaded = db_get_course(test_course_id)
    assert loaded is not None
    assert loaded["course_name"] == "Test Carnatic Course"
    assert len(loaded["chapters"]) == 2
    assert loaded["pass_threshold"] == 75


def test_stateless_practice_session_flow(client):
    # 1. Start session via API
    start_resp = client.post("/start-session", json={"lesson": "lesson1", "swaras": ["Sa", "Ri"]})
    assert start_resp.status_code == 200
    start_data = start_resp.get_json()
    assert "session_id" in start_data
    session_id = start_data["session_id"]
    assert start_data["swaras"] == ["Sa", "Ri"]

    # 2. Practice Step 1 using explicit session_id and audio
    wav_bytes = generate_wav_bytes(freq=220.0, duration=2.0)
    data = {
        "audio": (io.BytesIO(wav_bytes), "step1.wav", "audio/wav"),
        "session_id": session_id,
        "duration": "2.0",
        "sa": "220.0",
        "retries": "0",
    }
    step_resp = client.post("/practice-step", data=data, content_type="multipart/form-data")
    assert step_resp.status_code == 200
    step_data = step_resp.get_json()
    assert step_data["session_id"] == session_id
    assert step_data["target"] == "Sa"
    assert step_data["correct"] is True
    assert step_data["next_index"] == 1
    assert step_data["next_target"] == "Ri"
    assert step_data["finished"] is False

    # Check database state directly
    db_record = get_session(session_id)
    assert db_record is not None
    assert db_record["step_index"] == 1
    assert len(db_record["results"]) == 1
    assert len(db_record["attempts"]) == 1

    # 3. Save session via API using session_id
    save_resp = client.post("/save-session", json={"session_id": session_id})
    assert save_resp.status_code == 200
    saved_data = save_resp.get_json()
    assert saved_data["session_id"] == session_id
    assert saved_data["status"] == "completed"
    assert "accuracy" in saved_data

    # Check database record status
    final_db = get_session(session_id)
    assert final_db["status"] == "completed"


def test_raga_practice_stateless_flow(client):
    # Step 1: Initialize raga practice with client audio
    wav_bytes = generate_wav_bytes(freq=220.0, duration=2.0)
    data = {
        "audio": (io.BytesIO(wav_bytes), "raga1.wav", "audio/wav"),
        "raga": "Mayamalavagowla",
        "exercise": "Sa Ri Ga Ma",
        "sa": "220.0",
    }
    resp1 = client.post("/raga-practice", data=data, content_type="multipart/form-data")
    assert resp1.status_code == 200
    res1 = resp1.get_json()
    assert "session_id" in res1
    session_id = res1["session_id"]
    assert res1["target"] == "Sa"
    assert res1["correct"] is True

    # Verify session created in DB
    db_sess = get_session(session_id)
    assert db_sess is not None
    assert db_sess["raga"] == "Mayamalavagowla"

    # Step 2: Continue raga practice with session_id
    data2 = {
        "audio": (io.BytesIO(wav_bytes), "raga2.wav", "audio/wav"),
        "raga": "Mayamalavagowla",
        "exercise": "Sa Ri Ga Ma",
        "session_id": session_id,
        "sa": "220.0",
    }
    resp2 = client.post("/raga-practice", data=data2, content_type="multipart/form-data")
    assert resp2.status_code == 200
    res2 = resp2.get_json()
    assert res2["session_id"] == session_id


def test_multi_session_isolation(client):
    # Create two separate sessions
    resp_a = client.post("/start-session", json={"lesson": "lesson1", "swaras": ["Sa", "Ri"]})
    resp_b = client.post("/start-session", json={"lesson": "lesson2", "swaras": ["Ga", "Ma"]})
    id_a = resp_a.get_json()["session_id"]
    id_b = resp_b.get_json()["session_id"]

    assert id_a != id_b

    # Verify sessions have independent targets
    sess_a = get_session(id_a)
    sess_b = get_session(id_b)
    assert sess_a["swaras"] == ["Sa", "Ri"]
    assert sess_b["swaras"] == ["Ga", "Ma"]

    # Step only session A
    wav_bytes = generate_wav_bytes(freq=220.0, duration=2.0)
    data_a = {
        "audio": (io.BytesIO(wav_bytes), "a.wav", "audio/wav"),
        "session_id": id_a,
        "sa": "220.0",
    }
    client.post("/practice-step", data=data_a, content_type="multipart/form-data")

    # Verify session A advanced, but session B remained at index 0
    updated_a = get_session(id_a)
    updated_b = get_session(id_b)
    assert updated_a["step_index"] == 1
    assert updated_b["step_index"] == 0


def test_wal_concurrency():
    """Verify that multiple concurrent threads can write to SQLite simultaneously without lock errors."""
    errors = []

    def worker(worker_id):
        try:
            s_id = f"concur_{worker_id}_{uuid.uuid4().hex[:6]}"
            create_session({
                "session_id": s_id,
                "username": f"user_{worker_id}",
                "lesson": "lesson1",
                "swaras": ["Sa", "Ri"],
            })
            for i in range(5):
                update_session(s_id, step_index=i, attempts=[{"i": i}])
                time.sleep(0.01)
            get_session(s_id)
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    assert len(errors) == 0


def test_raga_practice_upper_sa_and_avarohana(client):
    # Test Arohana terminal note Sa' at 440 Hz (2x Sa=220 Hz)
    wav_upper_sa = generate_wav_bytes(freq=440.0, duration=2.0)
    data = {
        "audio": (io.BytesIO(wav_upper_sa), "upper_sa.wav", "audio/wav"),
        "raga": "Mohanam",
        "exercise": "Sa Ri Ga Pa Dha Sa'",
        "sa": "220.0",
    }
    # Create session at terminal Sa' (step_index 5)
    s_id = uuid.uuid4().hex
    create_session({
        "session_id": s_id,
        "username": "test_user",
        "raga": "Mohanam",
        "exercise": ["Sa", "Ri", "Ga", "Pa", "Dha", "Sa'"],
        "swaras": ["Sa", "Ri", "Ga", "Pa", "Dha", "Sa'"],
        "step_index": 5,
        "results": [{}, {}, {}, {}, {}],
        "attempts": [],
        "status": "active",
    })
    data["session_id"] = s_id
    resp = client.post("/raga-practice", data=data, content_type="multipart/form-data")
    assert resp.status_code == 200
    res = resp.get_json()
    assert res["target"] == "Sa'"
    assert res["target_label"] == "Sa'"
    assert res["detected"] == "Sa'"
    assert res["correct"] is True
    assert res["accepted"] is True
    assert res["finished"] is True

    # Test Avarohana initial note Sa' at 440 Hz
    data_avarohana = {
        "audio": (io.BytesIO(wav_upper_sa), "avarohana_sa.wav", "audio/wav"),
        "raga": "Mohanam",
        "exercise": "Sa' Dha Pa Ga Ri Sa",
        "sa": "220.0",
    }
    resp_av = client.post("/raga-practice", data=data_avarohana, content_type="multipart/form-data")
    assert resp_av.status_code == 200
    res_av = resp_av.get_json()
    assert res_av["target"] == "Sa'"
    assert res_av["target_label"] == "Sa'"
    assert res_av["detected"] == "Sa'"
    assert res_av["correct"] is True
    assert res_av["accepted"] is True

