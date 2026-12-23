"""Tests for swara_detection: golden pitch -> swara table."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.swara_detection import freq_to_swara, freq_to_swarasthana, pitch_to_swaras
from backend.utils import SA_FREQ, SWARA_RATIOS


@pytest.mark.parametrize(
    "swara, ratio",
    [(name, ratio) for name, ratio in SWARA_RATIOS.items() if name != "Sa'"],
)
def test_freq_to_swara_exact(swara, ratio):
    pitch = SA_FREQ * ratio
    assert freq_to_swara(pitch, sa_freq=SA_FREQ) == swara


def test_freq_to_swara_off_sa():
    assert freq_to_swara(SA_FREQ * 1.05, sa_freq=SA_FREQ) == "Sa"


def test_freq_to_swara_octave_folding():
    # Notes outside the base octave map to the correct swara.
    assert freq_to_swara(SA_FREQ * 2.0, sa_freq=SA_FREQ) == "Sa"
    assert freq_to_swara(SA_FREQ * 4.0, sa_freq=SA_FREQ) == "Sa"
    assert freq_to_swara(SA_FREQ * 3.0, sa_freq=SA_FREQ) == "Pa"
    assert freq_to_swara(SA_FREQ * 4.5, sa_freq=SA_FREQ) == "Ri"
    assert freq_to_swara(SA_FREQ * 0.5, sa_freq=SA_FREQ) == "Sa"
    assert freq_to_swara(SA_FREQ * 0.75, sa_freq=SA_FREQ) == "Pa"


@pytest.mark.parametrize("octave", [-1, 0, 1])
@pytest.mark.parametrize("delta", [-0.001, 0.0, 0.001])
def test_sa_target_uses_nearest_octave(octave, delta):
    target = 220 * 2 ** octave
    note = freq_to_swarasthana(target + delta, sa_freq=220)
    assert note["swara"] == "Sa"
    assert note["octave"] == octave
    assert note["exact_freq"] == target
    assert freq_to_swara(target + delta, sa_freq=220, with_octave=True) == ("Sa", octave)


def test_freq_to_swara_invalid():
    assert freq_to_swara(None) is None
    assert freq_to_swara(float("nan")) is None
    assert freq_to_swara(0) is None


def test_pitch_to_swaras_allowed_filter():
    pitch = [SA_FREQ * SWARA_RATIOS["Pa"]]
    assert pitch_to_swaras(pitch, allowed_swaras=["Sa", "Ri"]) == [None]
    assert pitch_to_swaras(pitch, allowed_swaras=["Sa", "Ri", "Ga", "Ma", "Pa"]) == ["Pa"]
