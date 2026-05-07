import os

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "backend", "outputs")

SA_FREQ = 220.0

SWARA_RATIOS = {
    "Sa": 1.0,
    "Ri": 1.125,
    "Ga": 1.25,
    "Ma": 1.333,
    "Pa": 1.5,
    "Dha": 1.667,
    "Ni": 1.875,
}

SWARA_ORDER = list(SWARA_RATIOS.keys())

LESSONS = {
    "lesson1": ["Sa", "Ri", "Ga", "Ma", "Pa"],
    "lesson2": ["Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni"],
}


def ensure_dir(path):
    os.makedirs(path, exist_ok=True)


def validate_file(path, description="file"):
    if not os.path.isfile(path):
        raise FileNotFoundError(f"{description} not found: {path}")
    return path
