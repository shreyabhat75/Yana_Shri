import numpy as np

from utils import SWARA_RATIOS, SA_FREQ


def freq_to_swara(freq, sa_freq=SA_FREQ):
    """Map a frequency to the closest Indian swara using ratio matching."""
    if freq is None or np.isnan(freq) or freq <= 0:
        return None

    ratio = freq / sa_freq
    closest_note = None
    min_diff = float("inf")

    for note, target_ratio in SWARA_RATIOS.items():
        diff = abs(ratio - target_ratio)
        if diff < min_diff:
            min_diff = diff
            closest_note = note

    return closest_note


def pitch_to_swaras(pitch_values, sa_freq=SA_FREQ):
    """Convert a list/array of pitch values to swara labels."""
    return [freq_to_swara(p, sa_freq=sa_freq) for p in pitch_values]
