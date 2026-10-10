import os
import sys
import uuid
import base64
import json
import re
import threading
import zipfile
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import Flask, jsonify, request, Response, send_from_directory, redirect
from flask_cors import CORS
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import jwt
import librosa
import numpy as np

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
    extract_audio_from_request,
    load_audio_from_bytes,
    segment_notes,
)
from swara_detection import (
    pitch_to_swaras,
    freq_to_swara,
    freq_to_swarasthana,
    noise_gate,
    estimate_tonic,
    smooth_labels,
    detect_sa,
)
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
    SWARA_RATIOS,
    SWARA_VARIANT_RATIOS,
    ensure_dir,
    EXTRACTED_LESSONS_DIR,
)
from ragas import load_ragas
import courses as courses_module
from database import (
    init_db,
    get_user,
    get_user_by_email,
    create_user,
    get_or_create_google_user,
    list_users,
    save_session_record,
    list_sessions,
    create_session,
    get_session,
    get_latest_active_session,
    update_session,
)
from database import get_progress, update_video_completion, record_quiz_attempt, mark_quiz_passed, record_practice_completion, set_achievements
from database import save_calibration, latest_calibration
from flask import send_from_directory


from security import (
    limiter,
    apply_security_headers,
    validate_production_secrets,
    validate_file_content,
    cleanup_temporary_files,
    ALLOWED_AUDIO,
    ALLOWED_VIDEO,
)
from observability import setup_observability, check_subsystem_health, metrics

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50MB max upload size

setup_observability(app)
validate_production_secrets()

# Robust Production CORS
allowed_origins_env = os.getenv("ALLOWED_ORIGINS") or os.getenv("FRONTEND_URL")
configured_origins = []
if allowed_origins_env:
    configured_origins = [o.strip().rstrip("/") for o in allowed_origins_env.split(",") if o.strip()]

base_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5000",
    "http://127.0.0.1:5000",
    "https://yanashri.vercel.app",
    "https://yanashri-frontend.onrender.com",
]
allowed_origins = list(set(configured_origins + base_origins))

VERCEL_ORIGIN_REGEX = re.compile(r"^https:\/\/([a-zA-Z0-9-]+\.)*vercel\.app$")
RENDER_ORIGIN_REGEX = re.compile(r"^https:\/\/([a-zA-Z0-9-]+\.)*onrender\.com$")

def is_allowed_origin(origin):
    if not origin:
        return True
    clean = origin.strip().rstrip("/").lower()
    if clean in [o.lower() for o in allowed_origins]:
        return True
    if "vercel.app" in clean or "onrender.com" in clean or "localhost" in clean or "127.0.0.1" in clean:
        return True
    return False

# Primary Flask-CORS setup
CORS(
    app,
    resources={
        r"/*": {
            "origins": "*",
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
            "allow_headers": ["Content-Type", "Authorization", "X-Requested-With", "X-Request-ID", "Accept"],
            "supports_credentials": True,
        }
    },
)

@app.before_request
def handle_preflight():
    if request.method == "OPTIONS":
        origin = request.headers.get("Origin") or "https://yanashri.vercel.app"
        response = app.make_default_options_response()
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS, PATCH"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Requested-With, X-Request-ID, Accept"
        response.headers["Access-Control-Max-Age"] = "86400"
        return response

@app.after_request
def add_security_headers(response):
    origin = request.headers.get("Origin") or "https://yanashri.vercel.app"
    response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Access-Control-Allow-Credentials"] = "true"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS, PATCH"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Requested-With, X-Request-ID, Accept"
    return apply_security_headers(response)


@app.errorhandler(Exception)
def handle_unexpected_exception(err):
    origin = request.headers.get("Origin") or "https://yanashri.vercel.app"
    resp = jsonify({"error": str(err), "type": type(err).__name__})
    resp.status_code = 500
    resp.headers["Access-Control-Allow-Origin"] = origin
    resp.headers["Access-Control-Allow-Credentials"] = "true"
    resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS, PATCH"
    resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Requested-With, X-Request-ID, Accept"
    return resp


@app.errorhandler(413)
def request_entity_too_large(error):
    return jsonify({
        "error": "Uploaded file exceeds maximum allowed limit (50MB)",
        "code": "PAYLOAD_TOO_LARGE",
    }), 413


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
lesson_registry = {}

JWT_SECRET = os.getenv("JWT_SECRET", "yana-shri-dev-secret-change-in-prod")
JWT_ALGO = "HS256"
JWT_EXPIRY_HOURS = 24
GOOGLE_CLIENT_ID = os.getenv(
    "GOOGLE_CLIENT_ID",
    "965720846743-h74389741n1m0v57hi3m29gn2h0mi6b1.apps.googleusercontent.com",
)


def make_token(username):
    user = get_user(username) or get_user_by_email(username)
    role = user.get("role", "user") if user else "user"
    if username in ("shreyab232", "shreyab232@gmail.com") or (user and user.get("email") == "shreyab232@gmail.com"):
        role = "admin"
    now = datetime.now(timezone.utc)
    payload = {
        "username": username,
        "email": user.get("email") if user else None,
        "name": user.get("name") if user else None,
        "role": role,
        "iat": now,
        "exp": now + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)


def decode_token(token):
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


