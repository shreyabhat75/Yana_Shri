import numpy as np
import librosa

from utils import SWARA_RATIOS, SA_FREQ, SWARA_VARIANT_RATIOS, SWARASTHANA_DETAILS


def _equal_temp_ratios(base_freq=220.0):
    steps_per_octave = 12
    swara_steps = {"Sa": 0, "Ri": 2, "Ga": 4, "Ma": 5, "Pa": 7, "Dha": 9, "Ni": 11}
    return {
        name: 2 ** (steps / steps_per_octave)
        for name, steps in swara_steps.items()
    }


ET_RATIOS = _equal_temp_ratios()


def freq_to_swara(freq, sa_freq=SA_FREQ, use_equal_temp=False, with_octave=False):
    """Map a frequency to the closest Indian swara using circular cents matching.

    The ratio is octave-folded into [1, 2) first, and the distance is measured
    in musical cents on the 1200-cent octave cycle to ensure uniform perceptual
    accuracy across all octaves.
    """
    if freq is None or np.isnan(freq) or freq <= 0:
        return None if not with_octave else (None, None)

    ratios = ET_RATIOS if use_equal_temp else SWARA_RATIOS
    raw_ratio = float(freq) / float(sa_freq)
    if raw_ratio <= 0:
        return None if not with_octave else (None, None)

    # Octave folding: bring the ratio into [1, 2)
    octave_shift = int(np.floor(np.log2(raw_ratio)))
    folded_ratio = raw_ratio / (2.0 ** octave_shift)

    cents = 1200.0 * np.log2(max(1e-6, folded_ratio))

    closest_note = None
    min_cents_diff = float("inf")
    best_ratio = 1.0

    for note, target_ratio in ratios.items():
        target_cents = 1200.0 * np.log2(target_ratio)
        diff = abs(cents - target_cents)
        diff = min(diff, 1200.0 - diff)
        if diff < min_cents_diff:
            min_cents_diff = diff
            closest_note = note
            best_ratio = target_ratio

    if with_octave:
        # Choose the register relative to the matched note. A slightly flat Sa
        # is still in the same register as the tonic.
        octave = int(round(np.log2(raw_ratio / best_ratio)))
        if closest_note == "Sa'":
            octave += 1
            closest_note = "Sa"
        return closest_note, octave

    if closest_note == "Sa'":
        return "Sa"
    return closest_note


def freq_to_swarasthana(freq, sa_freq=SA_FREQ, allowed_variants=None):
    """Map a frequency to the closest Carnatic Swarasthana with cents deviation and technique."""
    if freq is None or np.isnan(freq) or freq <= 0:
        return None

    raw_ratio = float(freq) / float(sa_freq)
    if raw_ratio <= 0:
        return None

    octave_shift = int(np.floor(np.log2(raw_ratio)))
    folded_ratio = raw_ratio / (2.0 ** octave_shift)
    cents = 1200.0 * np.log2(max(1e-6, folded_ratio))

    ratios_to_search = SWARA_VARIANT_RATIOS
    if allowed_variants:
        filtered = {k: v for k, v in SWARA_VARIANT_RATIOS.items() if k in allowed_variants}
        if filtered:
            ratios_to_search = filtered

    closest_var = None
    min_cents_diff = float("inf")
    signed_diff = 0.0

    for var_name, target_ratio in ratios_to_search.items():
        target_cents = 1200.0 * np.log2(target_ratio)
        diff = cents - target_cents
        if diff > 600:
            diff -= 1200
        elif diff < -600:
            diff += 1200
        abs_diff = abs(diff)
        if abs_diff < min_cents_diff:
            min_cents_diff = abs_diff
            signed_diff = diff
            closest_var = var_name

    if not closest_var:
        return None

    if closest_var == "Sa'" and "Sa" in ratios_to_search:
        closest_var = "Sa"
    details = SWARASTHANA_DETAILS.get(closest_var, {})
    exact_ratio = SWARA_VARIANT_RATIOS.get(closest_var, 1.0)
    # The cents comparison wraps at the octave, so the target frequency
    # must use the nearest occurrence of this variant, too.
    octave_shift = int(round(np.log2(raw_ratio / exact_ratio)))
    exact_freq = float(sa_freq) * exact_ratio * (2.0 ** octave_shift)

    base_swara = details.get("swara", closest_var.rstrip("123"))
    if closest_var == "Sa'":
        base_swara = "Sa"

    return {
        "variant": closest_var,
        "swara": base_swara,
        "code": details.get("code", closest_var),
        "name": details.get("name", closest_var),
        "cents_offset": round(signed_diff, 1),
        "exact_freq": round(exact_freq, 1),
        "detected_freq": round(float(freq), 1),
        "western": _hz_to_note_name(exact_freq) or details.get("western", ""),
        "technique": details.get("technique", ""),
        "gamaka": details.get("gamaka", ""),
        "ratio_str": f"{details.get('ratio', exact_ratio):.3f}",
        "octave": octave_shift,
    }


