import json
import os

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.getenv("YANA_DATA_DIR", os.path.join(PROJECT_ROOT, "data"))
OUTPUT_DIR = os.getenv("YANA_OUTPUT_DIR", os.path.join(PROJECT_ROOT, "backend", "outputs"))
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

SWARASTHANA_DETAILS = {
    "Sa": {
        "code": "S",
        "swara": "Sa",
        "name": "Shadjam",
        "ratio": 1.0,
        "cents": 0.0,
        "western": "C",
        "technique": "Open G string / 3rd finger on D",
        "gamaka": "Steady foundation note (Achala swara)",
    },
    "Ri1": {
        "code": "R1",
        "swara": "Ri",
        "name": "Suddha Rishabham",
        "ratio": 16 / 15,
        "cents": 111.7,
        "western": "C# / Db",
        "technique": "1st finger close to the nut (low position)",
        "gamaka": "Orikkai / Kampita oscillation towards R2",
    },
    "Ri2": {
        "code": "R2",
        "swara": "Ri",
        "name": "Chatusruti Rishabham",
        "ratio": 9 / 8,
        "cents": 203.9,
        "western": "D",
        "technique": "1st finger normal position (standard whole step)",
        "gamaka": "Nokku / slight slide from Sa",
    },
    "Ri3": {
        "code": "R3",
        "swara": "Ri",
        "name": "Shatsruti Rishabham",
        "ratio": 6 / 5,
        "cents": 315.6,
        "western": "D# / Eb",
        "technique": "1st finger stretched wide (same pitch as G2)",
        "gamaka": "Vivaradi Melakarta oscillation",
    },
    "Ga1": {
        "code": "G1",
        "swara": "Ga",
        "name": "Suddha Gandharam",
        "ratio": 9 / 8,
        "cents": 203.9,
        "western": "D",
        "technique": "Same pitch as Ri2",
        "gamaka": "Used in Vivaradi ragas",
    },
    "Ga2": {
        "code": "G2",
        "swara": "Ga",
        "name": "Sadharana Gandharam",
        "ratio": 6 / 5,
        "cents": 315.6,
        "western": "D# / Eb",
        "technique": "2nd finger touching 1st finger (minor 3rd)",
        "gamaka": "Deep Kampita oscillation between R2 and G2",
    },
    "Ga3": {
        "code": "G3",
        "swara": "Ga",
        "name": "Antara Gandharam",
        "ratio": 5 / 4,
        "cents": 386.3,
        "western": "E",
        "technique": "2nd finger wide position (major 3rd)",
        "gamaka": "Sustained pure pitch in Mayamalavagowla/Sankarabharanam",
    },
    "Ma1": {
        "code": "M1",
        "swara": "Ma",
        "name": "Suddha Madhyamam",
        "ratio": 4 / 3,
        "cents": 498.0,
        "western": "F",
        "technique": "3rd finger close to 2nd finger",
        "gamaka": "Jaru slide or gentle Kampita",
    },
    "Ma2": {
        "code": "M2",
        "swara": "Ma",
        "name": "Prati Madhyamam",
        "ratio": 45 / 32,
        "cents": 590.2,
        "western": "F#",
        "technique": "3rd finger stretched wide (tritone)",
        "gamaka": "Sharp bright intonation in Kalyani/Panthuvarali",
    },
    "Pa": {
        "code": "P",
        "swara": "Pa",
        "name": "Panchamam",
        "ratio": 3 / 2,
        "cents": 702.0,
        "western": "G",
        "technique": "Open D string / 4th finger on G string",
        "gamaka": "Steady foundation note (Achala swara)",
    },
    "Dha1": {
        "code": "D1",
        "swara": "Dha",
        "name": "Suddha Dhaivatam",
        "ratio": 8 / 5,
        "cents": 813.7,
        "western": "G# / Ab",
        "technique": "1st finger close to nut on higher strings",
        "gamaka": "Kampita vibrating towards D2 / Pa",
    },
    "Dha2": {
        "code": "D2",
        "swara": "Dha",
        "name": "Chatusruti Dhaivatam",
        "ratio": 5 / 3,
        "cents": 884.4,
        "western": "A",
        "technique": "1st finger normal position on higher string",
        "gamaka": "Clear resonant whole-step pitch",
    },
    "Dha3": {
        "code": "D3",
        "swara": "Dha",
        "name": "Shatsruti Dhaivatam",
        "ratio": 9 / 5,
        "cents": 1017.6,
        "western": "A# / Bb",
        "technique": "1st finger stretched wide (same pitch as N2)",
        "gamaka": "Vivaradi Melakarta oscillation",
    },
    "Ni1": {
        "code": "N1",
        "swara": "Ni",
        "name": "Suddha Nishadham",
        "ratio": 5 / 3,
        "cents": 884.4,
        "western": "A",
        "technique": "Same pitch as Dha2",
        "gamaka": "Vivaradi Melakarta oscillation",
    },
    "Ni2": {
        "code": "N2",
        "swara": "Ni",
        "name": "Kaisiki Nishadham",
        "ratio": 9 / 5,
        "cents": 1017.6,
        "western": "A# / Bb",
        "technique": "2nd finger touching 1st finger (minor 7th)",
        "gamaka": "Kampita oscillation between D2 and Ni2",
    },
    "Ni3": {
        "code": "N3",
        "swara": "Ni",
        "name": "Kakali Nishadham",
        "ratio": 15 / 8,
        "cents": 1088.3,
        "western": "B",
        "technique": "2nd finger wide position touching top Sa position",
        "gamaka": "Leading tone pulling smoothly towards Tara Sa",
    },
    "Sa'": {
        "code": "S'",
        "swara": "Sa'",
        "name": "Tara Sthayi Shadjam",
        "ratio": 2.0,
        "cents": 1200.0,
        "western": "C (higher)",
        "technique": "3rd finger normal / open upper string",
        "gamaka": "High octave anchor note",
    },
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

