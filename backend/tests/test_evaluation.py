"""Tests for evaluation: DTW distance + accuracy/feedback thresholds."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.evaluation import dtw_distance, evaluate_performance, swara_to_index
from backend.utils import SWARA_RATIOS


def test_dtw_identical_is_zero():
    seq = [1, 2, 3, 4]
    distance, _ = dtw_distance(seq, seq)
    assert distance == 0.0


def test_dtw_offset_by_one_is_small():
    seq = [1, 2, 3, 4]
    distance, _ = dtw_distance(seq, [1, 2, 3, 4, 5])
    assert 0 < distance < 5


def test_dtw_empty_returns_inf():
    distance, matrix = dtw_distance([], [1, 2])
    assert distance == float("inf")
    assert matrix is None


def test_swara_to_index_lookup():
    assert swara_to_index("Sa") == 0
    assert swara_to_index(list(SWARA_RATIOS.keys())[-1]) == len(SWARA_RATIOS) - 1
    assert swara_to_index("DoesNotExist") == -1


def test_evaluate_perfect_match():
    swaras = list(SWARA_RATIOS.keys())
    result = evaluate_performance(swaras, swaras)
    assert result["accuracy"] == 100.0
    assert result["feedback"] == "Excellent"


def test_evaluate_partial_match():
    detected = ["Sa", "Ri", "Ga"]
    expected = ["Sa", "Ri", "Ga", "Ma", "Pa"]
    result = evaluate_performance(detected, expected)
    assert 0 < result["accuracy"] < 100.0
    assert result["feedback"] in ("Excellent", "Good", "Needs Practice", "Poor")


def test_evaluate_empty_pitch():
    result = evaluate_performance([], ["Sa", "Ri"])
    assert result["accuracy"] == 0.0
    assert result["feedback"] == "No detectable pitch"
