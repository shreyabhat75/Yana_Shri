import json
import os

from utils import DATA_DIR, ensure_dir


RAGAS_PATH = os.path.join(DATA_DIR, "ragas.json")


DEFAULT_RAGAS = {
    "Mohanam": {
        "swaras": ["Sa", "Ri", "Ga", "Pa", "Dha"],
        "type": "Audava",
        "arohana": "Sa Ri Ga Pa Dha Sa",
        "avarohana": "Sa Dha Pa Ga Ri Sa",
    },
    "Shankarabharanam": {
        "swaras": ["Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni"],
        "type": "Sampurna",
        "arohana": "Sa Ri Ga Ma Pa Dha Ni Sa",
        "avarohana": "Sa Ni Dha Pa Ma Ga Ri Sa",
    },
    "Kalyani": {
        "swaras": ["Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni"],
        "type": "Sampurna",
        "arohana": "Sa Ri Ga Ma Pa Dha Ni Sa",
        "avarohana": "Sa Ni Dha Pa Ma Ga Ri Sa",
    },
    "Hamsadhwani": {
        "swaras": ["Sa", "Ri", "Ga", "Pa", "Ni"],
        "type": "Audava",
        "arohana": "Sa Ri Ga Pa Ni Sa",
        "avarohana": "Sa Ni Pa Ga Ri Sa",
    },
}


def ensure_ragas_file():
    if os.path.isfile(RAGAS_PATH):
        return
    ensure_dir(os.path.dirname(RAGAS_PATH))
    with open(RAGAS_PATH, "w", encoding="utf-8") as file:
        json.dump(DEFAULT_RAGAS, file, indent=2)


def load_ragas():
    ensure_ragas_file()
    with open(RAGAS_PATH, "r", encoding="utf-8") as file:
        return json.load(file)
