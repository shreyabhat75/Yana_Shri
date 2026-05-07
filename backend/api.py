import os
import sys
import uuid
import base64
import json
import re
import threading
from datetime import datetime
from flask import Flask, jsonify, request
from flask_cors import CORS
from werkzeug.utils import secure_filename

os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

BACKEND_DIR = os.path.dirname(__file__)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from audio_processing import (
    extract_audio,
    load_audio,
    detect_pitch,
    smooth_pitch,
    save_pitch_plot,
)
from swara_detection import pitch_to_swaras
from evaluation import evaluate_performance
from realtime import detect_pitch as realtime_detect_pitch
from realtime import feedback_for_pitch
from realtime import record_audio
from utils import DATA_DIR, OUTPUT_DIR, SA_FREQ, LESSONS, ensure_dir
from utils import DATA_DIR, OUTPUT_DIR, SA_FREQ, LESSONS, ensure_dir


ALLOWED_VIDEO = {".mp4", ".mov", ".mkv", ".avi"}
ALLOWED_AUDIO = {".wav", ".mp3", ".m4a", ".flac", ".aac", ".ogg"}

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

chat_state = {
    "model": None,
    "index": None,
    "chunks": None,
    "ask": None,
    "fallback_chunks": None,
    "building": False,
    "ready": False,
    "error": None,
}
chat_lock = threading.Lock()
realtime_state = {"lesson": LESSONS["lesson1"], "index": 0}
session_state = {"current": None}

SESSIONS_PATH = os.path.join(OUTPUT_DIR, "sessions.json")
USERS_PATH = os.path.join(OUTPUT_DIR, "users.json")


def allowed_extension(filename):
    ext = os.path.splitext(filename)[1].lower()
    return ext in ALLOWED_VIDEO or ext in ALLOWED_AUDIO


def ensure_chat_state():
    if chat_state["ready"] or chat_state["building"]:
        return

    start_chat_build(force_rebuild=False)


def load_fallback_chunks():
    chunks_path = os.path.join(OUTPUT_DIR, "chatbot_chunks.json")
    pdf_path = os.path.join(DATA_DIR, "violin_book.pdf")

    try:
        from chatbot import load_chunks

        if os.path.isfile(chunks_path):
            return load_chunks(chunks_path)
    except Exception:
        pass

    try:
        from chatbot import load_pdf, split_text

        text = load_pdf(pdf_path)
        return split_text(text, chunk_size=200, overlap=40)
    except Exception:
        return []


def start_chat_build(force_rebuild=False):
    def build():
        with chat_lock:
            chat_state["building"] = True
            chat_state["error"] = None

        try:
            from chatbot import build_or_load_index, retrieve, generate_gemini_answer
            from sentence_transformers import SentenceTransformer

            pdf_path = os.path.join(DATA_DIR, "violin_book.pdf")
            model = SentenceTransformer("all-MiniLM-L6-v2")
            index, chunks = build_or_load_index(pdf_path, model, force_rebuild)

            with chat_lock:
                chat_state["model"] = model
                chat_state["index"] = index
                chat_state["chunks"] = chunks
                chat_state["ask"] = retrieve
                chat_state["generate"] = generate_gemini_answer
                chat_state["ready"] = True
        except Exception as exc:
            with chat_lock:
                chat_state["error"] = str(exc)
                chat_state["ready"] = False
                chat_state["fallback_chunks"] = load_fallback_chunks()
        finally:
            with chat_lock:
                chat_state["building"] = False

    thread = threading.Thread(target=build, daemon=True)
    thread.start()


def fallback_answer(question, chunks, k=3):
    if not chunks:
        return "Chatbot is building the index. Please try again shortly."

    words = [w.lower() for w in question.split() if w.strip()]
    if not words:
        return chunks[0]

    scored = []
    for chunk in chunks:
        text = chunk.lower()
        score = sum(1 for w in words if w in text)
        if score > 0:
            scored.append((score, chunk))

    if not scored:
        return chunks[0]

    scored.sort(key=lambda item: item[0], reverse=True)
    return "\n\n".join([item[1] for item in scored[:k]])