def get_request_username():
    """Extract username from JWT Bearer token, query param, or request body."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        decoded = decode_token(token)
        if decoded and decoded.get("username"):
            return decoded["username"]
    data = _get_request_data()
    return data.get("username") or request.args.get("username") or "guest"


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
        request.current_role = decoded.get("role", "user")
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    @token_required
    def decorated(*args, **kwargs):
        if not request.current_user:
            return jsonify({"error": "Authentication required"}), 401
        user = get_user(request.current_user) or get_user_by_email(request.current_user)
        role = getattr(request, "current_role", None) or (user.get("role") if user else "user")
        if request.current_user in ("shreyab232", "shreyab232@gmail.com") or (user and user.get("email") == "shreyab232@gmail.com"):
            role = "admin"
        if role == "admin":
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


def _get_request_data():
    """Extract dict data from JSON, multipart form data, or query params."""
    data = {}
    if request.is_json:
        payload = request.get_json(silent=True)
        if isinstance(payload, dict):
            data.update(payload)
    if request.form:
        for k, v in request.form.items():
            data[k] = v
    if not data:
        payload = request.get_json(silent=True)
        if isinstance(payload, dict):
            data.update(payload)
    return data


def _extract_audio_or_record(duration=2.0):
    """
    Attempts to extract audio from client request first.
    If no audio is attached, falls back to server-side record_audio() only if available.
    Returns (audio_array, sr).
    """
    audio, sr = extract_audio_from_request(request, sr=SAMPLERATE)
    if audio is not None and len(audio) > 0:
        return audio, (sr or SAMPLERATE)

    # Server hardware fallback (e.g. for local testing)
    try:
        audio = record_audio(duration=duration, samplerate=SAMPLERATE)
        return audio, SAMPLERATE
    except Exception as exc:
        raise RuntimeError(
            f"No audio received from client, and server-side mic is unavailable: {exc}"
        )


def ensure_chat_state():
    if chat_state["ready"]:
        return

    from chatbot import load_default_chunks, retrieve, generate_gemini_answer, summarize_sources

    chunks = load_default_chunks()
    if chunks:
        with chat_lock:
            chat_state["chunks"] = chunks
            chat_state["fallback_chunks"] = chunks
            chat_state["ask"] = retrieve
            chat_state["generate"] = generate_gemini_answer
            chat_state["summarize"] = summarize_sources
            chat_state["ready"] = True
            chat_state["building"] = False
        return

    if not chat_state["building"]:
        start_chat_build(force_rebuild=False)


def load_fallback_chunks():
    from chatbot import load_default_chunks
    chunks = load_default_chunks()
    if chunks:
        return chunks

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
                load_default_chunks,
                retrieve,
                generate_gemini_answer,
                summarize_sources,
            )

            chunks = load_default_chunks()
            if not chunks:
                from chatbot import build_or_load_index
                pdf_paths = RAG_BOOKS or [os.path.join(DATA_DIR, "carnatic_book1.pdf")]
                index, chunks = build_or_load_index(pdf_paths, None, force_rebuild)
            else:
                index = None

            with chat_lock:
                chat_state["model"] = None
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
        return (
            "### Carnatic Music & Violin\n"
            "Carnatic music is governed by **Shruti** (pitch), **Swara** (notes), **Raga** (melodic framework), "
            "and **Tala** (rhythm). On the Carnatic violin, posture and bow hold form the foundation of pure intonation.\n\n"
            "- **Swaras**: `Sa`, `Ri`, `Ga`, `Ma`, `Pa`, `Dha`, `Ni`\n"
            "- **Foundation Raga**: Mayamalavagowla (15th Melakarta)\n"
            "- **Beginner Exercises**: Sarali Varisai, Janta Varisai, Dhatu Varisai, Alankaras\n"
            "- Please ask any question about swarasthanas, ragas, or violin technique!"
        )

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


def detect_swaras_from_file(file_path, allowed_swaras=None, sa_freq=None, raga_variants=None):
    import numpy as np

    y, sr = load_audio(file_path)
    pitch = detect_pitch(y, sr)
    times = librosa.times_like(pitch, sr=sr, hop_length=512)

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

    # Segment continuous pitch contour into discrete musical note events
    raw_segments = segment_notes(pitch, times, hop_length=512, sr=sr)

    note_events = []
    for seg in raw_segments:
        pitches = [x[1] for x in seg if x[1] and not np.isnan(x[1])]
        if not pitches:
            continue
        t_start = seg[0][0]
        t_end = seg[-1][0]
        dur = t_end - t_start

        # Trim 10% from edges if note is long enough to eliminate attack glide / release decay
        if len(pitches) >= 8:
            trim = max(1, int(len(pitches) * 0.10))
            stable_pitches = pitches[trim:-trim]
        else:
            stable_pitches = pitches

        med_pitch = float(np.median(stable_pitches))
        sthana = freq_to_swarasthana(med_pitch, sa_freq=used_sa, allowed_variants=raga_variants)
        if sthana:
            swara_name = sthana["swara"]
        else:
            swara_name = freq_to_swara(med_pitch, sa_freq=used_sa) or "Sa"
            sthana = {
                "variant": swara_name,
                "swara": swara_name,
                "code": swara_name,
                "name": f"{swara_name} (Swarasthanam)",
                "cents_offset": 0.0,
                "exact_freq": round(float(used_sa), 1),
                "detected_freq": round(med_pitch, 1),
                "western": "",
                "technique": "Standard finger position",
                "gamaka": "Natural ornamentation",
                "ratio_str": "1.000",
                "octave": 0,
            }

        note_events.append({
            "start": round(float(t_start), 2),
            "end": round(float(t_end), 2),
            "duration": round(float(dur), 2),
            "pitch": round(med_pitch, 1),
            "swara": swara_name,
            "sthana": sthana,
        })

    # Merge micro-paused strokes of the same swara (gap < 0.30s)
    merged_events = []
    for ev in note_events:
        if not merged_events:
            merged_events.append(ev)
        else:
            last = merged_events[-1]
            gap = ev["start"] - last["end"]
            if ev["swara"] == last["swara"] and gap < 0.30:
                last["end"] = ev["end"]
                last["duration"] = round(last["end"] - last["start"], 2)
            else:
                merged_events.append(ev)

    detected = [ev["swara"] for ev in merged_events]
    if allowed_swaras:
        allowed_set = set(allowed_swaras)
        merged_events = [ev for ev in merged_events if ev["swara"] in allowed_set]
        detected = [ev["swara"] for ev in merged_events]

    summarized = list(detected)
    swarasthanas = [ev["sthana"] for ev in merged_events]

    counts = {}
    for item in swarasthanas:
        v = item["variant"]
        if v not in counts:
            counts[v] = {
                "variant": v,
                "code": item.get("code", v),
                "name": item.get("name", v),
                "count": 0,
                "western": item.get("western", ""),
                "technique": item.get("technique", ""),
                "gamaka": item.get("gamaka", ""),
                "cents_offsets": [],
            }
        counts[v]["count"] += 1
        counts[v]["cents_offsets"].append(item.get("cents_offset", 0.0))

    total_notes = len(swarasthanas)
    breakdown = []
    for v, data in counts.items():
        avg_cents = (
            round(sum(data["cents_offsets"]) / len(data["cents_offsets"]), 1)
            if data["cents_offsets"]
            else 0.0
        )
        pct = round((data["count"] / total_notes * 100), 1) if total_notes else 0.0
        breakdown.append({
            "variant": v,
            "code": data["code"],
            "name": data["name"],
            "count": data["count"],
            "percentage": pct,
            "avg_cents_offset": avg_cents,
            "western": data["western"],
            "technique": data["technique"],
            "gamaka": data["gamaka"],
        })
    breakdown.sort(key=lambda x: x["count"], reverse=True)

    timeline = [
        {
            "index": idx + 1,
            "start": ev["start"],
            "end": ev["end"],
            "duration": ev["duration"],
            "pitch": ev["pitch"],
            "swara": ev["swara"],
            "code": ev["sthana"].get("code", ev["swara"]),
            "name": ev["sthana"].get("name", ev["swara"]),
            "cents_offset": ev["sthana"].get("cents_offset", 0.0),
            "western": ev["sthana"].get("western", ""),
        }
        for idx, ev in enumerate(merged_events)
    ]

    return {
        "pitch": pitch,
        "swaras": detected,
        "summary": summarized,
        "swarasthanas": swarasthanas,
        "swarasthana_breakdown": breakdown,
        "timeline": timeline,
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
@limiter.limit(limit=20, window_seconds=60)
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    if not allowed_extension(file.filename):
        return jsonify({"error": "Unsupported file type"}), 400

    sample = file.read(64)
    file.seek(0)
    if not validate_file_content(sample, file.filename):
        return jsonify({"error": "File content does not match its declared type"}), 400

    ensure_dir(OUTPUT_DIR)

    filename = secure_filename(file.filename)
    ext = os.path.splitext(filename)[1].lower()
    upload_path = os.path.join(OUTPUT_DIR, f"upload_{uuid.uuid4().hex}{ext}")
    file.save(upload_path)

    raga = (request.form.get("raga") or "").strip()
    sa_input = (request.form.get("sa") or "").strip()

    is_async = (
        request.args.get("async", "").lower() in ("true", "1")
        or request.form.get("async", "").lower() in ("true", "1")
    )
    if is_async:
        from task_queue import enqueue_task
        task_id = enqueue_task(
            "audio_analysis",
            process_audio_upload_task,
            upload_path,
            ext,
            raga,
            sa_input,
            filename,
            username=get_request_username(),
        )
        return jsonify({
            "status": "queued",
            "task_id": task_id,
            "message": "Audio analysis task queued for asynchronous processing.",
        }), 202

    try:
        result = process_audio_upload_task(upload_path, ext, raga, sa_input, filename)
        return jsonify(result)
    except Exception as exc:
        app.logger.warning("process_audio_upload_task failed: %s", exc)
        return jsonify({"error": str(exc)}), 400


def process_audio_upload_task(upload_path, ext, raga, sa_input, filename, progress_callback=None):
    if progress_callback:
        progress_callback(10)

    if ext in ALLOWED_VIDEO:
        audio_path = os.path.join(OUTPUT_DIR, f"extracted_{uuid.uuid4().hex}.wav")
        try:
            extract_audio(upload_path, audio_path)
        except Exception as exc:
            raise RuntimeError(f"Could not extract audio from video: {exc}")
        if not os.path.isfile(audio_path) or os.path.getsize(audio_path) == 0:
            raise RuntimeError("No audio track found in the uploaded file.")
    else:
        audio_path = upload_path

    if progress_callback:
        progress_callback(30)

    sa_freq = _resolve_sa(sa_input) if sa_input else None

    allowed_swaras = None
    expected_swaras = None
    raga_variants = None
    if raga:
        ragas_data = load_ragas()
        raga_info = ragas_data.get(raga)
        if raga_info:
            allowed_swaras = raga_info.get("swaras")
            raga_variants = raga_info.get("variants")
            arohana = raga_info.get("arohana", "")
            if arohana:
                expected_swaras = arohana.split()

    if progress_callback:
        progress_callback(50)

    try:
        detection = detect_swaras_from_file(
            audio_path,
            allowed_swaras=allowed_swaras,
            sa_freq=sa_freq,
            raga_variants=raga_variants,
        )
    except Exception as exc:
        raise RuntimeError(f"Pitch analysis failed on this file: {exc}")

    if progress_callback:
        progress_callback(75)

    detected_swaras = detection["swaras"]
    evaluation = (
        evaluate_performance(detected_swaras, expected_swaras)
        if expected_swaras
        else None
    )
    sa_used = detection.get("sa_freq") or sa_freq or SA_FREQ
    sa_source = detection.get("sa_source", "given")

    plot_path = os.path.join(OUTPUT_DIR, f"pitch_plot_{uuid.uuid4().hex[:8]}.png")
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

    if progress_callback:
        progress_callback(100)

    return {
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
        "swarasthanas": detection.get("swarasthanas", []),
        "swarasthana_breakdown": detection.get("swarasthana_breakdown", []),
        "timeline": detection.get("timeline", []),
        "raga": raga or None,
        "out_of_bounds": out_of_bounds,
        "sa_freq": sa_used,
        "sa_source": sa_source,
        "expected_swaras": expected_swaras,
    }


@app.route("/tasks/<task_id>", methods=["GET"])
def get_task_status(task_id):
    from task_queue import get_task
    task = get_task(task_id)
    if not task:
        return jsonify({"error": "Task not found"}), 404
    return jsonify(task)


@app.route("/tasks", methods=["GET"])
def list_tasks_route():
    from task_queue import list_tasks as tq_list_tasks
    username = get_request_username()
    tasks = tq_list_tasks(username=username, limit=30)
    return jsonify(tasks)


@app.route("/realtime", methods=["GET", "POST"])
def realtime():
    data = _get_request_data()
    lesson_key = data.get("lesson") or request.args.get("lesson") or "lesson1"
    lesson = LESSONS.get(lesson_key, LESSONS["lesson1"])

    target = data.get("target") or request.args.get("target")
    if not target:
        try:
            req_index = int(data.get("index") or request.args.get("index", 0))
        except (ValueError, TypeError):
            req_index = 0
        target = lesson[req_index % len(lesson)]

    sa_arg = request.args.get("sa") or data.get("sa")
    sa_freq = _resolve_sa(sa_arg)

    try:
        duration = float(data.get("duration", 2.0))
    except (TypeError, ValueError):
        duration = 2.0

    try:
        audio, _ = _extract_audio_or_record(duration=duration)
        pitch, stability_score = realtime_detect_pitch(audio)
        feedback, confidence = feedback_for_pitch(pitch, target, sa_freq=sa_freq)
    except Exception as exc:
        return jsonify({"target": target, "feedback": "Audio capture failed", "pitch": None, "error": str(exc)}), 400

    return jsonify({
        "target": target,
        "feedback": feedback,
        "pitch": pitch,
        "confidence": confidence,
        "stability_score": stability_score,
        "sa": sa_freq,
    })


@app.route("/calibrate/sa", methods=["POST"])
def calibrate_sa():
    """Detect the tonic (Sa) from client-uploaded audio or server recording."""
    payload = _get_request_data()
    try:
        duration = float(payload.get("duration", 3.0))
    except (TypeError, ValueError):
        duration = 3.0
    duration = max(1.0, min(6.0, duration))

    try:
        audio, sr = _extract_audio_or_record(duration=duration)
    except Exception as exc:
        return jsonify({"error": f"Audio capture failed: {exc}"}), 400

    detected_sr = sr or SAMPLERATE
    result = detect_sa(audio, detected_sr)
    actual_duration = round(len(audio) / detected_sr, 2)
    result["duration"] = actual_duration
    result["default_sa"] = SA_FREQ
    return jsonify(result)


@app.route("/calibrate/sa/save", methods=["POST"])
def api_save_calibration():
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
        "saved_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }

    save_calibration(record)
    return jsonify(record)


@app.route("/calibrate/sa", methods=["GET"])
def get_latest_calibration():
    return jsonify(latest_calibration())


_CHAT_CACHE = {}


def format_knowledge_response(question, text_chunks, sources=None):
    """Formats retrieved Carnatic textbook context into clear, readable Markdown."""
    if not text_chunks:
        return "I could not find information about that in the available materials."

    combined = " ".join(text_chunks)
    sentences = re.split(r"(?<=[.!?])\s+", combined)
    cleaned = [
        s.strip() for s in sentences
        if len(s.strip()) > 20 and not any(skip in s.lower() for skip in ["contents", "copyright", "isbn", "page "])
    ]
    if not cleaned:
        cleaned = [s.strip() for s in sentences if len(s.strip()) > 15]
    if not cleaned:
        return "I could not find information about that in the available materials."

    question_words = set(w.lower() for w in question.split() if len(w) > 2)
    scored = []
    for s in cleaned:
        lower = s.lower()
        score = sum(2 for w in question_words if w in lower)
        for term in ["swara", "raga", "tala", "violin", "shruti", "arohana", "avarohana", "sa", "ri", "ga", "ma", "pa", "dha", "ni"]:
            if term in lower:
                score += 1
        scored.append((score, len(s), s))
    scored.sort(key=lambda x: (-x[0], -x[1]))

    selected = [s for _, _, s in scored[:5]] if scored else cleaned[:4]

    def highlight_terms(text):
        for sw in ["Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni", "Sa'"]:
            text = re.sub(rf"\b{sw}\b", f"`{sw}`", text)
        return text

    overview = highlight_terms(selected[0])
    points = [f"- {highlight_terms(s)}" for s in selected[1:]]

    sections = [
        "### Overview",
        overview,
        "",
        "### Key Principles & Theory",
        "\n".join(points) if points else "- Focus on clean intonation, smooth bow changes, and precise swarasthana placement.",
    ]

    if sources:
        citations = []
        for src in sources[:3]:
            label = src.get("label") or f"Carnatic Reference (p. {src.get('page', 1)})"
            citations.append(f"`{label}`")
        sections.extend(["", f"> **Reference Sources:** {' · '.join(citations)}"])

    return "\n".join(sections)


def extract_relevant_sentences(question, text_chunks, max_sentences=6):
    combined = " ".join(text_chunks)
    sentences = re.split(r"(?<=[.!?])\s+", combined)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 20]
    if not sentences:
        return "\n".join(text_chunks[:2])
    question_words = set(w.lower() for w in question.split() if len(w) > 2)
    scored = []
    for s in sentences:
        lower = s.lower()
        overlap = sum(1 for w in question_words if w in lower)
        scored.append((overlap, len(s), s))
    scored.sort(key=lambda x: (-x[0], -x[1]))
    selected = [s for _, _, s in scored[:max_sentences]]
    return "\n\n".join(selected) if selected else sentences[0]


@app.route("/chat", methods=["POST", "OPTIONS"])
@limiter.limit(limit=60, window_seconds=60)
def chat():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"})

    payload = request.get_json(silent=True) or {}
    question = (payload.get("message") or payload.get("question") or "").strip()
    if not question:
        return jsonify({"error": "Question is required"}), 400

    cache_key = question.lower()
    if cache_key in _CHAT_CACHE:
        return jsonify(_CHAT_CACHE[cache_key])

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
                k=4,
            )
            text_chunks = [chunk.get("text", "") if isinstance(chunk, dict) else chunk for chunk in retrieved]
            context = "\n\n".join(text_chunks)
            context_preview = extract_relevant_sentences(question, text_chunks)
            summarize = chat_state.get("summarize")
            if summarize:
                sources = summarize(retrieved)
            api_key = os.getenv("GEMINI_API_KEY", "").strip()
            response = None
            if api_key:
                try:
                    response = chat_state.get("generate")(question, context, api_key)
                    if response:
                        used_gemini = True
                except Exception:
                    response = None

            if not response:
                if text_chunks:
                    response = format_knowledge_response(question, text_chunks, sources)
                else:
                    no_context = True
                    response = "I could not find information about that in the available materials."
        else:
            fallback = fallback_answer(question, chat_state.get("fallback_chunks") or [])
            api_key = os.getenv("GEMINI_API_KEY", "").strip()
            response = None
            if api_key:
                try:
                    from chatbot import generate_gemini_answer
                    response = generate_gemini_answer(question, fallback or "", api_key)
                    if response:
                        used_gemini = True
                except Exception:
                    response = None
            if not response:
                response = fallback if fallback else (
                    "### Carnatic Music & Violin\n"
                    "Carnatic music is governed by **Shruti** (pitch), **Swara** (notes), **Raga** (melodic framework), "
                    "and **Tala** (rhythm). On the Carnatic violin, posture and bow hold form the foundation of pure intonation.\n\n"
                    "- **Swaras**: `Sa`, `Ri`, `Ga`, `Ma`, `Pa`, `Dha`, `Ni`\n"
                    "- **Foundation Raga**: Mayamalavagowla (15th Melakarta)\n"
                    "- Please ask any question about swarasthanas, ragas, or violin technique!"
                )
    except Exception as exc:
        print(f"/chat error: {exc}")
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        response = None
        if api_key:
            try:
                from chatbot import generate_gemini_answer
                response = generate_gemini_answer(question, "", api_key)
                if response:
                    used_gemini = True
            except Exception:
                response = None
        if not response:
            fallback = fallback_answer(question, chat_state.get("fallback_chunks") or [])
            response = fallback if fallback else "I am here to guide your Carnatic violin journey. Please ask any question about swaras, ragas, or technique."


    result_payload = {
        "response": sanitize_text(response),
        "context_preview": sanitize_text(context_preview) if context_preview else None,
        "sources": sources,
        "used_gemini": used_gemini,
        "no_context": no_context,
    }
    if len(_CHAT_CACHE) < 150:
        _CHAT_CACHE[cache_key] = result_payload

    return jsonify(result_payload)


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
    payload = _get_request_data()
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
    record = {
        "session_id": session_id,
        "username": get_request_username(),
        "start_time": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "lesson": lesson_name,
        "status": "active",
        "swaras": lesson,
        "lesson_meta": lesson_meta or {},
        "results": [],
        "attempts": [],
        "step_index": 0,
    }
    created = create_session(record)
    return jsonify(created)


@app.route("/practice-step", methods=["POST"])
def practice_step():
    payload = _get_request_data()
    username = get_request_username()
    session_id = payload.get("session_id") or request.args.get("session_id")

    current = None
    if session_id:
        current = get_session(session_id)
    if not current:
        current = get_latest_active_session(username=username, raga=False)
    if not current:
        session_id = uuid.uuid4().hex
        current = create_session({
            "session_id": session_id,
            "username": username,
            "start_time": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "lesson": "lesson1",
            "status": "active",
            "swaras": LESSONS["lesson1"],
            "results": [],
            "attempts": [],
            "step_index": 0,
        })
    try:
        retries = int(payload.get("retries", 0))
    except (TypeError, ValueError):
        retries = 0

    try:
        duration = float(payload.get("duration", 2.0))
    except (TypeError, ValueError):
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
        audio, _ = _extract_audio_or_record(duration=duration)
        pitch, stability_score = realtime_detect_pitch(audio)
        feedback, confidence = feedback_for_pitch(pitch, target, sa_freq=sa_freq)
    except Exception as exc:
        return jsonify({"error": f"Audio capture failed: {exc}"}), 400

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
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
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
    results = list(current.get("results", []))
    attempts = list(current.get("attempts", []))
    if accepted:
        results.append(attempt)
    attempts.append(attempt)

    advance = accepted
    next_step_index = step_index + (1 if advance else 0)
    swaras = list(current.get("swaras", [])) or LESSONS["lesson1"]
    next_target = (
        swaras[next_step_index]
        if advance and next_step_index < len(swaras)
        else None
    )
    finished = advance and next_step_index >= len(swaras)

    update_session(
        current["session_id"],
        results=results,
        attempts=attempts,
        step_index=next_step_index,
    )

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
            "total": len(swaras),
            "duration": duration,
            "sa": sa_freq,
            "session_id": current["session_id"],
        }
    )


@app.route("/save-session", methods=["POST"])
def api_save_session():
    payload = _get_request_data()
    username = get_request_username()
    session_id = payload.get("session_id") or request.args.get("session_id")

    current = None
    if session_id:
        current = get_session(session_id)
    if not current:
        current = get_latest_active_session(username=username)
    if not current:
        return jsonify({"error": "No active session"}), 400

    end_time = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    duration = None
    try:
        start_dt = datetime.fromisoformat(current["start_time"].replace("Z", "+00:00"))
        end_dt = datetime.fromisoformat(end_time.replace("Z", "+00:00"))
        duration = int((end_dt - start_dt).total_seconds())
    except (ValueError, KeyError, TypeError):
        duration = None

    results = current.get("results") or []
    swaras = current.get("swaras") or []
    accuracy = 0.0
    if results and swaras:
        accuracy = (
            sum(1 for r in results if r.get("correct"))
            / len(swaras)
            * 100.0
        )

    adaptive = compute_adaptive_feedback(results)
    updated = update_session(
        current["session_id"],
        end_time=end_time,
        duration_seconds=duration,
        accuracy=round(accuracy, 2),
        status="completed",
        adaptive=adaptive,
    )
    return jsonify(updated)


@app.route("/sessions", methods=["GET"])
def sessions():
    username = get_request_username()
    return jsonify(list_sessions(username=username))


@app.route("/register", methods=["POST"])
@limiter.limit(limit=5, window_seconds=60)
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
    user = get_user(username) or get_user_by_email(username)
    role = user.get("role", "user") if user else "user"
    return jsonify({"message": "Registered successfully", "token": token, "username": username, "email": email, "name": name or username, "role": role})


@app.route("/login", methods=["POST"])
@limiter.limit(limit=10, window_seconds=60)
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
        role = user.get("role", "user")
        if user["username"] in ("shreyab232", "shreyab232@gmail.com") or user.get("email") == "shreyab232@gmail.com":
            role = "admin"
        return jsonify({
            "message": "Login successful",
            "username": user["username"],
            "email": user.get("email"),
            "name": user.get("name") or user["username"],
            "avatar_url": user.get("avatar_url"),
            "role": role,
            "token": token,
        })

    return jsonify({"error": "Invalid credentials"}), 401


@app.route("/auth/google", methods=["POST"])
@limiter.limit(limit=10, window_seconds=60)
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
    role = user.get("role", "user")
    if user["username"] in ("shreyab232", "shreyab232@gmail.com") or user.get("email") == "shreyab232@gmail.com":
        role = "admin"
    return jsonify({
        "message": "Google sign-in successful",
        "token": token,
        "username": user["username"],
        "email": user.get("email"),
        "name": user.get("name") or user["username"],
        "avatar_url": user.get("avatar_url"),
        "role": role,
    })


@app.route("/auth/me", methods=["GET"])
@token_required
def auth_me():
    user = get_user(request.current_user) or get_user_by_email(request.current_user)
    if not user:
        return jsonify({"error": "User not found"}), 404
    role = user.get("role", "user")
    if user["username"] in ("shreyab232", "shreyab232@gmail.com") or user.get("email") == "shreyab232@gmail.com":
        role = "admin"
    return jsonify({
        "username": user["username"],
        "email": user.get("email"),
        "name": user.get("name") or user["username"],
        "avatar_url": user.get("avatar_url"),
        "role": role,
    })


@app.route("/health", methods=["GET"])
@app.route("/api/health", methods=["GET"])
@app.route("/status", methods=["GET"])
def health():
    is_healthy, subsystems = check_subsystem_health()
    payload = {
        "status": "healthy" if is_healthy else "degraded",
        "ok": is_healthy,
        "database": subsystems["database"]["status"],
        "subsystems": subsystems,
        "environment": os.getenv("ENVIRONMENT") or os.getenv("FLASK_ENV") or "development",
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    return jsonify(payload), 200 if is_healthy else 503


@app.route("/health/live", methods=["GET"])
def health_live():
    """Liveness probe: verifies process is responding."""
    return jsonify({"status": "live"}), 200


@app.route("/health/ready", methods=["GET"])
def health_ready():
    """Readiness probe: verifies all subsystems are ready to accept traffic."""
    is_healthy, subsystems = check_subsystem_health()
    status_code = 200 if is_healthy else 503
    return jsonify({
        "status": "ready" if is_healthy else "unready",
        "subsystems": subsystems,
    }), status_code


@app.route("/metrics", methods=["GET"])
def prometheus_metrics():
    """Prometheus exposition format metrics for system monitoring."""
    is_healthy, subsystems = check_subsystem_health()
    task_stats = subsystems.get("task_queue", {}).get("stats", {})
    db_healthy = subsystems.get("database", {}).get("healthy", False)
    content = metrics.generate_prometheus_text(db_healthy=db_healthy, task_stats=task_stats)
    return Response(content, mimetype="text/plain; version=0.0.4; charset=utf-8")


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
@limiter.limit(limit=20, window_seconds=60)
@admin_required
def upload_lesson():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    if not allowed_extension(file.filename):
        return jsonify({"error": "Unsupported file type"}), 400

    sample = file.read(64)
    file.seek(0)
    if not validate_file_content(sample, file.filename):
        return jsonify({"error": "File content does not match its declared type"}), 400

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
    if len(swara_summary) < 2:
        # Fallback swaras from detection notes if summary was too conservative
        raw_notes = [s for s in detection["swaras"] if s]
        if raw_notes:
            swara_summary = raw_notes[:8]
        else:
            swara_summary = ["Sa", "Ri", "Ga", "Ma", "Pa"]

    clean_title = lesson_name.replace("_", " ").replace("-", " ").title()
    summary_text = (
        f"Instructor lesson in raga {raga}. "
        f"Features {len(swara_summary)} swaras: {' '.join(swara_summary[:6])}."
    )

    # Copy video/audio to course videos directory so it can be streamed by the course player
    courses_module.ensure_video_dir()
    course = courses_module.load_courses()
    chapters = course.get("chapters", [])
    existing_ids = [int(c.get("id", 0)) for c in chapters if isinstance(c, dict) and c.get("id") is not None]
    new_chapter_id = (max(existing_ids) + 1) if existing_ids else 1

    dest_filename = f"chapter_{new_chapter_id}_{filename}"
    dest_path = os.path.join(courses_module.COURSE_VIDEOS_DIR, dest_filename)
    try:
        import shutil
        shutil.copy2(upload_path, dest_path)
        video_url = f"/uploads/course_videos/{dest_filename}"
    except Exception:
        video_url = f"/uploads/extracted_lessons/{lesson_name}{ext}"

    quiz_questions = [
        {
            "id": "q1",
            "type": "mcq",
            "question": f"Which raga or scale does this lesson practice?",
            "options": [raga, "Mohanam", "Shankarabharanam", "Kalyani"] if raga not in ["Mohanam", "Shankarabharanam", "Kalyani"] else [raga, "Mayamalavagowla", "Hamsadhwani", "Malahari"],
            "answer": raga,
        },
        {
            "id": "q2",
            "type": "mcq",
            "question": "Which swara opens this exercise?",
            "options": [swara_summary[0] if swara_summary else "Sa", "Pa", "Ma", "Ri"],
            "answer": swara_summary[0] if swara_summary else "Sa",
        },
        {
            "id": "q3",
            "type": "truefalse",
            "question": "Steady bow pressure and accurate tonic intonation should be established before speeding up.",
            "answer": True,
        },
    ]

    new_chapter = {
        "id": new_chapter_id,
        "title": clean_title,
        "summary": summary_text,
        "video": video_url,
        "video_url": video_url,
        "video_duration_seconds": 45,
        "quiz": quiz_questions,
        "practice": {
            "lesson_name": lesson_name,
            "swaras": swara_summary,
            "target_accuracy": 70,
        },
    }

    # Add chapter to active course catalogue
    chapters.append(new_chapter)
    course["chapters"] = chapters
    courses_module.save_courses(course)

    # Register into global LESSONS runtime dictionary
    LESSONS[lesson_name] = swara_summary

    meta = {
        "lesson_name": lesson_name,
        "raga": raga,
        "swaras": swara_summary,
        "source": filename,
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "sa_freq": detection.get("sa_freq"),
        "sa_source": detection.get("sa_source"),
        "chapter_id": new_chapter_id,
        "chapter": new_chapter,
        "course_added": True,
    }

    lesson_registry[lesson_name] = meta
    meta_path = os.path.join(EXTRACTED_LESSONS_DIR, f"{lesson_name}.json")
    write_json(meta_path, meta)

    return jsonify(meta)


@app.route("/practice-sequence", methods=["POST"])
def practice_sequence():
    """Evaluate a user playing a phrase / sequence of swaras together."""
    data = _get_request_data()
    raw_expected = data.get("expected_swaras") or data.get("sequence") or request.args.get("sequence") or []
    if isinstance(raw_expected, str):
        expected_swaras = [s.strip() for s in raw_expected.replace(",", " ").split() if s.strip()]
    elif isinstance(raw_expected, list):
        expected_swaras = [str(s).strip() for s in raw_expected if str(s).strip()]
    else:
        expected_swaras = ["Sa", "Ri", "Ga", "Ma"]

    if not expected_swaras:
        expected_swaras = ["Sa", "Ri", "Ga", "Ma"]

    sa_arg = request.args.get("sa") or data.get("sa")
    sa_freq = _resolve_sa(sa_arg)

    try:
        duration = float(data.get("duration", 4.0))
    except (TypeError, ValueError):
        duration = 4.0
    duration = max(1.5, min(12.0, duration))

    try:
        audio, sr = _extract_audio_or_record(duration=duration)
    except Exception as exc:
        return jsonify({"error": f"Audio capture failed: {exc}"}), 400

    temp_wav = os.path.join(OUTPUT_DIR, f"seq_{uuid.uuid4().hex[:8]}.wav")
    try:
        import soundfile as sf
        sf.write(temp_wav, audio, sr or SAMPLERATE)
        detection = detect_swaras_from_file(temp_wav, sa_freq=sa_freq)
    finally:
        if os.path.isfile(temp_wav):
            try:
                os.remove(temp_wav)
            except Exception:
                pass

    detected_summary = detection.get("summary") or []
    evaluation = evaluate_performance(detected_summary, expected_swaras)

    matches = []
    for idx, expected in enumerate(expected_swaras):
        matched = False
        det = detected_summary[idx] if idx < len(detected_summary) else None
        if det and det.lower() == expected.lower():
            matched = True
        matches.append({
            "expected": expected,
            "detected": det,
            "matched": matched,
        })

    feedback_msg = evaluation.get("feedback", "Completed")
    if not detected_summary:
        feedback_msg = "No clear violin notes detected. Play closer to the microphone with steady bowing."

    return jsonify({
        "expected": expected_swaras,
        "detected": detected_summary,
        "accuracy": round(evaluation.get("accuracy", 0.0), 1),
        "feedback": feedback_msg,
        "matches": matches,
        "sa": sa_freq,
        "notes_detected_count": len(detected_summary),
    })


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
    payload = _get_request_data()
    raga = payload.get("raga")
    if not raga:
        return jsonify({"error": "Raga is required"}), 400

    ragas_data = load_ragas()
    raga_info = ragas_data.get(raga)
    if not raga_info:
        return jsonify({"error": "Unknown raga"}), 400

    exercise = payload.get("exercise") or raga_info.get("swaras", [])
    if isinstance(exercise, str):
        exercise_str = exercise.strip()
        if exercise_str.startswith("["):
            try:
                exercise = json.loads(exercise_str)
            except Exception:
                exercise = [s.strip() for s in exercise_str.replace(",", " ").split() if s.strip()]
        else:
            exercise = [s.strip() for s in exercise_str.replace(",", " ").split() if s.strip()]
    if not exercise:
        return jsonify({"error": "No exercise provided"}), 400

    sa_freq = _resolve_sa(payload.get("sa"))

    # Use database for sequential practice
    username = get_request_username()
    session_id = payload.get("session_id")
    current = None
    if session_id:
        current = get_session(session_id)
        if not current:
            return jsonify({"error": "Invalid or expired session"}), 400
        if current.get("raga") != raga:
            return jsonify({"error": "Session is for a different raga"}), 400
    else:
        session_id = uuid.uuid4().hex
        current = create_session({
            "session_id": session_id,
            "username": username,
            "start_time": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "raga": raga,
            "exercise": exercise,
            "swaras": exercise,
            "step_index": 0,
            "results": [],
            "attempts": [],
            "status": "active",
        })

    session_id = current["session_id"]
    step_index = current.get("step_index", len(current.get("results", [])))

    if step_index >= len(exercise):
        return jsonify({
            "status": "completed",
            "message": "Raga practice completed",
            "finished": True,
            "total": len(exercise),
            "session_id": session_id,
        })

    target = exercise[step_index]

    # Map target swara to its raga-specific swarasthana variant
    swaras = raga_info.get("swaras") or []
    variants = raga_info.get("variants") or []

    clean_target = target.rstrip("'")
    if target == "Sa'":
        target_label = "Sa'"
        expected_ratio = 2.0
    elif clean_target in swaras:
        idx = swaras.index(clean_target)
        variant = variants[idx] if idx < len(variants) else clean_target
        target_label = f"{variant}'" if target.endswith("'") else variant
        base_ratio = SWARA_VARIANT_RATIOS.get(variant, SWARA_RATIOS.get(clean_target, 1.0))
        expected_ratio = base_ratio * (2.0 if target.endswith("'") else 1.0)
    elif target in SWARA_VARIANT_RATIOS:
        target_label = target
        expected_ratio = SWARA_VARIANT_RATIOS.get(target)
    else:
        target_label = target
        expected_ratio = SWARA_RATIOS.get(target, 1.0)

    try:
        audio, _ = _extract_audio_or_record(duration=2.0)
        pitch, stability_score = realtime_detect_pitch(audio)
    except Exception as exc:
        return jsonify({"error": f"Audio capture failed: {exc}"}), 400

    detected = freq_to_swara(pitch, sa_freq=sa_freq)
    if (target == "Sa'" or (expected_ratio and expected_ratio >= 1.9)) and detected == "Sa" and pitch and pitch >= sa_freq * 1.7:
        detected = "Sa'"
    feedback, confidence = feedback_for_pitch(
        pitch, target, sa_freq=sa_freq, expected_ratio=expected_ratio
    )
    if detected and detected.replace("'", "") not in raga_info.get("swaras", []) and detected != "Sa'":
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
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }

    # More lenient acceptance for raga practice - use same logic as practice-step
    confidence_threshold = 0.35
    confidence_threshold_adjusted = max(0.20, confidence_threshold - 0.15) if correct else confidence_threshold
    # After 2+ retries on same swara, relax further
    retries = sum(1 for a in current.get("attempts", []) if a.get("target") == target)
    if retries >= 2:
        confidence_threshold_adjusted = max(0.10, confidence_threshold_adjusted - 0.1)
    accepted = correct and confidence >= confidence_threshold_adjusted

    results = list(current.get("results", []))
    attempts = list(current.get("attempts", []))
    if accepted:
        results.append(attempt)
    attempts.append(attempt)

    advance = accepted
    next_step_index = step_index + (1 if advance else 0)
    next_target = exercise[next_step_index] if advance and next_step_index < len(exercise) else None
    finished = advance and next_step_index >= len(exercise)

    update_session(
        session_id,
        results=results,
        attempts=attempts,
        step_index=next_step_index,
        status="completed" if finished else "active",
    )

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
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
            decoded = decode_token(token)
            if decoded and decoded.get("username"):
                raw = decoded["username"]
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
            "video_url": courses_module.chapter_video_url(chapter),
            "video_external_url": chapter.get("video_external_url"),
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
    chapter_payload["video_url"] = courses_module.chapter_video_url(chapter)
    if chapter.get("video_external_url"):
        chapter_payload["video_external_url"] = chapter.get("video_external_url")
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
    if not os.path.isfile(courses_module.COURSE_VIDEOS_ZIP):
        for fname in ["chapter1_intro_swaras.mp4", "chapter2_sarali_varisai.mp4", "chapter3_mohanam.mp4"]:
            sp = os.path.join(courses_module.COURSE_VIDEOS_DIR, fname)
            if os.path.isfile(sp):
                return send_from_directory(
                    courses_module.COURSE_VIDEOS_DIR,
                    fname,
                    conditional=True,
                    mimetype=courses_module.video_mimetype(fname),
                )
    valid = {v["entry"] for v in courses_module.list_zip_videos()}
    if entry not in valid:
        return jsonify({"error": "Entry not found in zip"}), 404
    return _stream_zip_entry(entry)


# Stream a single course video directly out of the Course.zip archive.
@app.route("/uploads/zip-video/<int:chapter_id>", methods=["GET"])
def serve_zip_video(chapter_id):
    course = courses_module.load_courses()
    chapter = courses_module.find_chapter(course, chapter_id)
    if chapter:
        ext_url = chapter.get("video_external_url") or chapter.get("video_url")
        if ext_url and (str(ext_url).startswith("http://") or str(ext_url).startswith("https://")):
            return redirect(ext_url, code=302)

    # If Course.zip is not present (e.g. cloud hosting like Render), stream tracked sample chapter videos
    if not os.path.isfile(courses_module.COURSE_VIDEOS_ZIP):
        sample_candidates = [
            f"chapter{chapter_id}_intro_swaras.mp4",
            f"chapter{chapter_id}_sarali_varisai.mp4",
            f"chapter{chapter_id}_mohanam.mp4",
            "chapter1_intro_swaras.mp4",
            "chapter2_sarali_varisai.mp4",
            "chapter3_mohanam.mp4",
        ]
        for candidate in sample_candidates:
            p = os.path.join(courses_module.COURSE_VIDEOS_DIR, candidate)
            if os.path.isfile(p):
                mime = courses_module.video_mimetype(candidate)
                return send_from_directory(
                    courses_module.COURSE_VIDEOS_DIR,
                    candidate,
                    conditional=True,
                    mimetype=mime,
                )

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
    except FileNotFoundError:
        # Fallback to tracked standalone chapter video if zip is missing
        for fname in ["chapter1_intro_swaras.mp4", "chapter2_sarali_varisai.mp4", "chapter3_mohanam.mp4"]:
            sp = os.path.join(courses_module.COURSE_VIDEOS_DIR, fname)
            if os.path.isfile(sp):
                return send_from_directory(
                    courses_module.COURSE_VIDEOS_DIR,
                    fname,
                    conditional=True,
                    mimetype=courses_module.video_mimetype(fname),
                )
        return jsonify({"error": "Video file not found"}), 404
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
    sample = file.read(64)
    file.seek(0)
    if not validate_file_content(sample, file.filename):
        return jsonify({"error": "File content does not match its declared type"}), 400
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


@app.route("/admin/cleanup-temp", methods=["POST"])
@admin_required
def admin_cleanup_temp():
    deleted = cleanup_temporary_files(OUTPUT_DIR, max_age_seconds=86400)
    return jsonify({"deleted_count": deleted, "message": f"Purged {deleted} temporary files."})


def save_progress(progress):
    courses_module.save_progress(progress)


if __name__ == "__main__":
    print("[startup] Pre-warming chat index in background...")
    start_chat_build(force_rebuild=False)
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False, threaded=True)
