import numpy as np

from utils import SWARA_RATIOS


def swara_to_index(swara):
    mapping = {name: idx for idx, name in enumerate(SWARA_RATIOS.keys())}
    return mapping.get(swara, -1)


def dtw_distance(seq_a, seq_b):
    """Compute DTW distance between two numeric sequences."""
    if len(seq_a) == 0 or len(seq_b) == 0:
        return float("inf"), None

    a = np.array(seq_a, dtype=np.float32)
    b = np.array(seq_b, dtype=np.float32)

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


def evaluate_performance(detected_swaras, expected_swaras):
    """Return alignment cost, accuracy score, and a feedback label."""
    detected_numeric = [swara_to_index(s) for s in detected_swaras if s is not None]
    expected_numeric = [swara_to_index(s) for s in expected_swaras if s is not None]

    distance, _ = dtw_distance(detected_numeric, expected_numeric)

    if not np.isfinite(distance):
        return {
            "alignment_cost": None,
            "accuracy": 0.0,
            "feedback": "No detectable pitch",
        }

    max_possible = max(1, len(detected_numeric))
    accuracy = max(0.0, 100.0 - (distance / max_possible * 100.0))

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
