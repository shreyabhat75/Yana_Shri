import os
import sys
import uuid
import base64
import json
import re
import threading
import zipfile
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, jsonify, request, Response
from flask_cors import CORS
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import jwt

try:
    from google.oauth2 import id_token
    from google.auth.transport import requests as google_requests
    GOOGLE_AUTH_AVAILABLE = True
except ImportError:
    GOOGLE_AUTH_AVAILABLE = False

os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

BACKEND_DIR = os.path.dirname(__file__)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from env import load_env

load_env()

from audio_processing import (
    extract_audio,
    load_audio,
    detect_pitch,
    smooth_pitch,
    save_pitch_plot,
    summarize_swaras,
    energy_per_frame,
)
from swara_detection import pitch_to_swaras, freq_to_swara, noise_gate, estimate_tonic, smooth_labels
from swara_detection import detect_sa
from evaluation import evaluate_performance
from realtime import detect_pitch as realtime_detect_pitch
from realtime import feedback_for_pitch
from realtime import guidance_for_feedback
from realtime import record_audio
from realtime import generate_reference_tone
from realtime import SAMPLERATE
from utils import (
    DATA_DIR,
    OUTPUT_DIR,
    SA_FREQ,
    LESSONS,
    RAG_BOOKS,
    SWARA_VARIANT_RATIOS,
    ensure_dir,
    EXTRACTED_LESSONS_DIR,
)
from ragas import load_ragas
import courses as courses_module
from database import init_db, get_user, get_user_by_email, create_user, get_or_create_google_user, list_users, save_session, list_sessions
from database import get_progress, update_video_completion, record_quiz_attempt, mark_quiz_passed, record_practice_completion, set_achievements
from database import save_calibration, latest_calibration
from flask import send_from_directory


ALLOWED_VIDEO = {".mp4", ".mov", ".mkv", ".avi"}
ALLOWED_AUDIO = {".wav", ".mp3", ".m4a", ".flac", ".aac", ".ogg"}

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

init_db()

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
lesson_registry = {}

SESSIONS_PATH = os.path.join(OUTPUT_DIR, "sessions.json")
USERS_PATH = os.path.join(OUTPUT_DIR, "users.json")
CALIBRATIONS_PATH = os.path.join(OUTPUT_DIR, "calibrations.json")

JWT_SECRET = os.getenv("JWT_SECRET", "yana-shri-dev-secret-change-in-prod")
JWT_ALGO = "HS256"
JWT_EXPIRY_HOURS = 24
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")


def make_token(username):
    user = get_user(username)
    payload = {
        "username": username,
        "email": user.get("email") if user else None,
        "name": user.get("name") if user else None,
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)


def decode_token(token):
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
        if not token:
            token = request.args.get("token")
        if not token:
            return jsonify({"error": "Authentication required"}), 401
        decoded = decode_token(token)
        if not decoded:
            return jsonify({"error": "Invalid or expired token"}), 401
        request.current_user = decoded.get("username", "")
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    @token_required
    def decorated(*args, **kwargs):
        if not request.current_user:
            return jsonify({"error": "Authentication required"}), 401
        user = get_user(request.current_user)
        if user and user.get("role") == "admin":
            return f(*args, **kwargs)
        return jsonify({"error": "Admin access required"}), 403
    return decorated


def allowed_extension(filename):
    ext = os.path.splitext(filename)[1].lower()
    return ext in ALLOWED_VIDEO or ext in ALLOWED_AUDIO


def _resolve_sa(raw_value):
    """Resolve a tonic override, clamping to a sane range; fallback to SA_FREQ."""
    if raw_value is None or raw_value == "":
        return SA_FREQ
    try:
        value = float(raw_value)
    except (TypeError, ValueError):
        return SA_FREQ
    if not (60.0 <= value <= 1500.0):
        return SA_FREQ
    return value


def ensure_chat_state():
    if chat_state["ready"] or chat_state["building"]:
        return

    start_chat_build(force_rebuild=False)


def load_fallback_chunks():
    chunks_path = os.path.join(OUTPUT_DIR, "chatbot_chunks.json")

    try:
        from chatbot import load_chunks

        if os.path.isfile(chunks_path):
            return load_chunks(chunks_path)
    except Exception:
        pass

    try:
        from chatbot import build_chunks_for_book

        for path in RAG_BOOKS:
            if os.path.isfile(path):
                return build_chunks_for_book(path)
    except Exception:
        return []

    return []


def start_chat_build(force_rebuild=False):
    def build():
        with chat_lock:
            chat_state["building"] = True
            chat_state["error"] = None

        try:
            from chatbot import (
                build_or_load_index,
                retrieve,
                generate_gemini_answer,
                summarize_sources,
            )
            from sentence_transformers import SentenceTransformer

            pdf_paths = RAG_BOOKS or [os.path.join(DATA_DIR, "carnatic_book1.pdf")]
            model = SentenceTransformer("all-MiniLM-L6-v2")
            index, chunks = build_or_load_index(pdf_paths, model, force_rebuild)

            with chat_lock:
                chat_state["model"] = model
                chat_state["index"] = index
                chat_state["chunks"] = chunks
                chat_state["ask"] = retrieve
                chat_state["generate"] = generate_gemini_answer
                chat_state["summarize"] = summarize_sources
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

    if isinstance(chunks[0], dict):
        text_chunks = [chunk.get("text", "") for chunk in chunks]
    else:
        text_chunks = list(chunks)

    words = [w.lower() for w in question.split() if w.strip()]
    if not words:
        return text_chunks[0]

    scored = []
    for index, text in enumerate(text_chunks):
        lower = text.lower()
        score = sum(1 for w in words if w in lower)
        if score > 0:
            scored.append((score, index, text))

    if not scored:
        return text_chunks[0]

    scored.sort(key=lambda item: item[0], reverse=True)
    return "\n\n".join([item[2] for item in scored[:k]])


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


