import os
import io
import base64
import numpy as np
import librosa
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from moviepy import VideoFileClip

from utils import ensure_dir


def extract_audio(video_path, output_audio_path, overwrite=True):
    """Extract audio track from a video file."""
    if not overwrite and os.path.isfile(output_audio_path):
        return output_audio_path

    ensure_dir(os.path.dirname(output_audio_path))

    with VideoFileClip(video_path) as video:
        if video.audio is None:
            raise ValueError("Video contains no audio track")
        video.audio.write_audiofile(output_audio_path, logger=None)

    return output_audio_path


def load_audio_from_bytes(data, sr=22050):
    """Load an in-memory audio payload (bytes, bytearray, or base64 str) as mono float32."""
    if data is None:
        raise ValueError("Audio data is None")

    if isinstance(data, str):
        data = data.strip()
        if not data:
            raise ValueError("Audio base64 string is empty")
        if "," in data:
            data = data.split(",", 1)[1]
        raw_bytes = base64.b64decode(data)
    elif isinstance(data, (bytes, bytearray)):
        raw_bytes = bytes(data)
    elif hasattr(data, "read"):
        raw_bytes = data.read()
    else:
        raise ValueError(f"Unsupported audio data type: {type(data)}")

    if not raw_bytes:
        raise ValueError("Audio data is empty")

    buf = io.BytesIO(raw_bytes)
    try:
        y, sample_rate = librosa.load(buf, sr=sr, mono=True)
    except Exception as exc:
        buf.seek(0)
        try:
            import soundfile as sf
            y, file_sr = sf.read(buf, dtype="float32")
            if y.ndim > 1:
                y = np.mean(y, axis=1)
            if sr is not None and file_sr != sr:
                y = librosa.resample(y, orig_sr=file_sr, target_sr=sr)
                sample_rate = sr
            else:
                sample_rate = file_sr
        except Exception:
            raise ValueError(f"Could not decode audio payload: {exc}")

    if y is None or len(y) == 0:
        raise ValueError("Decoded audio signal is empty")

    return y.astype(np.float32), sample_rate


def extract_audio_from_request(req, sr=22050):
    """
    Extracts and decodes audio array from Flask request.
    Supports:
      1. Multipart file ('audio', 'file')
      2. Form field ('audio_base64', 'audio')
      3. JSON body ('audio_base64', 'audio', 'audio_data')
      4. Raw audio bytes in request body
    Returns:
      (audio_array, sample_rate) or (None, None) if no audio was sent.
    """
    if req.files:
        for key in ("audio", "file", "sound", "recording"):
            if key in req.files:
                file_obj = req.files[key]
                if file_obj and file_obj.filename:
                    return load_audio_from_bytes(file_obj.read(), sr=sr)

    json_data = req.get_json(silent=True)
    if isinstance(json_data, dict):
        for key in ("audio_base64", "audio", "audio_data", "sound_base64"):
            if key in json_data and json_data[key]:
                return load_audio_from_bytes(json_data[key], sr=sr)

    if req.form:
        for key in ("audio_base64", "audio", "audio_data"):
            if key in req.form and req.form[key]:
                return load_audio_from_bytes(req.form[key], sr=sr)

    content_type = (req.content_type or "").lower()
    if (content_type.startswith("audio/") or content_type == "application/octet-stream") and req.data:
        return load_audio_from_bytes(req.data, sr=sr)

    return None, None


def load_audio(audio_path, sr=22050):
    """Load an audio file as mono signal."""
    # Native-rate PCM needs neither a resampler nor its just-in-time compilation.
    import soundfile as sf
    try:
        with sf.SoundFile(audio_path) as audio:
            if sr is None or audio.samplerate == sr:
                y = audio.read(dtype="float32", always_2d=True).mean(axis=1)
                if y.size == 0:
                    raise ValueError("Audio file is empty")
                return y, audio.samplerate
    except (OSError, RuntimeError):
        pass  # Let librosa try its other decoders.
    y, sample_rate = librosa.load(audio_path, sr=sr, mono=True)
    if y is None or len(y) == 0:
        raise ValueError("Audio file is empty")
    return y, sample_rate


def detect_reference_tones(y, sr, hop_length=512):
    """Estimate clear single-frequency notes without starting the pYIN tracker.

    Only use this for short, nearly sinusoidal recordings. Return None for
    richer timbres, vibrato, background noise or insufficient evidence.
    """
    size = 2048
    if len(y) < size or len(y) > 30 * sr:
        return None
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y, size // 2), size)[::hop_length]
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    voiced = rms >= max(0.005, 0.04 * rms.max())
    pitch = np.full(len(frames), np.nan)
    if not voiced.any():
        return pitch

    window = np.hanning(size + 1)[:-1]
    spectrum = np.abs(np.fft.rfft(frames[voiced] * window, axis=1))
    peak = spectrum.argmax(axis=1).clip(1, spectrum.shape[1] - 2)
    left, center, right = np.take_along_axis(spectrum, peak[:, None] + [-1, 0, 1], axis=1).T
    # Interpolate the central peak of a Hann-windowed tone between FFT bins.
    offset = 2 * (right - left) / np.maximum(left + 2 * center + right, 1e-12)
    hz = (peak + offset) * sr / size
    peak_power = left ** 2 + center ** 2 + right ** 2
    total_power = np.sum(spectrum ** 2, axis=1)
    clear = (peak_power >= 0.95 * total_power) & (hz >= 130.81) & (hz <= 1046.50)
    # Allow brief attacks and releases, never force an ambiguous clip down this path.
    if clear.mean() < 0.8:
        return None
    pitch[voiced] = np.where(clear, hz, np.nan)
    return pitch


