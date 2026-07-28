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
}

SWARA_ORDER = list(SWARA_RATIOS.keys())

ET_RATIOS = {
    "Sa": 1.0,
    "Ri": 2 ** (2 / 12),
    "Ga": 2 ** (4 / 12),
    "Ma": 2 ** (5 / 12),
    "Pa": 2 ** (7 / 12),
    "Dha": 2 ** (9 / 12),
    "Ni": 2 ** (11 / 12),
}

USE_EQUAL_TEMPERAMENT = os.getenv("YANA_USE_ET", "false").lower() in ("true", "1", "yes")

LESSONS = {
    "lesson1": ["Sa", "Ri", "Ga", "Ma", "Pa"],
    "lesson2": ["Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni"],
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

