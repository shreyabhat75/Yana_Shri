import numpy as np

from utils import SWARA_RATIOS, SWARA_ORDER

SWARA_INDEX = {name: idx for idx, name in enumerate(SWARA_ORDER)}


def swara_to_index(swara):
    return SWARA_INDEX.get(swara, -1)


def swara_to_cents(swara):
    if swara not in SWARA_RATIOS:
        return 0.0
    return 1200.0 * np.log2(SWARA_RATIOS[swara])


def dtw_distance(seq_a, seq_b, use_cents=False):
    """Compute DTW distance between two numeric sequences.
    If use_cents=True, uses perceptual cents distance instead of index diff.
    """
    if len(seq_a) == 0 or len(seq_b) == 0:
        return float("inf"), None

    first_a = seq_a[0] if seq_a else None
    if isinstance(first_a, (int, float)):
        a = np.array(seq_a, dtype=np.float64)
        b = np.array(seq_b, dtype=np.float64)
    elif use_cents:
        a = np.array([swara_to_cents(s) for s in seq_a], dtype=np.float64)
        b = np.array([swara_to_cents(s) for s in seq_b], dtype=np.float64)
    else:
        a = np.array([swara_to_index(s) for s in seq_a], dtype=np.float64)
        b = np.array([swara_to_index(s) for s in seq_b], dtype=np.float64)

    cost = np.abs(a[:, None] - b[None, :])
    dtw = np.zeros_like(cost)
    dtw[0, 0] = cost[0, 0]

    for i in range(1, len(a)):
        dtw[i, 0] = cost[i, 0] + dtw[i - 1, 0]

    for j in range(1, len(b)):
        dtw[0, j] = cost[0, j] + dtw[0, j - 1]

    for i in range(1, len(a)):
        for j in range(1, len(b)):
            dtw[i, j] = cost[i, j] + min(
                dtw[i - 1, j],
                dtw[i, j - 1],
                dtw[i - 1, j - 1],
            )

    return float(dtw[-1, -1]), dtw


def evaluate_performance(detected_swaras, expected_swaras, use_cents=False):
    """Return alignment cost, accuracy score, and a feedback label."""
    detected_numeric = [swara_to_index(s) for s in detected_swaras if s is not None]
    expected_numeric = [swara_to_index(s) for s in expected_swaras if s is not None]

    distance, _ = dtw_distance(detected_numeric, expected_numeric, use_cents=use_cents)

    if not np.isfinite(distance):
        return {
            "alignment_cost": None,
            "accuracy": 0.0,
            "feedback": "No detectable pitch",
        }

    max_steps = max(1, len(detected_numeric), len(expected_numeric))
    max_possible_dist = max_steps * max(1, len(SWARA_ORDER) - 1)
    accuracy = max(0.0, 100.0 * (1.0 - (distance / max_possible_dist)))

    if accuracy >= 85:
        feedback = "Excellent"
    elif accuracy >= 70:
        feedback = "Good"
    elif accuracy >= 50:
        feedback = "Needs Practice"
    else:
        feedback = "Poor"

    return {
        "alignment_cost": float(distance),
        "accuracy": float(accuracy),
        "feedback": feedback,
    }