def detect_swaras_from_file(file_path, allowed_swaras=None, sa_freq=None):
    y, sr = load_audio(file_path)
    pitch = detect_pitch(y, sr)
    pitch = smooth_pitch(pitch)
    
    # Apply noise gate to filter out silence/background
    energy = energy_per_frame(y)
    pitch = noise_gate(pitch, energy, threshold=0.01)

    # When no tonic was provided, estimate it from the recording itself
    # instead of silently assuming the default Sa.
    sa_source = "given"
    used_sa = sa_freq
    if not used_sa:
        estimated = estimate_tonic(pitch)
        if estimated:
            used_sa = estimated
            sa_source = "estimated"
        else:
            used_sa = SA_FREQ
            sa_source = "default"

    detected = pitch_to_swaras(pitch, sa_freq=used_sa, allowed_swaras=allowed_swaras)
    # Short window: preserve genuine held notes; long windows create label
    # ties that fragment stable plateaus into 1-frame runs.
    detected = smooth_labels(detected, window=5)
    voiced = sum(1 for x in detected if x)
    # Scale the note-run filter with clip length so slow takes condense to
    # real note counts while fast passages keep every note.
    min_run = max(5, min(voiced // 50, 15))
    summarized = summarize_swaras(detected, min_run=min_run)
    return {
        "pitch": pitch,
        "swaras": detected,
        "summary": summarized,
        "sr": sr,
        "sa_freq": used_sa,
        "sa_source": sa_source,
    }


def compute_adaptive_feedback(results):
    stats = {swara: {"attempts": 0, "correct": 0, "mistakes": 0} for swara in LESSONS["lesson2"]}
    instability = []
    for attempt in results:
        swara = attempt.get("target")
        if not swara:
            continue
        stats.setdefault(swara, {"attempts": 0, "correct": 0, "mistakes": 0})
        stats[swara]["attempts"] += 1
        if attempt.get("correct"):
            stats[swara]["correct"] += 1
        else:
            stats[swara]["mistakes"] += 1
        if attempt.get("stability_score") is not None:
            instability.append(attempt.get("stability_score"))

    weaknesses = sorted(
        (
            {
                "swara": swara,
                "accuracy": (data["correct"] / data["attempts"] * 100.0)
                if data["attempts"]
                else 0.0,
                "attempts": data["attempts"],
                "mistakes": data["mistakes"],
            }
            for swara, data in stats.items()
            if data["attempts"]
        ),
        key=lambda item: item["accuracy"],
    )

    weak_swaras = [item for item in weaknesses if item["accuracy"] < 70][:3]
    overall_stability = None
    if instability:
        overall_stability = round(sum(instability) / len(instability), 3)

    recommendations = []
    for item in weak_swaras:
        recommendations.append(
            f"Practice sustained {item['swara']} with slow bowing."
        )
    if overall_stability is not None and overall_stability < 0.7:
        recommendations.append("Focus on steady bow pressure for smoother pitch.")
    if not recommendations:
        recommendations.append("Great session! Keep building speed gradually.")

    return {
        "weak_swaras": weak_swaras,
        "recommendations": recommendations,
        "stability": overall_stability,
    }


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
        try:
            extract_audio(upload_path, audio_path)
        except Exception as exc:
            app.logger.warning("extract_audio failed for %s: %s", filename, exc)
            return jsonify({"error": "Could not read that file. Please upload a valid video or audio file (MP4, MOV, WAV, MP3)."}), 400
        if not os.path.isfile(audio_path) or os.path.getsize(audio_path) == 0:
            return jsonify({"error": "No audio track found in the uploaded file."}), 400
    else:
        audio_path = upload_path

    raga = (request.form.get("raga") or "").strip()
    sa_input = (request.form.get("sa") or "").strip()
    # Empty Sa -> let the detector auto-estimate the tonic from the recording.
    sa_freq = _resolve_sa(sa_input) if sa_input else None

    allowed_swaras = None
    expected_swaras = None
    if raga:
        ragas_data = load_ragas()
        raga_info = ragas_data.get(raga)
        if raga_info:
            allowed_swaras = raga_info.get("swaras")
            arohana = raga_info.get("arohana", "")
            if arohana:
                expected_swaras = arohana.split()

    try:
        detection = detect_swaras_from_file(audio_path, allowed_swaras=allowed_swaras, sa_freq=sa_freq)
    except Exception as exc:
        app.logger.warning("detect_swaras_from_file failed: %s", exc)
        return jsonify({"error": "Pitch analysis failed on this file. Try a shorter clip with clear violin audio."}), 400
    detected_swaras = detection["swaras"]
    evaluation = (
        evaluate_performance(detected_swaras, expected_swaras)
        if expected_swaras
        else None
    )
    sa_used = detection.get("sa_freq") or sa_freq or SA_FREQ
    sa_source = detection.get("sa_source", "given")

    plot_path = os.path.join(OUTPUT_DIR, "pitch_plot.png")
    save_pitch_plot(detection["pitch"], detection["sr"], sa_used, plot_path)

    graph_data_url = None
    try:
        with open(plot_path, "rb") as image_file:
            encoded = base64.b64encode(image_file.read()).decode("utf-8")
            graph_data_url = f"data:image/png;base64,{encoded}"
    except OSError:
        graph_data_url = None

    pitch_values = [
        None if (p is None or (p != p)) else float(p) for p in detection["pitch"]
    ]
    if len(pitch_values) > 800:
        step = max(1, len(pitch_values) // 800)
        pitch_values = pitch_values[::step]

    swaras_sample = [s for s in detected_swaras if s is not None][:120]

    out_of_bounds = []
    if allowed_swaras:
        counter = {}
        for s in detected_swaras:
            if s and s not in allowed_swaras:
                counter[s] = counter.get(s, 0) + 1
        out_of_bounds = sorted(counter.items(), key=lambda item: item[1], reverse=True)

    if evaluation:
        feedback_text = evaluation["feedback"]
        if detection["summary"]:
            feedback_text = (
                f"{feedback_text} ({len(detection['summary'])} notes detected: "
                f"{' '.join(detection['summary'])})"
            )
    else:
        note_seq = " ".join(detection["summary"]) or "none"
        src_note = {
            "estimated": "auto-detected",
            "given": "as entered",
            "default": "system default",
        }.get(sa_source, sa_source)
        feedback_text = (
            f"Detected {len(detection['summary'])} notes: {note_seq}. "
            f"Sa = {round(sa_used)} Hz ({src_note}). "
            "Select a raga to score accuracy and get detailed feedback."
        )

    return jsonify(
        {
            "accuracy": round(evaluation["accuracy"], 2) if evaluation else None,
            "notes": swaras_sample,
            "graph": {
                "type": "pitch",
                "data": pitch_values,
            },
            "graph_image": graph_data_url,
            "alignment_cost": evaluation["alignment_cost"] if evaluation else None,
            "feedback": feedback_text,
            "summary": detection["summary"],
            "raga": raga or None,
            "out_of_bounds": out_of_bounds,
            "sa_freq": sa_used,
            "sa_source": sa_source,
            "expected_swaras": expected_swaras,
        }
    )


@app.route("/realtime", methods=["GET"])
def realtime():
    lesson = realtime_state["lesson"]
    index = realtime_state["index"]
    target = lesson[index % len(lesson)]

    sa_freq = _resolve_sa(request.args.get("sa"))

    try:
        audio = record_audio()
        pitch = realtime_detect_pitch(audio)
        feedback = feedback_for_pitch(pitch, target, sa_freq=sa_freq)
    except Exception:
        return jsonify({"target": target, "feedback": "Backend offline", "pitch": None}), 500

    realtime_state["index"] = index + 1

    return jsonify({"target": target, "feedback": feedback, "pitch": pitch, "sa": sa_freq})


@app.route("/calibrate/sa", methods=["POST"])
def calibrate_sa():
    """Record a short audio clip and detect the tonic (Sa)."""
    payload = request.get_json(silent=True) or {}
    try:
        duration = float(payload.get("duration", 3.0))
    except (TypeError, ValueError):
        duration = 3.0
    duration = max(1.0, min(6.0, duration))

    try:
        audio = record_audio(duration=duration)
    except Exception as exc:
        return jsonify({"error": f"Audio capture failed: {exc}"}), 500

    result = detect_sa(audio, SAMPLERATE)
    result["duration"] = duration
    result["default_sa"] = SA_FREQ
    return jsonify(result)


@app.route("/calibrate/sa/save", methods=["POST"])
def save_calibration():
    """Persist a confirmed Sa calibration to calibrations.json (latest-wins)."""
    payload = request.get_json(silent=True) or {}
    try:
        sa_freq = float(payload.get("sa_freq"))
    except (TypeError, ValueError):
        return jsonify({"error": "sa_freq is required"}), 400

    sa_freq = _resolve_sa(sa_freq)

    record = {
        "sa_freq": sa_freq,
        "note_name": payload.get("note_name"),
        "stability": payload.get("stability"),
        "saved_at": datetime.utcnow().isoformat() + "Z",
    }

    save_calibration(record)
    return jsonify(record)


@app.route("/calibrate/sa", methods=["GET"])
def get_latest_calibration():
    return jsonify(latest_calibration())


def extract_relevant_sentences(question, text_chunks, max_sentences=10):
    combined = " ".join(text_chunks)
    sentences = re.split(r"(?<=[.!?])\s+", combined)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
    if not sentences:
        return "\n".join(text_chunks[:3])
    question_words = set(w.lower() for w in question.split() if len(w) > 2)
    scored = []
    for s in sentences:
        lower = s.lower()
        overlap = sum(1 for w in question_words if w in lower)
        scored.append((overlap, len(s), s))
    scored.sort(key=lambda x: (-x[0], -x[1]))
    selected = [s for _, _, s in scored[:max_sentences]]
    if not selected:
        selected = [sentences[0]]
    return "\n".join(selected)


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
    sources = []
    context_preview = None
    used_gemini = False
    no_context = False
    try:
        if chat_state["ask"]:
            retrieved = chat_state["ask"](
                question,
                chat_state["model"],
                chat_state["index"],
                chat_state["chunks"],
            )
            text_chunks = [chunk.get("text", "") if isinstance(chunk, dict) else chunk for chunk in retrieved]
            context = "\n\n".join(text_chunks)
            context_preview = extract_relevant_sentences(question, text_chunks)
            summarize = chat_state.get("summarize")
            if summarize:
                sources = summarize(retrieved)
            api_key = os.getenv("GEMINI_API_KEY", "").strip()
            if api_key:
                response = chat_state.get("generate")(question, context, api_key)
                if response:
                    used_gemini = True
            else:
                response = None

            if not response:
                if context_preview:
                    response = (
                        "Based on the available materials:\n\n"
                        f"{context_preview}\n\n"
                    )
                    if not used_gemini:
                        response += (
                            "---\n"
                            "Responses will be more detailed and accurate once a Gemini API key is configured."
                        )
                else:
                    no_context = True
                    response = "I could not find information about that in the available materials."
        else:
            fallback = fallback_answer(question, chat_state["fallback_chunks"])
            response = fallback if fallback else "The knowledge index is still being built. Please try again shortly."
            no_context = True
    except Exception as exc:
        print(f"/chat error: {exc}")
        fallback = fallback_answer(question, chat_state.get("fallback_chunks") or [])
        response = fallback if fallback else "Sorry, something went wrong. Please try again."
        no_context = True

    return jsonify(
        {
            "response": sanitize_text(response),
            "context_preview": sanitize_text(context_preview) if context_preview else None,
            "sources": sources,
            "used_gemini": used_gemini,
            "no_context": no_context,
        }
    )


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
    custom_swaras = payload.get("swaras")

    lesson = None
    if isinstance(custom_swaras, list) and custom_swaras:
        lesson = [str(s).strip() for s in custom_swaras if str(s).strip()]
    if not lesson:
        lesson = LESSONS.get(lesson_name)
    lesson_meta = None
    if not lesson:
        lesson_meta = lesson_registry.get(lesson_name)
        if lesson_meta:
            lesson = lesson_meta.get("swaras")
    if not lesson:
        lesson = LESSONS["lesson1"]
    session_id = uuid.uuid4().hex
    session_state["current"] = {
        "session_id": session_id,
        "start_time": datetime.utcnow().isoformat() + "Z",
        "lesson": lesson_name,
        "status": "active",
        "swaras": lesson,
        "lesson_meta": lesson_meta,
        "results": [],
    }
    return jsonify(session_state["current"])


@app.route("/practice-step", methods=["POST"])
def practice_step():
    current = session_state.get("current")
    if not current:
        return jsonify({"error": "No active session"}), 400

    payload = request.get_json(silent=True) or {}
    retries = payload.get("retries")
    if retries is None:
        retries = 0

    duration = payload.get("duration")
    if duration is None:
        duration = 2.0

    sa_freq = _resolve_sa(payload.get("sa"))

    step_index = len(current["results"])
    if step_index >= len(current["swaras"]):
        return jsonify({
            "status": "completed",
            "message": "Lesson completed",
            "finished": True,
            "next_index": step_index,
            "next_target": None,
            "total": len(current["swaras"]),
        })

    target = current["swaras"][step_index]

    try:
        audio = record_audio(duration=duration)
        pitch, stability_score = realtime_detect_pitch(audio)
        feedback, confidence = feedback_for_pitch(pitch, target, sa_freq=sa_freq)
    except Exception:
        return jsonify({"error": "Audio capture failed"}), 500

    guidance = guidance_for_feedback(feedback, pitch, target, sa_freq, stability_score, confidence)

    correct = feedback == "Correct"
    attempt = {
        "target": target,
        "feedback": feedback,
        "pitch": pitch,
        "correct": correct,
        "guidance": guidance,
        "confidence": round(confidence, 3),
        "stability_score": round(stability_score, 3) if stability_score is not None else None,
        "retry_count": retries,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }

    confidence_threshold = 0.40
    # The confidence gate is intentionally lenient so a beginner can advance
    # even if their pitch is a bit off. Two adjustments make the gate fair:
    #   1. If the algorithm identified the *correct swara* (detected == target)
    #      but the user is slightly sharp/flat, we still accept it with a
    #      much lower threshold. This lets Pa/Dha/Ni (which are harder to nail)
    #      advance normally.
    #   2. After 2 retries on the same swara, relax the threshold further so
    #      the user is never permanently stuck.
    confidence_threshold_adjusted = confidence_threshold
    if correct:
        confidence_threshold_adjusted = max(0.25, confidence_threshold - 0.15)
    if retries and retries >= 2:
        confidence_threshold_adjusted = max(0.15, confidence_threshold_adjusted - 0.1)
    # If the detected swara matches the target, accept even with lower confidence
    # (the user played the right note, just slightly out of tune)
    if correct:
        accepted = confidence >= confidence_threshold_adjusted
    else:
        accepted = False

    # Always record the attempt so the user gets feedback, but only count it
    # toward lesson progress when both the swara matches AND the pitch is
    # within tolerance. Without this gate, the client never advances past a
    # borderline-correct high swara (Pa/Dha/Ni are harder to nail cleanly).
    if accepted:
        current["results"].append(attempt)
    current.setdefault("attempts", []).append(attempt)

    advance = accepted
    next_step_index = step_index + (1 if advance else 0)
    next_target = (
        current["swaras"][next_step_index]
        if advance and next_step_index < len(current["swaras"])
        else None
    )
    finished = advance and next_step_index >= len(current["swaras"])

    return jsonify(
        {
            "target": target,
            "feedback": feedback,
            "pitch": pitch,
            "correct": correct,
            "accepted": accepted,
            "guidance": guidance,
            "confidence": round(confidence, 3),
            "stability_score": round(stability_score, 3) if stability_score is not None else None,
            "retry_count": retries,
            "threshold": round(confidence_threshold, 2),
            "threshold_used": round(confidence_threshold_adjusted, 2),
            "current_index": step_index,
            "next_index": next_step_index,
            "next_target": next_target,
            "finished": finished,
            "total": len(current["swaras"]),
            "duration": duration,
            "sa": sa_freq,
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

    adaptive = compute_adaptive_feedback(current["results"])
    session_record["adaptive"] = adaptive

    save_session(session_record)

    session_state["current"] = None
    return jsonify(session_record)


@app.route("/sessions", methods=["GET"])
def sessions():
    return jsonify(list_sessions())


@app.route("/register", methods=["POST"])
def register():
    payload = request.get_json(silent=True) or {}
    username = payload.get("username", "").strip()
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password", "").strip()
    name = (payload.get("name") or "").strip()

    if not username:
        username = email.split("@")[0].replace(".", "_") if email else ""
    if not username or not password:
        return jsonify({"error": "Username/email and password required"}), 400
    if len(password) < 4:
        return jsonify({"error": "Password must be at least 4 characters"}), 400

    if get_user(username):
        return jsonify({"error": "Username already exists"}), 400
    if email and get_user_by_email(email):
        return jsonify({"error": "Email already registered"}), 400

    ok = create_user(username, generate_password_hash(password), email=email or None, name=name or None, auth_provider="email")
    if not ok:
        return jsonify({"error": "Registration failed"}), 400

    token = make_token(username)
    return jsonify({"message": "Registered successfully", "token": token, "username": username, "email": email, "name": name or username})


@app.route("/login", methods=["POST"])
def login():
    payload = request.get_json(silent=True) or {}
    login_id = (payload.get("login") or payload.get("email") or payload.get("username") or "").strip()
    password = payload.get("password", "").strip()
    if not login_id or not password:
        return jsonify({"error": "Email/username and password required"}), 400

    user = get_user(login_id)
    if not user:
        user = get_user_by_email(login_id)
    if not user:
        return jsonify({"error": "Invalid credentials"}), 401

    stored = user.get("password_hash") or ""
    if not stored:
        return jsonify({"error": "Invalid credentials"}), 401

    if check_password_hash(stored, password):
        token = make_token(user["username"])
        return jsonify({
            "message": "Login successful",
            "username": user["username"],
            "email": user.get("email"),
            "name": user.get("name") or user["username"],
            "avatar_url": user.get("avatar_url"),
            "token": token,
        })

    return jsonify({"error": "Invalid credentials"}), 401


@app.route("/auth/google", methods=["POST"])
def auth_google():
    if not GOOGLE_CLIENT_ID:
        return jsonify({"error": "Google sign-in is not configured"}), 501
    if not GOOGLE_AUTH_AVAILABLE:
        return jsonify({"error": "Google auth library not installed. Run: pip install google-auth"}), 501

    payload = request.get_json(silent=True) or {}
    credential = payload.get("credential", "")
    if not credential:
        return jsonify({"error": "Credential required"}), 400

    try:
        req = google_requests.Request()
        info = id_token.verify_oauth2_token(credential, req, GOOGLE_CLIENT_ID)
    except ValueError as e:
        return jsonify({"error": f"Invalid token: {e}"}), 401

    google_id = info.get("sub")
    email = (info.get("email") or "").lower().strip()
    name = info.get("name", "")
    avatar = info.get("picture", "")

    if not email:
        return jsonify({"error": "Email not provided by Google"}), 400

    user = get_or_create_google_user(google_id, email, name, avatar)
    if not user:
        return jsonify({"error": "Failed to create user"}), 500

    token = make_token(user["username"])
    return jsonify({
        "message": "Google sign-in successful",
        "token": token,
        "username": user["username"],
        "email": user.get("email"),
        "name": user.get("name") or user["username"],
        "avatar_url": user.get("avatar_url"),
    })


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "running"})


@app.route("/reference-tone", methods=["GET"])
def reference_tone():
    swara = request.args.get("swara", "Sa")
    sa_freq = float(request.args.get("sa", 220))
    duration = float(request.args.get("duration", 2.0))

    audio_data = generate_reference_tone(swara, sa_freq, duration)
    if audio_data is None:
        return jsonify({"error": f"Unknown swara: {swara}"}), 400

    return Response(audio_data, mimetype="audio/wav")


@app.route("/lessons/upload", methods=["POST"])
def upload_lesson():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    if not allowed_extension(file.filename):
        return jsonify({"error": "Unsupported file type"}), 400

    lesson_name = request.form.get("lesson_name") or f"custom_{uuid.uuid4().hex[:6]}"
    raga = request.form.get("raga") or "unknown"
    sa_input = (request.form.get("sa") or "").strip()

    ensure_dir(EXTRACTED_LESSONS_DIR)
    filename = secure_filename(file.filename)
    ext = os.path.splitext(filename)[1].lower()
    upload_path = os.path.join(EXTRACTED_LESSONS_DIR, f"{lesson_name}{ext}")
    file.save(upload_path)

    if ext in ALLOWED_VIDEO:
        audio_path = os.path.join(EXTRACTED_LESSONS_DIR, f"{lesson_name}.wav")
        extract_audio(upload_path, audio_path)
    else:
        audio_path = upload_path

    # Auto-estimate the tonic when not provided
    detection = detect_swaras_from_file(audio_path, sa_freq=_resolve_sa(sa_input) if sa_input else None)
    swara_summary = detection["summary"] or []

    meta = {
        "lesson_name": lesson_name,
        "raga": raga,
        "swaras": swara_summary,
        "source": filename,
        "created_at": datetime.utcnow().isoformat() + "Z",
        "sa_freq": detection.get("sa_freq"),
        "sa_source": detection.get("sa_source"),
    }

    lesson_registry[lesson_name] = meta

    meta_path = os.path.join(EXTRACTED_LESSONS_DIR, f"{lesson_name}.json")
    write_json(meta_path, meta)

    return jsonify(meta)


@app.route("/lessons", methods=["GET"])
def list_lessons():
    ensure_dir(EXTRACTED_LESSONS_DIR)
    lessons = []
    for name in os.listdir(EXTRACTED_LESSONS_DIR):
        if name.endswith(".json"):
            path = os.path.join(EXTRACTED_LESSONS_DIR, name)
            data = read_json(path, None)
            if data:
                lessons.append(data)
                lesson_registry[data.get("lesson_name")] = data
    return jsonify(lessons)


@app.route("/ragas", methods=["GET"])
def ragas():
    ragas_data = load_ragas()
    return jsonify(ragas_data)


@app.route("/raga-practice", methods=["POST"])
def raga_practice():
    payload = request.get_json(silent=True) or {}
    raga = payload.get("raga")
    if not raga:
        return jsonify({"error": "Raga is required"}), 400

    ragas_data = load_ragas()
    raga_info = ragas_data.get(raga)
    if not raga_info:
        return jsonify({"error": "Unknown raga"}), 400

    exercise = payload.get("exercise") or raga_info.get("swaras", [])
    if not exercise:
        return jsonify({"error": "No exercise provided"}), 400

    sa_freq = _resolve_sa(payload.get("sa"))

    # Use session state for sequential practice
    session_id = payload.get("session_id")
    if not session_id:
        # Start new session
        session_id = uuid.uuid4().hex
        session_state["current"] = {
            "session_id": session_id,
            "start_time": datetime.utcnow().isoformat() + "Z",
            "raga": raga,
            "exercise": exercise,
            "index": 0,
            "results": [],
        }
    else:
        # Resume existing session
        current = session_state.get("current")
        if not current or current.get("session_id") != session_id:
            return jsonify({"error": "Invalid or expired session"}), 400
        if current.get("raga") != raga:
            return jsonify({"error": "Session is for a different raga"}), 400

    current = session_state["current"]
    step_index = current["index"]

    if step_index >= len(exercise):
        return jsonify({
            "status": "completed",
            "message": "Raga practice completed",
            "finished": True,
            "total": len(exercise),
            "session_id": session_id,
        })

    target = exercise[step_index]

    # Raga-specific swarasthana (e.g. Malahari uses Ri1, not the default Ri2)
    variants = raga_info.get("variants") or []
    target_label = variants[step_index] if step_index < len(variants) else target
    expected_ratio = SWARA_VARIANT_RATIOS.get(target_label)

    try:
        audio = record_audio()
        pitch, stability_score = realtime_detect_pitch(audio)
    except Exception:
        return jsonify({"error": "Audio capture failed"}), 500

    detected = freq_to_swara(pitch, sa_freq=sa_freq)
    feedback, confidence = feedback_for_pitch(
        pitch, target, sa_freq=sa_freq, expected_ratio=expected_ratio
    )
    if detected and detected not in raga_info.get("swaras", []):
        feedback = f"{detected} is not part of {raga}"

    correct = feedback == "Correct"
    guidance = guidance_for_feedback(
        feedback, pitch, target, sa_freq, stability_score, confidence,
        expected_ratio=expected_ratio,
    )

    attempt = {
        "target": target,
        "detected": detected,
        "feedback": feedback,
        "pitch": pitch,
        "correct": correct,
        "guidance": guidance,
        "confidence": round(confidence, 3),
        "stability_score": round(stability_score, 3) if stability_score is not None else None,
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }

    # More lenient acceptance for raga practice - use same logic as practice-step
    confidence_threshold = 0.35
    confidence_threshold_adjusted = max(0.20, confidence_threshold - 0.15) if correct else confidence_threshold
    # After 2+ retries on same swara, relax further
    retries = sum(1 for a in current.get("attempts", []) if a.get("target") == target)
    if retries >= 2:
        confidence_threshold_adjusted = max(0.10, confidence_threshold_adjusted - 0.1)
    accepted = correct and confidence >= confidence_threshold_adjusted

    if accepted:
        current["results"].append(attempt)
    current.setdefault("attempts", []).append(attempt)

    advance = accepted
    next_step_index = step_index + (1 if advance else 0)
    next_target = exercise[next_step_index] if advance and next_step_index < len(exercise) else None
    finished = advance and next_step_index >= len(exercise)

    current["index"] = next_step_index

    return jsonify({
        "session_id": session_id,
        "target": target,
        "target_label": target_label,
        "detected": detected,
        "feedback": feedback,
        "pitch": pitch,
        "correct": correct,
        "accepted": accepted,
        "guidance": guidance,
        "confidence": round(confidence, 3),
        "stability_score": round(stability_score, 3) if stability_score is not None else None,
        "threshold_used": round(confidence_threshold_adjusted, 2),
        "current_index": step_index,
        "next_index": next_step_index,
        "next_target": next_target,
        "finished": finished,
        "total": len(exercise),
        "sa": sa_freq,
    })


# =========================================================================
# Course module: structured video + quiz + practice learning
# =========================================================================

ALLOWED_VIDEO_EXT = {".mp4", ".mov", ".webm", ".m4v"}


def _resolve_username(payload):
    raw = (payload.get("username") if isinstance(payload, dict) else None) or ""
    raw = raw.strip()
    if not raw:
        raw = (request.args.get("username") or "").strip()
    if not raw:
        try:
            user_json = request.headers.get("X-User") or ""
            if user_json:
                parsed = json.loads(user_json)
                raw = (parsed.get("username") or "").strip()
        except (ValueError, TypeError):
            raw = ""
    if not raw:
        raw = (request.cookies.get("yana_user") or "").strip()
    if not raw:
        try:
            from flask import session as flask_session
            raw = (flask_session.get("username") or "").strip()
        except Exception:
            raw = ""
    if not raw:
        return ""
    return raw[:64]


@app.route("/courses", methods=["GET"])
def list_courses():
    course = courses_module.load_courses()
    username = _resolve_username({})
    progress = courses_module.load_progress()
    user_p = courses_module.user_progress(progress, username) if username else {"chapters": {}, "achievements": []}
    decorated = courses_module.decorate_progress(course, user_p)

    chapters_public = []
    for chapter in course.get("chapters", []):
        chapters_public.append({
            "id": chapter.get("id"),
            "title": chapter.get("title", ""),
            "summary": chapter.get("summary", ""),
            "video": chapter.get("video"),
            "video_duration_seconds": chapter.get("video_duration_seconds"),
            "quiz_count": len(chapter.get("quiz") or []),
            "practice_swaras": (chapter.get("practice") or {}).get("swaras", []),
        })

    return jsonify({
        "course_name": course.get("course_name", "Untitled Course"),
        "description": course.get("description", ""),
        "pass_threshold": course.get("pass_threshold", 70),
        "chapters": chapters_public,
        "progress": decorated if username else None,
    })


@app.route("/course/<int:chapter_id>", methods=["GET"])
def get_course(chapter_id):
    course = courses_module.load_courses()
    chapter = courses_module.find_chapter(course, chapter_id)
    if not chapter:
        return jsonify({"error": "Chapter not found"}), 404

    username = _resolve_username({})
    progress = courses_module.load_progress()
    user_p = courses_module.user_progress(progress, username) if username else {"chapters": {}, "achievements": []}

    unlocked = courses_module.is_chapter_unlocked(course, user_p, chapter_id)
    state = courses_module.chapter_state(user_p, chapter_id)

    chapter_payload = dict(chapter)
    if chapter_payload.get("quiz"):
        chapter_payload["quiz"] = [
            {k: v for k, v in q.items() if k != "answer"}
            for q in chapter_payload["quiz"]
        ]

    return jsonify({
        "chapter": chapter_payload,
        "unlocked": unlocked,
        "video_url": courses_module.chapter_video_url(chapter),
        "state": {
            "video_completed": bool(state.get("video_completed_at")),
            "quiz_score": state.get("quiz_score"),
            "quiz_passed": bool(state.get("quiz_passed")),
            "practice_completed": bool(state.get("practice_completed_at")),
            "practice_accuracy": state.get("practice_accuracy"),
            "step_unlocked": {
                "video": True,
                "quiz": courses_module.chapter_step_unlocked(state, "quiz"),
                "practice": courses_module.chapter_step_unlocked(state, "practice"),
            },
        },
    })


@app.route("/complete-video", methods=["POST"])
def complete_video():
    payload = request.get_json(silent=True) or {}
    chapter_id = payload.get("chapter_id") or payload.get("chapter")
    username = _resolve_username(payload)
    if not username:
        return jsonify({"error": "username required"}), 400
    try:
        chapter_id = int(chapter_id)
    except (TypeError, ValueError):
        return jsonify({"error": "chapter_id required"}), 400

    course = courses_module.load_courses()
    if not courses_module.find_chapter(course, chapter_id):
        return jsonify({"error": "Chapter not found"}), 404

    progress = courses_module.load_progress()
    user_p, state = courses_module.record_video_completion(progress, username, chapter_id)
    courses_module.recompute_achievements(course, user_p, username)
    return jsonify({"ok": True, "state": state, "achievements": user_p.get("achievements", [])})


@app.route("/submit-quiz", methods=["POST"])
def submit_quiz():
    payload = request.get_json(silent=True) or {}
    chapter_id = payload.get("chapter_id") or payload.get("chapter")
    answers = payload.get("answers") or {}
    username = _resolve_username(payload)
    if not username:
        return jsonify({"error": "username required"}), 400
    try:
        chapter_id = int(chapter_id)
    except (TypeError, ValueError):
        return jsonify({"error": "chapter_id required"}), 400

    course = courses_module.load_courses()
    chapter = courses_module.find_chapter(course, chapter_id)
    if not chapter:
        return jsonify({"error": "Chapter not found"}), 404

    user_p = courses_module.user_progress({}, username)
    state = courses_module.chapter_state(user_p, chapter_id)

    if not state.get("video_completed_at"):
        return jsonify({"error": "Watch the video before attempting the quiz."}), 403

    score, per_question, total, correct = courses_module.score_quiz(chapter, answers)
    threshold = course.get("pass_threshold", 70)
    passed = total > 0 and score >= threshold

    user_p, state = courses_module.record_quiz_attempt({}, username, chapter_id, score, per_question)
    if passed:
        courses_module.mark_quiz_passed(state, username, chapter_id)
        user_p = courses_module.user_progress({}, username)
        state = courses_module.chapter_state(user_p, chapter_id)
    courses_module.recompute_achievements(course, user_p, username)

    return jsonify({
        "score": score,
        "passed": passed,
        "pass_threshold": threshold,
        "total_questions": total,
        "correct": correct,
        "per_question": per_question,
        "state": state,
    })


@app.route("/complete-practice", methods=["POST"])
def complete_practice():
    payload = request.get_json(silent=True) or {}
    chapter_id = payload.get("chapter_id") or payload.get("chapter")
    accuracy = payload.get("accuracy")
    username = _resolve_username(payload)
    if not username:
        return jsonify({"error": "username required"}), 400
    try:
        chapter_id = int(chapter_id)
    except (TypeError, ValueError):
        return jsonify({"error": "chapter_id required"}), 400
    try:
        accuracy = float(accuracy)
    except (TypeError, ValueError):
        return jsonify({"error": "accuracy (number) required"}), 400

    course = courses_module.load_courses()
    chapter = courses_module.find_chapter(course, chapter_id)
    if not chapter:
        return jsonify({"error": "Chapter not found"}), 404

    progress = courses_module.load_progress()
    user_p = courses_module.user_progress(progress, username)
    state = courses_module.chapter_state(user_p, chapter_id)
    if not state.get("video_completed_at"):
        return jsonify({"error": "Watch the video first."}), 403
    if not state.get("quiz_passed"):
        return jsonify({"error": "Pass the quiz before practice."}), 403

    user_p, state = courses_module.record_practice_completion(progress, username, chapter_id, accuracy)
    courses_module.recompute_achievements(course, user_p, username)
    return jsonify({"ok": True, "state": state, "achievements": user_p.get("achievements", [])})


@app.route("/progress", methods=["GET"])
def get_progress():
    username = _resolve_username({})
    if not username:
        return jsonify({"error": "username required"}), 400
    course = courses_module.load_courses()
    progress = courses_module.load_progress()
    user_p = courses_module.user_progress(progress, username)
    decorated = courses_module.decorate_progress(course, user_p)
    return jsonify({"username": username, **decorated})


@app.route("/achievements", methods=["GET"])
def get_achievements():
    username = _resolve_username({})
    if not username:
        return jsonify({"achievements": []})
    progress = courses_module.load_progress()
    user_p = courses_module.user_progress(progress, username)
    badges = [
        {**courses_module.ACHIEVEMENTS[key], "id": key}
        for key in user_p.get("achievements", [])
        if key in courses_module.ACHIEVEMENTS
    ]
    return jsonify({"username": username, "achievements": badges})


# Static video serving for course chapters
@app.route("/uploads/course_videos/<path:filename>", methods=["GET"])
def serve_course_video(filename):
    courses_module.ensure_video_dir()
    safe = secure_filename(os.path.basename(filename))
    if not safe:
        return jsonify({"error": "Invalid filename"}), 400
    return send_from_directory(courses_module.COURSE_VIDEOS_DIR, safe, conditional=True)


# Stream a single course video directly out of the Course.zip archive by its
# zip entry path. Used for sub-clips inside a chapter that aren't first-class
# chapters of their own (e.g. each individual Sarali varisai). Range-aware so
# the browser can seek. No extraction.
@app.route("/uploads/zip-video-entry", methods=["GET"])
def serve_zip_video_entry():
    entry = request.args.get("entry", "").strip()
    if not entry:
        return jsonify({"error": "entry query param required"}), 400
    if ".." in entry or entry.startswith("/") or "\\" in entry:
        return jsonify({"error": "Invalid entry"}), 400
    valid = {v["entry"] for v in courses_module.list_zip_videos()}
    if entry not in valid:
        return jsonify({"error": "Entry not found in zip"}), 404
    return _stream_zip_entry(entry)


# Stream a single course video directly out of the Course.zip archive.
#
# The zip may be multi-GB; we never extract it whole. Each request opens the
# archive, seeks into the requested entry, and returns a Response that wraps
# the zip stream. HTTP Range support lets the browser seek/scrub the video
# without downloading the whole file first. Set ``?extract=1`` to force a
# one-shot extraction into backend/outputs/zip_video_cache/ (useful on the
# admin preview page so subsequent plays are instant).
@app.route("/uploads/zip-video/<int:chapter_id>", methods=["GET"])
def serve_zip_video(chapter_id):
    course = courses_module.load_courses()
    entry = courses_module.find_chapter_video_zip_entry(course, chapter_id)
    if not entry:
        return jsonify({"error": "Chapter has no zip-backed video"}), 404
    force_extract = request.args.get("extract") in ("1", "true", "yes")
    if force_extract:
        try:
            path = courses_module.ensure_video_extracted(entry)
        except FileNotFoundError as exc:
            return jsonify({"error": str(exc)}), 404
        mime = courses_module.video_mimetype(os.path.basename(entry))
        return send_from_directory(
            os.path.dirname(path),
            os.path.basename(path),
            conditional=True,
            mimetype=mime,
        )
    return _stream_zip_entry(entry)


def _stream_zip_entry(entry):
    """Range-aware streaming of a single zip entry. Shared by chapter and
    sub-clip endpoints. No extraction required."""
    filename = os.path.basename(entry)
    mime = courses_module.video_mimetype(filename)

    try:
        zf = zipfile.ZipFile(courses_module.COURSE_VIDEOS_ZIP, "r")
        try:
            info = zf.getinfo(entry)
        except KeyError:
            zf.close()
            return jsonify({"error": f"Entry not in zip: {entry}"}), 404
        size = info.file_size
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 404
    except (zipfile.BadZipFile, OSError) as exc:
        return jsonify({"error": f"Zip unreadable: {exc}"}), 500

    range_header = request.headers.get("Range")
    if range_header:
        m = re.match(r"bytes=(\d+)-(\d*)", range_header)
        if not m:
            zf.close()
            return Response("Bad Range", status=416)
        start = int(m.group(1))
        end = int(m.group(2)) if m.group(2) else size - 1
        end = min(end, size - 1)
        if start >= size or start > end:
            zf.close()
            return Response("Range Not Satisfiable", status=416)

        stream = zf.open(info, "r")
        try:
            stream.seek(start)
        except OSError:
            stream.close()
            zf.close()
            return Response("Seek failed", status=500)
        length = end - start + 1

        def generate():
            remaining = length
            try:
                while remaining > 0:
                    chunk = stream.read(min(remaining, 64 * 1024))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk
            finally:
                stream.close()
                zf.close()

        rv = Response(generate(), status=206, mimetype=mime)
        rv.headers["Content-Type"] = mime
        rv.headers["Content-Length"] = str(length)
        rv.headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        rv.headers["Accept-Ranges"] = "bytes"
        rv.headers["Cache-Control"] = "public, max-age=3600"
        return rv

    stream = zf.open(info, "r")

    def generate_full():
        try:
            while True:
                chunk = stream.read(64 * 1024)
                if not chunk:
                    break
                yield chunk
        finally:
            stream.close()
            zf.close()

    rv = Response(generate_full(), mimetype=mime)
    rv.headers["Content-Length"] = str(size)
    rv.headers["Accept-Ranges"] = "bytes"
    rv.headers["Cache-Control"] = "public, max-age=3600"
    return rv


# ---------- Admin (authenticated) ----------

@app.route("/admin/courses", methods=["GET"])
@admin_required
def admin_list_courses():
    return jsonify(courses_module.load_courses())


@app.route("/admin/courses/upload-video", methods=["POST"])
@admin_required
def admin_upload_video():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_VIDEO_EXT:
        return jsonify({"error": f"Unsupported video type: {ext}"}), 400
    courses_module.ensure_video_dir()
    safe = secure_filename(file.filename)
    out_path = os.path.join(courses_module.COURSE_VIDEOS_DIR, safe)
    file.save(out_path)
    return jsonify({
        "filename": safe,
        "url": f"/uploads/course_videos/{safe}",
        "size_bytes": os.path.getsize(out_path),
    })


# List every video inside data/course_videos/Course.zip so the admin can pick
# which zip entry to attach to which chapter. Read-only inspection — the
# archive itself is never extracted.
@app.route("/admin/courses/zip-list", methods=["GET"])
@admin_required
def admin_zip_list():
    videos = courses_module.list_zip_videos()
    return jsonify({
        "zip_path": courses_module.COURSE_VIDEOS_ZIP,
        "zip_exists": os.path.isfile(courses_module.COURSE_VIDEOS_ZIP),
        "count": len(videos),
        "videos": videos,
    })


# Attach (or clear) a zip entry to a chapter. Payload:
#   { "chapter_id": int, "entry": "MPv/MPv Lesson1/1S.mp4" | null }
# Setting ``entry`` to null / empty string removes the zip binding.
@app.route("/admin/courses/set-zip-video", methods=["POST"])
@admin_required
def admin_set_zip_video():
    payload = request.get_json(silent=True) or {}
    try:
        chapter_id = int(payload.get("chapter_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "chapter_id required"}), 400
    entry = payload.get("entry")
    if entry is not None and not isinstance(entry, str):
        return jsonify({"error": "entry must be a string or null"}), 400

    course = courses_module.load_courses()
    chapter = courses_module.find_chapter(course, chapter_id)
    if not chapter:
        return jsonify({"error": "Chapter not found"}), 404

    if entry:
        valid = {v["entry"] for v in courses_module.list_zip_videos()}
        if entry not in valid:
            return jsonify({
                "error": "Entry not found in zip",
                "available": sorted(valid),
            }), 400

    if entry:
        chapter["video_zip_entry"] = entry
        chapter["video_url"] = courses_module.chapter_video_url(chapter)
    else:
        chapter.pop("video_zip_entry", None)
        chapter.pop("video_url", None)
    courses_module.save_courses(course)
    return jsonify({
        "chapter_id": chapter_id,
        "video_zip_entry": chapter.get("video_zip_entry"),
        "video_url": courses_module.chapter_video_url(chapter),
    })


@app.route("/admin/courses/upsert-chapter", methods=["POST"])
@admin_required
def admin_upsert_chapter():
    payload = request.get_json(silent=True) or {}
    chapter = payload.get("chapter")
    if not isinstance(chapter, dict) or "id" not in chapter:
        return jsonify({"error": "chapter.id is required"}), 400
    try:
        chapter_id = int(chapter["id"])
    except (TypeError, ValueError):
        return jsonify({"error": "chapter.id must be an integer"}), 400
    chapter["id"] = chapter_id

    if "quiz" in chapter and isinstance(chapter["quiz"], list):
        chapter["quiz"] = [q for q in (courses_module.normalize_question(x) for x in chapter["quiz"]) if q]

    course = courses_module.load_courses()
    chapters = course.get("chapters", [])
    replaced = False
    for index, existing in enumerate(chapters):
        if int(existing.get("id", -1)) == chapter_id:
            chapters[index] = {**existing, **chapter}
            replaced = True
            break
    if not replaced:
        chapters.append(chapter)
    course["chapters"] = chapters
    courses_module.save_courses(course)
    return jsonify({"ok": True, "replaced": replaced, "chapter_id": chapter_id})


@app.route("/admin/courses/delete-chapter", methods=["POST", "DELETE"])
@admin_required
def admin_delete_chapter():
    payload = request.get_json(silent=True) or {}
    try:
        chapter_id = int(payload.get("chapter_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "chapter_id required"}), 400
    course = courses_module.load_courses()
    chapters = course.get("chapters", [])
    new_chapters = [c for c in chapters if int(c.get("id", -1)) != chapter_id]
    if len(new_chapters) == len(chapters):
        return jsonify({"error": "Chapter not found"}), 404
    course["chapters"] = new_chapters
    courses_module.save_courses(course)
    return jsonify({"ok": True, "chapter_id": chapter_id})


def save_progress(progress):
    courses_module.save_progress(progress)


if __name__ == "__main__":
    print("[startup] Pre-warming chat index in background...")
    start_chat_build(force_rebuild=False)
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False, threaded=True)
