import io
import time
import wave
import pytest
import numpy as np
from api import app
from task_queue import enqueue_task, get_task, list_tasks


def generate_wav_bytes(freq=220.0, duration=1.0, sr=22050):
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


def test_enqueue_task_completion():
    def simple_work(x, y):
        time.sleep(0.05)
        return {"sum": x + y}

    task_id = enqueue_task("math", simple_work, 10, 25)
    assert task_id is not None

    # Poll for completion
    completed = False
    for _ in range(50):
        t = get_task(task_id)
        assert t is not None
        if t["status"] == "completed":
            completed = True
            assert t["result"] == {"sum": 35}
            assert t["progress"] == 100
            break
        time.sleep(0.02)

    assert completed is True


def test_enqueue_task_failure():
    def broken_work():
        raise RuntimeError("Something went wrong intentionally")

    task_id = enqueue_task("broken", broken_work)
    assert task_id is not None

    failed = False
    for _ in range(50):
        t = get_task(task_id)
        assert t is not None
        if t["status"] == "failed":
            failed = True
            assert "Something went wrong intentionally" in t["error"]
            break
        time.sleep(0.02)

    assert failed is True


def test_task_progress_tracking():
    def progress_work(progress_callback=None):
        if progress_callback:
            progress_callback(50)
        time.sleep(0.05)
        return "done"

    task_id = enqueue_task("progress_test", progress_work)
    completed = False
    for _ in range(50):
        t = get_task(task_id)
        if t["status"] == "completed":
            completed = True
            break
        time.sleep(0.02)

    assert completed is True


def test_task_api_endpoints(client):
    def dummy():
        return {"status": "ok"}

    task_id = enqueue_task("api_test", dummy)

    # GET /tasks/<task_id>
    resp = client.get(f"/tasks/{task_id}")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["task_id"] == task_id

    # GET /tasks/nonexistent -> 404
    resp_404 = client.get("/tasks/nonexistent_12345")
    assert resp_404.status_code == 404

    # GET /tasks
    list_resp = client.get("/tasks")
    assert list_resp.status_code == 200
    tasks = list_resp.get_json()
    assert isinstance(tasks, list)
    assert any(t["task_id"] == task_id for t in tasks)


def test_async_audio_upload_flow(client):
    """Test full asynchronous upload execution: 202 -> queued -> completed."""
    wav_bytes = generate_wav_bytes(freq=220.0, duration=1.0)
    data = {
        "file": (io.BytesIO(wav_bytes), "async_test.wav", "audio/wav"),
        "sa": "220.0",
    }
    resp = client.post("/upload?async=true", data=data, content_type="multipart/form-data")
    assert resp.status_code == 202
    resp_data = resp.get_json()
    assert resp_data["status"] == "queued"
    assert "task_id" in resp_data
    task_id = resp_data["task_id"]

    # Poll status endpoint until completed
    completed = False
    for _ in range(100):
        poll_resp = client.get(f"/tasks/{task_id}")
        assert poll_resp.status_code == 200
        poll_data = poll_resp.get_json()
        if poll_data["status"] == "completed":
            completed = True
            res = poll_data["result"]
            assert "notes" in res
            assert "graph" in res
            assert "summary" in res
            break
        assert poll_data["status"] in ("pending", "processing")
        time.sleep(0.25)

    assert completed is True


def test_sync_audio_upload_backward_compatibility(client):
    """Ensure synchronous uploads continue to work without async parameter."""
    wav_bytes = generate_wav_bytes(freq=220.0, duration=1.0)
    data = {
        "file": (io.BytesIO(wav_bytes), "sync_test.wav", "audio/wav"),
        "sa": "220.0",
    }
    resp = client.post("/upload", data=data, content_type="multipart/form-data")
    assert resp.status_code == 200
    res = resp.get_json()
    assert "notes" in res
    assert "graph" in res
    assert "summary" in res
