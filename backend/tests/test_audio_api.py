import io
import wave
import base64
import pytest
import numpy as np
from audio_processing import load_audio_from_bytes, extract_audio_from_request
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


def test_load_audio_from_bytes_wav():
    raw_wav = generate_wav_bytes(freq=220.0, duration=1.0)
    audio, sr = load_audio_from_bytes(raw_wav, sr=22050)
    assert len(audio) > 0
    assert sr == 22050
    assert isinstance(audio, np.ndarray)


def test_load_audio_from_bytes_base64():
    raw_wav = generate_wav_bytes(freq=330.0, duration=1.0)
    b64 = base64.b64encode(raw_wav).decode("ascii")
    data_uri = f"data:audio/wav;base64,{b64}"
    audio, sr = load_audio_from_bytes(data_uri, sr=22050)
    assert len(audio) > 0
    assert sr == 22050


def test_load_audio_from_bytes_empty():
    with pytest.raises(ValueError):
        load_audio_from_bytes(b"")


def test_calibrate_sa_with_uploaded_file(client):
    # Pure A3 (220 Hz) tone
    wav_bytes = generate_wav_bytes(freq=220.0, duration=2.0)
    data = {
        "audio": (io.BytesIO(wav_bytes), "test_sa.wav", "audio/wav"),
        "duration": "2.0",
    }
    resp = client.post("/calibrate/sa", data=data, content_type="multipart/form-data")
    assert resp.status_code == 200
    res = resp.get_json()
    assert "sa_freq" in res
    assert abs(res["sa_freq"] - 220.0) < 10.0
    assert res.get("fallback") is False


def test_calibrate_sa_with_base64_json(client):
    wav_bytes = generate_wav_bytes(freq=220.0, duration=2.0)
    b64 = base64.b64encode(wav_bytes).decode("ascii")
    payload = {
        "audio_base64": b64,
        "duration": 2.0,
    }
    resp = client.post("/calibrate/sa", json=payload)
    assert resp.status_code == 200
    res = resp.get_json()
    assert "sa_freq" in res
    assert abs(res["sa_freq"] - 220.0) < 10.0


def test_calibrate_sa_save_and_get(client):
    payload = {
        "sa_freq": 220.0,
        "note_name": "A3",
        "stability": 0.95,
    }
    resp = client.post("/calibrate/sa/save", json=payload)
    assert resp.status_code == 200
    res = resp.get_json()
    assert res["sa_freq"] == 220.0
    assert res["note_name"] == "A3"

    get_resp = client.get("/calibrate/sa")
    assert get_resp.status_code == 200
    get_res = get_resp.get_json()
    assert get_res is not None
    assert get_res["sa_freq"] == 220.0


def test_practice_step_with_client_audio(client):
    # Start session first
    start_resp = client.post("/start-session", json={"lesson": "lesson1"})
    assert start_resp.status_code == 200

    # Send target Sa audio (220 Hz)
    wav_bytes = generate_wav_bytes(freq=220.0, duration=2.0)
    b64 = base64.b64encode(wav_bytes).decode("ascii")
    payload = {
        "audio_base64": b64,
        "duration": 2.0,
        "sa": 220.0,
        "retries": 0,
    }
    resp = client.post("/practice-step", json=payload)
    assert resp.status_code == 200
    res = resp.get_json()
    assert res["target"] == "Sa"
    assert res["feedback"] == "Correct"
    assert res["accepted"] is True
    assert res["confidence"] > 0.5


def test_raga_practice_with_client_audio(client):
    wav_bytes = generate_wav_bytes(freq=220.0, duration=2.0)
    b64 = base64.b64encode(wav_bytes).decode("ascii")
    payload = {
        "raga": "Mayamalavagowla",
        "audio_base64": b64,
        "sa": 220.0,
    }
    resp = client.post("/raga-practice", json=payload)
    assert resp.status_code == 200
    res = resp.get_json()
    assert res["target"] == "Sa"
    assert res["feedback"] == "Correct"


def test_realtime_with_client_audio(client):
    wav_bytes = generate_wav_bytes(freq=220.0, duration=2.0)
    b64 = base64.b64encode(wav_bytes).decode("ascii")
    payload = {
        "audio_base64": b64,
        "sa": 220.0,
    }
    resp = client.post("/realtime", json=payload)
    assert resp.status_code == 200
    res = resp.get_json()
    assert "target" in res
    assert "pitch" in res
    assert abs(res["pitch"] - 220.0) < 10.0
