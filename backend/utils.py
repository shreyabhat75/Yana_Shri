import json
import os

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "backend", "outputs")
EXTRACTED_LESSONS_DIR = os.path.join(DATA_DIR, "extracted_lessons")

PRIMARY_BOOK = os.path.join(DATA_DIR, "carnatic_book1.pdf")
LEGACY_BOOK = os.path.join(DATA_DIR, "violin_book.pdf")

RAG_BOOKS = []
if os.path.isfile(PRIMARY_BOOK):
    RAG_BOOKS.append(PRIMARY_BOOK)
if os.path.isfile(LEGACY_BOOK):
    RAG_BOOKS.append(LEGACY_BOOK)

SA_FREQ = 220.0

SWARA_RATIOS = {
    "Sa": 1.0,
    "Ri": 1.125,
    "Ga": 1.25,
    "Ma": 1.333,
    "Pa": 1.5,
    "Dha": 1.667,
    "Ni": 1.875,
    "Sa'": 2.0,
}

SWARA_ORDER = list(SWARA_RATIOS.keys())

# The 12 swarasthanams (distinct semitone positions) with JI ratios.
# Variant labels follow the standard Carnatic numbering: Ri1/Ri2, Ga2/Ga3,
# Ma1/Ma2, Dha1/Dha2, Ni2/Ni3 (Sa and Pa are fixed). Used for raga-specific
# reference tones and pitch evaluation; bare SWARA_RATIOS above is used for
# generic detection (nearest-family classification).
SWARA_VARIANT_RATIOS = {
    "Sa": 1.0,
    "Ri1": 16 / 15,    # 111.7c  Shuddha Rishabham
    "Ri2": 9 / 8,      # 203.9c  Chatusruti Rishabham (= Ga1 pitch)
    "Ga2": 6 / 5,      # 315.6c  Sadharana Gandharam (= Ri3 pitch)
    "Ga3": 5 / 4,      # 386.3c  Antara Gandharam
    "Ma1": 4 / 3,      # 498.0c  Shuddha Madhyamam
    "Ma2": 45 / 32,    # 590.2c  Prati Madhyamam
    "Pa": 3 / 2,       # 702.0c  Panchamam
    "Dha1": 8 / 5,     # 813.7c  Shuddha Dhaivatam
    "Dha2": 5 / 3,     # 884.4c  Chatusruti Dhaivatam (= Ni1 pitch)
    "Ni2": 9 / 5,      # 1017.6c Kaishiki Nishadham (= Dha3 pitch)
    "Ni3": 15 / 8,     # 1088.3c Kakali Nishadham
    "Sa'": 2.0,
}

ET_RATIOS = {
    "Sa": 1.0,
    "Ri": 2 ** (2 / 12),
    "Ga": 2 ** (4 / 12),
    "Ma": 2 ** (5 / 12),
    "Pa": 2 ** (7 / 12),
    "Dha": 2 ** (9 / 12),
    "Ni": 2 ** (11 / 12),
    "Sa'": 2.0,
}

USE_EQUAL_TEMPERAMENT = os.getenv("YANA_USE_ET", "false").lower() in ("true", "1", "yes")

LESSONS = {
    "lesson1": ["Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni", "Sa'"],
    "lesson2": ["Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni", "Sa'"],
    "lesson3": ["Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni"],
}


def _load_book_lessons():
    path = os.path.join(DATA_DIR, "book_lessons.json")
    if not os.path.isfile(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as file:
            payload = json.load(file)
    except (OSError, json.JSONDecodeError):
        return
    lessons = payload.get("lessons") if isinstance(payload, dict) else None
    if not isinstance(lessons, dict):
        return
    for key, value in lessons.items():
        if isinstance(value, dict) and "swaras" in value:
            LESSONS[key] = value["swaras"]
        elif isinstance(value, list):
            LESSONS[key] = value


_load_book_lessons()


def ensure_dir(path):
    os.makedirs(path, exist_ok=True)


def validate_file(path, description="file"):
    if not os.path.isfile(path):
        raise FileNotFoundError(f"{description} not found: {path}")
    return path


def book_display_name(path):
    return os.path.splitext(os.path.basename(path))[0].replace("_", " ").title()

