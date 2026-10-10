import json
import os

from utils import DATA_DIR, ensure_dir


RAGAS_PATH = os.path.join(DATA_DIR, "ragas.json")


DEFAULT_RAGAS = {
    "Mohanam": {
        "swaras": ["Sa", "Ri", "Ga", "Pa", "Dha"],
        "variants": ["Sa", "Ri2", "Ga3", "Pa", "Dha2"],
        "type": "Audava",
        "arohana": "Sa Ri Ga Pa Dha Sa'",
        "avarohana": "Sa' Dha Pa Ga Ri Sa",
        "arohana_labeled": "Sa Ri2 Ga3 Pa Dha2 Sa'",
        "avarohana_labeled": "Sa' Dha2 Pa Ga3 Ri2 Sa",
    },
    "Shankarabharanam": {
        "swaras": ["Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni"],
        "variants": ["Sa", "Ri2", "Ga3", "Ma1", "Pa", "Dha2", "Ni3"],
        "type": "Sampurna",
        "arohana": "Sa Ri Ga Ma Pa Dha Ni Sa'",
        "avarohana": "Sa' Ni Dha Pa Ma Ga Ri Sa",
        "arohana_labeled": "Sa Ri2 Ga3 Ma1 Pa Dha2 Ni3 Sa'",
        "avarohana_labeled": "Sa' Ni3 Dha2 Pa Ma1 Ga3 Ri2 Sa",
    },
    "Kalyani": {
        "swaras": ["Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni"],
        "variants": ["Sa", "Ri2", "Ga3", "Ma2", "Pa", "Dha2", "Ni3"],
        "type": "Sampurna",
        "arohana": "Sa Ri Ga Ma Pa Dha Ni Sa'",
        "avarohana": "Sa' Ni Dha Pa Ma Ga Ri Sa",
        "arohana_labeled": "Sa Ri2 Ga3 Ma2 Pa Dha2 Ni3 Sa'",
        "avarohana_labeled": "Sa' Ni3 Dha2 Pa Ma2 Ga3 Ri2 Sa",
    },
    "Hamsadhwani": {
        "swaras": ["Sa", "Ri", "Ga", "Pa", "Ni"],
        "variants": ["Sa", "Ri2", "Ga3", "Pa", "Ni3"],
        "type": "Audava",
        "arohana": "Sa Ri Ga Pa Ni Sa'",
        "avarohana": "Sa' Ni Pa Ga Ri Sa",
        "arohana_labeled": "Sa Ri2 Ga3 Pa Ni3 Sa'",
        "avarohana_labeled": "Sa' Ni3 Pa Ga3 Ri2 Sa",
    },
    "Mayamalavagowla": {
        "swaras": ["Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni"],
        "variants": ["Sa", "Ri1", "Ga3", "Ma1", "Pa", "Dha1", "Ni3"],
        "type": "Sampurna (15th Melakarta)",
        "arohana": "Sa Ri Ga Ma Pa Dha Ni Sa'",
        "avarohana": "Sa' Ni Dha Pa Ma Ga Ri Sa",
        "arohana_labeled": "Sa Ri1 Ga3 Ma1 Pa Dha1 Ni3 Sa'",
        "avarohana_labeled": "Sa' Ni3 Dha1 Pa Ma1 Ga3 Ri1 Sa",
    },
    "Malahari": {
        "swaras": ["Sa", "Ri", "Ga", "Ma", "Pa", "Dha"],
        "variants": ["Sa", "Ri1", "Ga3", "Ma1", "Pa", "Dha1"],
        "type": "Audava",
        "arohana": "Sa Ri Ma Pa Dha Sa'",
        "avarohana": "Sa' Dha Pa Ma Ga Ri Sa",
        "arohana_labeled": "Sa Ri1 Ma1 Pa Dha1 Sa'",
        "avarohana_labeled": "Sa' Dha1 Pa Ma1 Ga3 Ri1 Sa",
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
