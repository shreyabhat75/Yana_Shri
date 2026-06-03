"""Seed ragas.json and book_lessons.json from data/book_extracted.json.

Run AFTER the human has reviewed data/book_extracted.json.

Usage:
    python backend/book_seed.py

Outputs:
    data/ragas.json        - merged with existing 4 ragas
    data/book_lessons.json - new lessons, auto-loaded by utils.py
"""

import json
import os
import re
import sys

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from utils import DATA_DIR


VALID_SWARAS = {"Sa", "Ri", "Ga", "Ma", "Pa", "Dha", "Ni"}


SWARA_ALIASES = {
    r"\bsa(d?h?j?a)?\b": "Sa",
    r"\bsudd?ha?\s+ri(shabha)?\b|\bri(shabha)?\b|\bsuddha\s+r\b": "Ri",
    r"\bantara\s+ga(nd?h?ara)?\b|\bsuddha\s+ga(nd?h?ara)?\b|\bga(nd?h?ara)?\b|\bsuddha\s+g\b": "Ga",
    r"\bprati\s+ma(dhyama)?\b|\bsuddha\s+ma(dhyama)?\b|\bma(dhyama)?\b|\bsuddha\s+m\b": "Ma",
    r"\bpa(nchama)?\b": "Pa",
    r"\bsudd?ha?\s+dha(ivata)?\b|\bdha(ivata)?\b|\bsuddha\s+d\b": "Dha",
    r"\bkaisiki\s+ni(shada)?\b|\bsuddha\s+ni(shada)?\b|\bni(shada)?\b|\bsuddha\s+n\b": "Ni",
}


def normalize_swara_name(name):
    if not name:
        return None
    short = name.strip()
    if short in VALID_SWARAS:
        return short
    for pattern, target in SWARA_ALIASES.items():
        if re.search(pattern, short, re.IGNORECASE):
            return target
    return None


def normalize_swaras_list(items):
    out = []
    for item in items or []:
        norm = normalize_swara_name(item)
        if norm and norm not in out:
            out.append(norm)
    return out


def load_existing_ragas():
    path = os.path.join(DATA_DIR, "ragas.json")
    if not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_extracted():
    path = os.path.join(DATA_DIR, "book_extracted.json")
    if not os.path.isfile(path):
        print(f"Missing {path}. Run book_extractor.py first.")
        sys.exit(1)
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def normalize_raga(entry):
    if not entry.get("name"):
        return None
    swaras = normalize_swaras_list(entry.get("swaras") or [])
    if not swaras:
        return None
    return {
        "swaras": swaras,
        "type": entry.get("type") or "Unknown",
        "arohana": entry.get("arohana"),
        "avarohana": entry.get("avarohana"),
        "prati_ma_freq": entry.get("prati_ma_freq"),
        "citation": entry.get("citation"),
        "page": entry.get("page"),
    }


def merge_ragas(existing, extracted):
    for raga in extracted:
        norm = normalize_raga(raga)
        if not norm:
            continue
        name = raga["name"]
        current = existing.get(name, {})
        merged = {**current, **norm}
        merged["swaras"] = norm["swaras"]
        existing[name] = merged
    return existing


def build_lessons(extracted):
    lessons = {}
    for entry in extracted:
        if not entry.get("name"):
            continue
        swaras = normalize_swaras_list(entry.get("swaras") or [])
        if not swaras:
            continue
        key = re.sub(r"[^a-z0-9]+", "_", entry["name"].lower()).strip("_")
        lessons[key] = {
            "name": entry["name"],
            "swaras": swaras,
            "tempo": entry.get("tempo"),
            "description": entry.get("description"),
            "page": entry.get("page"),
        }
    return lessons


def write_ragas(existing):
    path = os.path.join(DATA_DIR, "ragas.json")
    with open(path, "w", encoding="utf-8") as file:
        json.dump(existing, file, indent=2)
    print(f"Wrote {path} ({len(existing)} ragas)")


def write_lessons(lessons):
    path = os.path.join(DATA_DIR, "book_lessons.json")
    payload = {"lessons": lessons}
    with open(path, "w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)
    print(f"Wrote {path} ({len(lessons)} lessons)")


def main():
    extracted = load_extracted()
    existing = load_existing_ragas()

    ragas = extracted.get("ragas", [])
    lessons_raw = extracted.get("lessons", [])

    ragas_with_swaras = [r for r in ragas if normalize_raga(r)]
    ragas_without_swaras = [r for r in ragas if not normalize_raga(r)]
    print(f"  Ragas accepted: {len(ragas_with_swaras)}")
    print(f"  Ragas skipped (no recognizable swaras): {len(ragas_without_swaras)}")
    if ragas_without_swaras:
        print("  Examples of skipped ragas:")
        for raga in ragas_without_swaras[:5]:
            print(f"    - {raga.get('name')}: {raga.get('swaras')}")

    merged = merge_ragas(existing, ragas)
    write_ragas(merged)

    lessons = build_lessons(lessons_raw)
    print(f"  Lessons with swaras: {len(lessons)} / {len(lessons_raw)}")
    write_lessons(lessons)

    print("\nNext: restart the backend so LESSONS picks up book_lessons.json.")


if __name__ == "__main__":
    main()
