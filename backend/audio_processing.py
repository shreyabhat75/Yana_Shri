import os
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


def load_audio(audio_path, sr=22050):
    """Load an audio file as mono signal."""
    y, sample_rate = librosa.load(audio_path, sr=sr, mono=True)
    if y is None or len(y) == 0:
        raise ValueError("Audio file is empty")
    return y, sample_rate


def detect_pitch(y, sr, fmin="C2", fmax="C7"):
    """Detect pitch values using the YIN algorithm."""
    pitch = librosa.yin(
        y,
        fmin=librosa.note_to_hz(fmin),
        fmax=librosa.note_to_hz(fmax),
    )
    pitch = np.where(pitch > 0, pitch, np.nan)
    return pitch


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

    times = librosa.times_like(pitch_values, sr=sr)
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
