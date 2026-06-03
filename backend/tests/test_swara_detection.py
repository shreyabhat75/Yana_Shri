"""Tests for swara_detection: golden pitch -> swara table."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.swara_detection import freq_to_swara, pitch_to_swaras
from backend.utils import SA_FREQ, SWARA_RATIOS


@pytest.mark.parametrize(
    "swara, ratio",
    list(SWARA_RATIOS.items()),
)
def test_freq_to_swara_exact(swara, ratio):
    pitch = SA_FREQ * ratio
    assert freq_to_swara(pitch, sa_freq=SA_FREQ) == swara


def test_freq_to_swara_off_sa():
    assert freq_to_swara(SA_FREQ * 1.05, sa_freq=SA_FREQ) == "Sa"


def test_freq_to_swara_invalid():
    assert freq_to_swara(None) is None
    assert freq_to_swara(float("nan")) is None
    assert freq_to_swara(0) is None


def test_pitch_to_swaras_allowed_filter():
    pitch = [SA_FREQ * SWARA_RATIOS["Pa"]]
    assert pitch_to_swaras(pitch, allowed_swaras=["Sa", "Ri"]) == [None]
    assert pitch_to_swaras(pitch, allowed_swaras=["Sa", "Ri", "Ga", "Ma", "Pa"]) == ["Pa"]