def pitch_to_swaras(pitch_values, sa_freq=SA_FREQ, allowed_swaras=None, use_equal_temp=False, raga_variants=None):
    """Convert a list/array of pitch values to swara labels."""
    if raga_variants:
        swaras = []
        for p in pitch_values:
            info = freq_to_swarasthana(p, sa_freq=sa_freq, allowed_variants=raga_variants)
            swaras.append(info["swara"] if info else None)
    else:
        swaras = [freq_to_swara(p, sa_freq=sa_freq, use_equal_temp=use_equal_temp) for p in pitch_values]
    if not allowed_swaras:
        return swaras
    allowed = set(allowed_swaras)
    return [s if s in allowed else None for s in swaras]


def smooth_labels(labels, window=11):
    """Suppress single-frame label flicker with a majority vote filter.

    Unvoiced frames (None) are left untouched so silence stays silence.
    """
    if window < 3 or not labels:
        return list(labels)
    half = window // 2
    out = list(labels)
    n = len(labels)
    for i, label in enumerate(labels):
        if label is None:
            continue
        lo = max(0, i - half)
        hi = min(n, i + half + 1)
        win = [l for l in labels[lo:hi] if l]
        if len(win) < 3:
            continue
        counts = {}
        for l in win:
            counts[l] = counts.get(l, 0) + 1
        best_label, best_count = max(counts.items(), key=lambda kv: kv[1])
        if best_count * 2 >= len(win):
            out[i] = best_label
    return out


def noise_gate(pitch_values, energy_values, threshold=0.01):
    """Zero out pitch values where energy is below adaptive threshold."""
    pitch_values = np.asarray(pitch_values, dtype=float).copy()
    energy_values = np.asarray(energy_values, dtype=float)
    min_len = min(len(pitch_values), len(energy_values))
    if min_len == 0:
        return pitch_values
    
    max_energy = np.max(energy_values[:min_len]) if min_len > 0 else 0.0
    if max_energy > 0:
        eff_thresh = max(0.005, min(threshold, max_energy * 0.05))
    else:
        eff_thresh = threshold

    mask = energy_values[:min_len] < eff_thresh
    pitch_values[:min_len][mask] = np.nan
    return pitch_values



JI_GRID = np.array(sorted(SWARA_RATIOS.values()))