def detect_pitch(y, sr, fmin="C3", fmax="C6", hop_length=512):
    """Detect pitch values using pyin with probabilistic tracking and silence masking.
    Falls back gracefully to librosa.yin with adaptive noise gating if pyin fails.
    """
    min_hz = float(librosa.note_to_hz(fmin) if isinstance(fmin, str) else fmin)
    max_hz = float(librosa.note_to_hz(fmax) if isinstance(fmax, str) else fmax)
    min_hz = max(65.0, min_hz)
    max_hz = min(1500.0, max_hz)

    rms = librosa.feature.rms(y=y, hop_length=hop_length)[0]
    max_rms = float(np.max(rms)) if len(rms) > 0 else 0.0
    silence_thresh = max(0.005, max_rms * 0.04)

    try:
        f0, voiced_flag, _ = librosa.pyin(
            y,
            fmin=min_hz,
            fmax=max_hz,
            sr=sr,
            hop_length=hop_length,
        )
        if len(rms) != len(f0):
            rms_interp = np.interp(np.linspace(0, 1, len(f0)), np.linspace(0, 1, len(rms)), rms)
        else:
            rms_interp = rms
        pitch = np.where(voiced_flag & (rms_interp >= silence_thresh), f0, np.nan)
        return pitch
    except Exception:
        pitch = librosa.yin(
            y,
            fmin=min_hz,
            fmax=max_hz,
            sr=sr,
            hop_length=hop_length,
            trough_threshold=0.15,
        )
        if len(rms) != len(pitch):
            rms_interp = np.interp(np.linspace(0, 1, len(pitch)), np.linspace(0, 1, len(rms)), rms)
        else:
            rms_interp = rms
        pitch = np.where(rms_interp >= silence_thresh, pitch, np.nan)
        return pitch


def segment_notes(pitch, times, hop_length=512, sr=22050, min_note_duration=0.18):
    """Segment continuous pitch contour into discrete note events.
    Handles both staccato/bow-lift (silence between notes) and legato transitions
    (pitch step changes > 110 cents). Filters out noise blips shorter than min_note_duration.
    """
    min_frames = max(3, int(min_note_duration * sr / hop_length))
    notes = []
    curr_frames = []

    for t, p in zip(times, pitch):
        if p is None or np.isnan(p) or p <= 0:
            if len(curr_frames) >= min_frames:
                notes.append(curr_frames)
            curr_frames = []
            continue

        if not curr_frames:
            curr_frames.append((t, p))
        else:
            med_p = np.median([x[1] for x in curr_frames])
            cents_diff = abs(1200.0 * np.log2(p / med_p))
            if cents_diff > 110.0:  # step to new note (> semitone)
                if len(curr_frames) >= min_frames:
                    notes.append(curr_frames)
                curr_frames = [(t, p)]
            else:
                curr_frames.append((t, p))

    if len(curr_frames) >= min_frames:
        notes.append(curr_frames)

    return notes




def smooth_pitch(pitch_values, window_size=5):
    """Smooth pitch values with a simple moving average."""
    if window_size <= 1:
        return pitch_values

    kernel = np.ones(window_size, dtype=np.float32) / float(window_size)
    masked = np.nan_to_num(pitch_values, nan=0.0)
    smoothed = np.convolve(masked, kernel, mode="same")
    smoothed[np.isnan(pitch_values)] = np.nan
    return smoothed


def summarize_swaras(swaras, min_run=3):
    """Condense consecutive swaras into a simplified sequence.

    Only runs of at least ``min_run`` frames survive, so one-frame
    label flicker never reaches the UI.
    """
    cleaned = [s for s in swaras if s]
    if not cleaned:
        return []

    summary = []
    last = cleaned[0]
    run = 1
    for swara in cleaned[1:]:
        if swara == last:
            run += 1
        else:
            if run >= min_run and (not summary or summary[-1] != last):
                summary.append(last)
            last = swara
            run = 1

    if run >= min_run and (not summary or summary[-1] != last):
        summary.append(last)

    return summary


def detect_onsets(y, sr, backtrack=False):
    """Detect note onset times using spectral flux."""
    onset_frames = librosa.onset.onset_detect(y=y, sr=sr, backtrack=backtrack)
    return librosa.frames_to_time(onset_frames, sr=sr)


def segment_by_onset(pitch_values, times, onset_times):
    """Split pitch values into segments based on onset times."""
    segments = []
    start_idx = 0
    for onset in onset_times:
        end_idx = np.searchsorted(times, onset)
        if end_idx > start_idx:
            segments.append(pitch_values[start_idx:end_idx])
        start_idx = end_idx
    if start_idx < len(pitch_values):
        segments.append(pitch_values[start_idx:])
    return segments


def energy_per_frame(y, hop_length=512):
    """Compute RMS energy per frame for noise gating."""
    return librosa.feature.rms(y=y, hop_length=hop_length)[0]


def save_pitch_plot(pitch_values, sr, sa_freq, output_path):
    """Save a pitch contour plot to disk."""
    ensure_dir(os.path.dirname(output_path))

    times = np.arange(len(pitch_values)) * 512 / sr
    plt.figure(figsize=(12, 4))
    plt.plot(times, pitch_values, color="#1f3b4d", linewidth=1)
    plt.axhline(sa_freq, color="#c75300", linestyle="--", label="Sa")
    plt.xlabel("Time (s)")
    plt.ylabel("Frequency (Hz)")
    plt.title("Pitch Contour")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
    return output_path