def sanitize_text(text):
    if not text:
        return ""

    text = re.sub(r"\x1b\[[0-9;]*[ -/]*[@-~]", "", text)
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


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


@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    if not allowed_extension(file.filename):
        return jsonify({"error": "Unsupported file type"}), 400

    ensure_dir(OUTPUT_DIR)

    filename = secure_filename(file.filename)
    ext = os.path.splitext(filename)[1].lower()
    upload_path = os.path.join(OUTPUT_DIR, f"upload_{uuid.uuid4().hex}{ext}")
    file.save(upload_path)

    if ext in ALLOWED_VIDEO:
        audio_path = os.path.join(OUTPUT_DIR, "uploaded_audio.wav")
        extract_audio(upload_path, audio_path)
    else:
        audio_path = upload_path

    y, sr = load_audio(audio_path)
    pitch = detect_pitch(y, sr)
    pitch = smooth_pitch(pitch)

    detected_swaras = pitch_to_swaras(pitch, sa_freq=SA_FREQ)
    expected_swaras = LESSONS["lesson1"]
    evaluation = evaluate_performance(detected_swaras, expected_swaras)

    plot_path = os.path.join(OUTPUT_DIR, "pitch_plot.png")
    save_pitch_plot(pitch, sr, SA_FREQ, plot_path)

    graph_data_url = None
    try:
        with open(plot_path, "rb") as image_file:
            encoded = base64.b64encode(image_file.read()).decode("utf-8")
            graph_data_url = f"data:image/png;base64,{encoded}"
    except OSError:
        graph_data_url = None

    pitch_values = [None if (p is None or (p != p)) else float(p) for p in pitch]
    if len(pitch_values) > 800:
        step = max(1, len(pitch_values) // 800)
        pitch_values = pitch_values[::step]

    swaras_sample = [s for s in detected_swaras if s is not None][:120]

    return jsonify(
        {
            "accuracy": round(evaluation["accuracy"], 2),
            "notes": swaras_sample,
            "graph": {
                "type": "pitch",
                "data": pitch_values,
            },
            "graph_image": graph_data_url,
            "alignment_cost": evaluation["alignment_cost"],
            "feedback": evaluation["feedback"],
        }
    )


@app.route("/realtime", methods=["GET"])
def realtime():
    lesson = realtime_state["lesson"]
    index = realtime_state["index"]
    target = lesson[index % len(lesson)]

    try:
        audio = record_audio()
        pitch = realtime_detect_pitch(audio)
        feedback = feedback_for_pitch(pitch, target)
    except Exception:
        return jsonify({"target": target, "feedback": "Backend offline", "pitch": None}), 500

    realtime_state["index"] = index + 1

    return jsonify({"target": target, "feedback": feedback, "pitch": pitch})


@app.route("/chat", methods=["POST", "OPTIONS"])
def chat():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"})

    payload = request.get_json(silent=True) or {}
    print("/chat payload:", payload)
    question = payload.get("message") or payload.get("question") or ""
    question = question.strip()
    if not question:
        return jsonify({"error": "Question is required"}), 400

    ensure_chat_state()
    try:
        if chat_state["ask"]:
            context_chunks = chat_state["ask"](
                question,
                chat_state["model"],
                chat_state["index"],
                chat_state["chunks"],
            )
            context = "\n\n".join(context_chunks)
            api_key = os.getenv("GEMINI_API_KEY", "").strip()
            if api_key:
                response = chat_state.get("generate")(question, context, api_key)
            else:
                response = None

            if not response:
                response = context
        else:
            response = fallback_answer(question, chat_state["fallback_chunks"])
    except Exception:
        response = fallback_answer(question, chat_state.get("fallback_chunks") or [])

    return jsonify({"response": sanitize_text(response)})


@app.route("/chat/status", methods=["GET"])
def chat_status():
    status = "ready" if chat_state["ready"] else "building" if chat_state["building"] else "idle"
    if chat_state["error"]:
        status = "error"

    return jsonify({
        "status": status,
        "error": chat_state["error"],
    })


@app.route("/chat/rebuild", methods=["POST"])
def chat_rebuild():
    if chat_state["building"]:
        return jsonify({"status": "building"})

    chat_state["ready"] = False
    start_chat_build(force_rebuild=True)
    return jsonify({"status": "building"})


@app.route("/start-session", methods=["POST"])
def start_session():
    payload = request.get_json(silent=True) or {}
    lesson_name = payload.get("lesson", "lesson1")
    lesson = LESSONS.get(lesson_name, LESSONS["lesson1"])
    session_id = uuid.uuid4().hex
    session_state["current"] = {
        "session_id": session_id,
        "start_time": datetime.utcnow().isoformat() + "Z",
        "lesson": lesson_name,
        "status": "active",
        "swaras": lesson,
        "results": [],
    }
    return jsonify(session_state["current"])


@app.route("/practice-step", methods=["POST"])
def practice_step():
    current = session_state.get("current")
    if not current:
        return jsonify({"error": "No active session"}), 400

    step_index = len(current["results"])
    if step_index >= len(current["swaras"]):
        return jsonify({"status": "completed", "message": "Lesson completed"})

    target = current["swaras"][step_index]

    try:
        audio = record_audio()
        pitch = realtime_detect_pitch(audio)
        feedback = feedback_for_pitch(pitch, target)
    except Exception:
        return jsonify({"error": "Audio capture failed"}), 500

    correct = feedback == "Correct"
    attempt = {
        "target": target,
        "feedback": feedback,
        "pitch": pitch,
        "correct": correct,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }

    if correct:
        current["results"].append(attempt)

    return jsonify(
        {
            "target": target,
            "feedback": feedback,
            "pitch": pitch,
            "correct": correct,
            "current_index": step_index,
            "total": len(current["swaras"]),
        }
    )


@app.route("/save-session", methods=["POST"])
def save_session():
    current = session_state.get("current")
    if not current:
        return jsonify({"error": "No active session"}), 400

    end_time = datetime.utcnow().isoformat() + "Z"
    duration = None
    try:
        start_dt = datetime.fromisoformat(current["start_time"].replace("Z", "+00:00"))
        end_dt = datetime.fromisoformat(end_time.replace("Z", "+00:00"))
        duration = int((end_dt - start_dt).total_seconds())
    except ValueError:
        duration = None

    accuracy = 0.0
    if current["results"]:
        accuracy = (
            sum(1 for r in current["results"] if r["correct"])
            / len(current["swaras"])
            * 100.0
        )

    session_record = {
        "session_id": current["session_id"],
        "start_time": current["start_time"],
        "end_time": end_time,
        "duration_seconds": duration,
        "lesson": current["lesson"],
        "accuracy": round(accuracy, 2),
        "status": "completed",
        "results": current["results"],
    }

    sessions = read_json(SESSIONS_PATH, [])
    sessions.append(session_record)
    write_json(SESSIONS_PATH, sessions)

    session_state["current"] = None
    return jsonify(session_record)


@app.route("/sessions", methods=["GET"])
def sessions():
    return jsonify(read_json(SESSIONS_PATH, []))


@app.route("/register", methods=["POST"])
def register():
    payload = request.get_json(silent=True) or {}
    print("/register payload:", payload)
    username = payload.get("username", "").strip()
    password = payload.get("password", "").strip()
    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    users = read_json(USERS_PATH, [])
    print("Users loaded:", users)
    if any(user["username"] == username for user in users):
        return jsonify({"error": "User already exists"}), 400

    users.append({"username": username, "password": password})
    write_json(USERS_PATH, users)
    return jsonify({"message": "Registered successfully"})


@app.route("/login", methods=["POST"])
def login():
    payload = request.get_json(silent=True) or {}
    print("/login payload:", payload)
    username = payload.get("username", "").strip()
    password = payload.get("password", "").strip()
    if not username or not password:
        return jsonify({"error": "Username and password required"}), 400

    users = read_json(USERS_PATH, [])
    print("Users loaded:", users)
    for user in users:
        if user["username"] == username and user["password"] == password:
            return jsonify({"message": "Login successful", "username": username})

    return jsonify({"error": "Invalid credentials"}), 401


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "running"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
chat_lock = threading.Lock()
