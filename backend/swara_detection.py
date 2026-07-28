import numpy as np
import librosa

from utils import SWARA_RATIOS, SA_FREQ


def _equal_temp_ratios(base_freq=220.0):
    steps_per_octave = 12
    swara_steps = {"Sa": 0, "Ri": 2, "Ga": 4, "Ma": 5, "Pa": 7, "Dha": 9, "Ni": 11}
    return {
        name: 2 ** (steps / steps_per_octave)
        for name, steps in swara_steps.items()
    }


ET_RATIOS = _equal_temp_ratios()


def freq_to_swara(freq, sa_freq=SA_FREQ, use_equal_temp=False, with_octave=False):
    """Map a frequency to the closest Indian swara using ratio matching.

    If use_equal_temp=True, uses 12-TET ratios instead of Just Intonation.
    If with_octave=True, returns (swara, octave) tuple.
    """
    if freq is None or np.isnan(freq) or freq <= 0:
        return None if not with_octave else (None, None)

    ratios = ET_RATIOS if use_equal_temp else SWARA_RATIOS
    raw_ratio = freq / sa_freq

    closest_note = None
    min_diff = float("inf")
    best_ratio = 1.0
    for note, target_ratio in ratios.items():
        diff = abs(raw_ratio - target_ratio)
        if diff < min_diff:
            min_diff = diff
            closest_note = note
            best_ratio = target_ratio

    if with_octave:
        octave = int(round(np.log2(raw_ratio / best_ratio))) if best_ratio > 0 else 0
        return closest_note, octave
    return closest_note


def pitch_to_swaras(pitch_values, sa_freq=SA_FREQ, allowed_swaras=None, use_equal_temp=False):
    """Convert a list/array of pitch values to swara labels."""
    swaras = [freq_to_swara(p, sa_freq=sa_freq, use_equal_temp=use_equal_temp) for p in pitch_values]
    if not allowed_swaras:
        return swaras
    allowed = set(allowed_swaras)
    return [s if s in allowed else None for s in swaras]


def noise_gate(pitch_values, energy_values, threshold=0.02):
    """Zero out pitch values where energy is below threshold (noise gate)."""
    pitch_values = np.asarray(pitch_values)
    energy_values = np.asarray(energy_values)
    mask = energy_values < threshold
    pitch_values = pitch_values.copy()
    pitch_values[mask] = np.nan
    return pitch_values


def _hz_to_note_name(freq):
    """Best-effort note name like 'A3' for a given frequency."""
    if freq is None or np.isnan(freq) or freq <= 0:
        return None
    try:
        return librosa.hz_to_note(freq, octave=True)
    except Exception:
        return None


def detect_sa(
    audio,
    sr,
    fmin=80.0,
    fmax=1000.0,
    min_stability=0.6,
    rms_threshold=0.05,
):
    """Detect the tonic (Sa) from a sustained-note recording.

    Returns a dict with:
      - sa_freq: estimated tonic in Hz (median of confident, in-range pitches)
      - stability: 0..1 (1 = perfectly steady)
      - note_name: e.g. 'A3'
      - valid_frames: number of frames that contributed to the estimate
      - total_frames: total frames in the analysis
      - fallback: True if no usable pitch was found and we returned the default
    """
    if audio is None or len(audio) == 0:
        return {
            "sa_freq": SA_FREQ,
            "stability": 0.0,
            "note_name": _hz_to_note_name(SA_FREQ),
            "valid_frames": 0,
            "total_frames": 0,
            "fallback": True,
            "reason": "empty",
        }

    fmin = float(max(20.0, fmin))
    fmax = float(max(fmin + 10.0, fmax))
    signal = np.asarray(audio, dtype=np.float32)

    rms = float(np.sqrt(np.mean(np.square(signal)))) if signal.size else 0.0
    if rms < rms_threshold:
        return {
            "sa_freq": SA_FREQ,
            "stability": 0.0,
            "note_name": _hz_to_note_name(SA_FREQ),
            "valid_frames": 0,
            "total_frames": 0,
            "fallback": True,
            "reason": "silent",
            "rms": round(rms, 5),
        }

    pitch = librosa.yin(
        signal,
        fmin=fmin,
        fmax=fmax,
        sr=sr,
    )

    cleaned = pitch[~np.isnan(pitch)]
    cleaned = cleaned[(cleaned >= fmin) & (cleaned <= fmax)]

    total_frames = int(len(pitch))
    valid_frames = int(len(cleaned))

    if valid_frames < 4:
        return {
            "sa_freq": SA_FREQ,
            "stability": 0.0,
            "note_name": _hz_to_note_name(SA_FREQ),
            "valid_frames": valid_frames,
            "total_frames": total_frames,
            "fallback": True,
            "reason": "no_pitch",
            "rms": round(rms, 5),
        }

    sa_freq = float(np.median(cleaned))
    stability = float(max(0.0, 1.0 - (np.std(cleaned) / max(1e-6, sa_freq))))

    return {
        "sa_freq": sa_freq,
        "stability": round(min(1.0, stability), 3),
        "note_name": _hz_to_note_name(sa_freq),
        "valid_frames": valid_frames,
        "total_frames": total_frames,
        "fallback": False,
        "low_stability": stability < min_stability,
        "rms": round(rms, 5),
    }