def estimate_tonic(pitch_values, min_frames=10, max_fit_error=60.0):
    """Estimate the tonic (Sa) from a recorded pitch contour.

    Strategy:
    1. Collect confident voiced frames and build a log-spaced pitch histogram.
    2. Extract top energy peaks as candidate tonics, folding octave duplicates.
    3. Measure circular cents fit error against the Just Intonation scale grid.
    4. Fold the candidate into the natural Carnatic violin tonic register [130, 275] Hz.
    """
    v = np.asarray(pitch_values, dtype=float)
    v = v[~np.isnan(v)]
    v = v[(v >= 65.0) & (v <= 1500.0)]
    if v.size < min_frames:
        return None

    # Log-spaced histogram across violin pitch range
    edges = np.geomspace(80.0, 1200.0, 97)
    hist, edges = np.histogram(v, bins=edges)
    kernel = np.array([1.0, 2.0, 3.0, 2.0, 1.0])
    hist = np.convolve(hist, kernel / kernel.sum(), mode="same")

    top_idx = np.argsort(hist)[::-1][:8]
    raw_candidates = []
    for idx in top_idx:
        if hist[idx] <= 0:
            continue
        center = float(np.sqrt(edges[idx] * edges[idx + 1]))
        raw_candidates.append(center)
    if not raw_candidates:
        return None

    # Fold candidates to Carnatic violin tonic register [120, 285] Hz
    candidates = []
    for c in raw_candidates:
        fc = c
        while fc > 285.0:
            fc /= 2.0
        while fc < 120.0:
            fc *= 2.0
        if not any(abs(fc - existing) < 4.0 for existing in candidates):
            candidates.append(fc)

    sample = v if v.size <= 3000 else np.random.default_rng(0).choice(v, 3000, replace=False)

    best_tonic = None
    best_err = float("inf")
    scored = []
    for candidate in candidates:
        ratio = sample / candidate
        ratio = ratio / (2.0 ** np.floor(np.log2(np.maximum(1e-6, ratio))))
        cents = 1200.0 * np.log2(np.maximum(1e-6, ratio[:, None] / JI_GRID[None, :]))
        cents_circ = np.abs(cents) % 1200.0
        cents_circ = np.minimum(cents_circ, 1200.0 - cents_circ)
        err = float(np.median(np.min(cents_circ, axis=1)))
        scored.append((err, candidate))
        if err < best_err:
            best_err = err
            best_tonic = candidate

    if best_tonic is None or best_err > max_fit_error:
        return None

    # Check for fifth (Pa / 1.5x) ambiguity:
    # If best candidate has a counterpart at ~candidate / 1.5 that is also in scored with similar error,
    # the lower tonic is the true fundamental Sa.
    for err, c in scored:
        if err <= best_err + 6.0 and abs(best_tonic / 1.5 - c) < 6.0:
            best_tonic = c
            break

    return float(round(best_tonic, 1))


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
    min_stability=0.4,
    rms_threshold=0.001,
    target_peak=0.5,
):
    """Detect the tonic (Sa) from a sustained-note recording.

    Returns a dict with:
      - sa_freq: estimated tonic in Hz (median of confident, in-range pitches)
      - stability: 0..1 (1 = perfectly steady)
      - note_name: e.g. 'A3'
      - valid_frames: number of frames that contributed to the estimate
      - total_frames: total frames in the analysis
      - fallback: True if no usable pitch was found and we returned the default

    The RMS threshold is intentionally low (0.001) because laptop mics
    typically deliver 0.001-0.05 RMS even with a violin close to the mic.
    We also apply automatic gain so a quiet signal can still drive YIN.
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
    peak = float(np.max(np.abs(signal))) if signal.size else 0.0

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
            "peak": round(peak, 5),
        }

    # Automatic gain: if peak is below target, amplify proportionally so
    # YIN's difference function has a strong signal. Cap the gain so we
    # don't blow up pure noise.
    if peak > 0 and peak < target_peak:
        gain = min(target_peak / peak, 50.0)
        signal = signal * gain
        rms = float(np.sqrt(np.mean(np.square(signal))))
        peak = float(np.max(np.abs(signal)))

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

    if valid_frames < 2:
        return {
            "sa_freq": SA_FREQ,
            "stability": 0.0,
            "note_name": _hz_to_note_name(SA_FREQ),
            "valid_frames": valid_frames,
            "total_frames": total_frames,
            "fallback": True,
            "reason": "no_pitch",
            "rms": round(rms, 5),
            "peak": round(peak, 5),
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
        "peak": round(peak, 5),
    }
