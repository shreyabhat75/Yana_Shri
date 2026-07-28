"""Gemini-assisted structured extraction from a Carnatic music book.

Usage:
    python backend/book_extractor.py                 # extract from RAG_BOOKS
    python backend/book_extractor.py path/to/book.pdf

Outputs:
    data/book_extracted.json       - parsed JSON for human review
    data/book_extracted_raw.json   - raw Gemini responses (for debugging)

Requires:
    GEMINI_API_KEY in the environment (loaded from .env if present).
"""

import json
import os
import re
import sys
import textwrap
import time
import urllib.request
import urllib.error

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from env import load_env

load_env()

from utils import DATA_DIR, OUTPUT_DIR, RAG_BOOKS, ensure_dir, validate_file
from chatbot import build_chunks_for_book


COMBINED_PROMPT = textwrap.dedent(
    """
    You are extracting structured data from an Indian classical (Carnatic) music
    textbook. From the CONTEXT below, return a single JSON object with three
    arrays: "ragas", "lessons", and "techniques". Do not include any other
    keys or commentary.

    Schema:
    {
      "ragas": [
        {
          "name": "Mohanam" | ...,
          "swaras": ["Sa","Ri",...],
          "type": "Sampurna" | "Audava" | "Shadava" | null,
          "arohana": "Sa Ri Ga Pa Dha Sa" | null,
          "avarohana": "Sa Dha Pa Ga Ri Sa" | null,
          "page": <int>
        }
      ],
      "lessons": [
        {
          "name": "Chapter 2" | "Sarali Varisai 1" | "Varnam in Mohanam" | ...,
          "swaras": ["Sa","Ri",...],
          "tempo": "Chatusra" | "Tisra" | null,
          "description": "<one sentence>" | null,
          "page": <int>
        }
      ],
      "techniques": [
        {
          "name": "<short name>",
          "category": "bowing" | "gamaka" | "fingering" | "terminology" | "other",
          "description": "<one sentence>",
          "page": <int>
        }
      ]
    }

    Rules:
    - Include every raga/lesson/technique you can identify in the CONTEXT, even
      if some fields are missing (use null).
    - Use the page tag in the context to fill the "page" field.
    - If a category has no entries, return an empty array for it.
    - Do NOT return an empty object. If you really see nothing, repeat back
      whatever you see with empty arrays.

    CONTEXT:
    {context}
    """
).strip()


WINDOW_CHARS = 20000
MIN_REQUEST_INTERVAL = 14.0
MAX_RETRIES = 5
PARTIAL_PATH = os.path.join(DATA_DIR, "book_extracted_partial.json")


def call_gemini(prompt, api_key, model="gemini-2.5-flash-lite", rate_state=None):
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in the environment")

    if rate_state is not None:
        elapsed = time.monotonic() - rate_state["last"]
        if elapsed < MIN_REQUEST_INTERVAL:
            time.sleep(MIN_REQUEST_INTERVAL - elapsed)

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 8192,
            "response_mime_type": "application/json",
        },
    }
    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )

    backoff = 20.0
    for attempt in range(MAX_RETRIES):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if rate_state is not None:
                rate_state["last"] = time.monotonic()
            return payload
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            if exc.code == 429 and attempt < MAX_RETRIES - 1:
                wait = backoff
                m = re.search(r"retry in ([0-9.]+)s", detail, re.IGNORECASE)
                if m:
                    wait = max(backoff, float(m.group(1)) + 1.0)
                print(f"  429 backoff: sleeping {wait:.1f}s")
                time.sleep(wait)
                backoff = min(backoff * 2, 120.0)
                continue
            raise RuntimeError(
                f"Gemini API error {exc.code} for model {model}: {detail[:500]}"
            ) from exc

    raise RuntimeError("Gemini API retries exhausted")


def extract_text(payload):
    if not payload:
        return None
    candidates = payload.get("candidates") or []
    if not candidates:
        return None
    parts = candidates[0].get("content", {}).get("parts", [])
    if not parts:
        return None
    return parts[0].get("text")


def parse_json_object(text):
    if not text:
        return None
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?", "", cleaned).strip()
    cleaned = re.sub(r"```$", "", cleaned).strip()
    try:
        data = json.loads(cleaned)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass

    return None


def make_windows(chunks):
    text_pieces = []
    pages_in_window = set()
    current_len = 0
    for chunk in chunks:
        piece = f"[p.{chunk.get('page')}] {chunk.get('text', '')}"
        piece_len = len(piece) + 2
        if current_len + piece_len > WINDOW_CHARS and text_pieces:
            context = "\n\n".join(text_pieces)
            yield context, sorted(pages_in_window)
            tail = "\n\n".join(text_pieces[-2:]) if len(text_pieces) >= 2 else ""
            text_pieces = [tail] if tail else []
            pages_in_window = set()
            current_len = len(tail)
        text_pieces.append(piece)
        pages_in_window.add(chunk.get("page"))
        current_len += piece_len

    if text_pieces:
        context = "\n\n".join(text_pieces)
        yield context, sorted(pages_in_window)


def extract_for_book(pdf_path, api_key, raw_log, resume_from=None):
    print(f"  Loading chunks from {pdf_path} ...")
    chunks = build_chunks_for_book(pdf_path)
    if not chunks:
        print("  No chunks extracted (PDF empty or unreadable).")
        return {"ragas": [], "lessons": [], "techniques": []}

    ragas = []
    lessons = []
    techniques = []
    rate_state = {"last": 0.0}

    for window_index, (context, pages) in enumerate(make_windows(chunks)):
        page_label = f"p.{pages[0]}-{pages[-1]}" if pages else f"win{window_index}"
        if resume_from and page_label < resume_from:
            print(f"  window {window_index + 1}: {page_label} (skipped, before resume)")
            continue

        print(f"  window {window_index + 1}: {page_label} ({len(context)} chars)")

        prompt = COMBINED_PROMPT.replace("{context}", context)
        try:
            payload = call_gemini(prompt, api_key, rate_state=rate_state)
        except RuntimeError as exc:
            print(f"    !! {exc}")
            print(f"    !! Saving partial state to {PARTIAL_PATH}")
            write_partial(pdf_path, ragas, lessons, techniques, raw_log, page_label)
            raise

        text = extract_text(payload)
        raw_log.append(
            {"window": page_label, "response": text, "raw": payload}
        )

        parsed = parse_json_object(text) or {}
        ragas.extend(parsed.get("ragas") or [])
        lessons.extend(parsed.get("lessons") or [])
        techniques.extend(parsed.get("techniques") or [])

        print(
            f"    -> {len(parsed.get('ragas') or [])} ragas, "
            f"{len(parsed.get('lessons') or [])} lessons, "
            f"{len(parsed.get('techniques') or [])} techniques"
        )
        write_partial(pdf_path, ragas, lessons, techniques, raw_log, page_label)

    return {
        "book": os.path.basename(pdf_path),
        "ragas": ragas,
        "lessons": lessons,
        "techniques": techniques,
    }


def write_partial(pdf_path, ragas, lessons, techniques, raw_log, last_window):
    payload = {
        "book": os.path.basename(pdf_path),
        "last_window": last_window,
        "ragas": ragas,
        "lessons": lessons,
        "techniques": techniques,
        "raw_log_count": len(raw_log),
    }
    with open(PARTIAL_PATH, "w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)


def load_partial(pdf_path):
    if not os.path.isfile(PARTIAL_PATH):
        return None
    try:
        with open(PARTIAL_PATH, "r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError):
        return None


def merge(*results):
    ragas_by_name = {}
    lessons_by_name = {}
    techniques_by_name = {}

    for result in results:
        for raga in result.get("ragas", []):
            if not raga.get("name"):
                continue
            ragas_by_name.setdefault(raga["name"], []).append(raga)
        for lesson in result.get("lessons", []):
            if not lesson.get("name"):
                continue
            lessons_by_name.setdefault(lesson["name"], []).append(lesson)
        for technique in result.get("techniques", []):
            if not technique.get("name"):
                continue
            techniques_by_name.setdefault(technique["name"], []).append(technique)

    def merge_entries(entries):
        merged = {}
        for entry in entries:
            for key, value in entry.items():
                if value in (None, "", []):
                    continue
                merged.setdefault(key, value)
        return merged

    return {
        "ragas": [merge_entries(v) for v in ragas_by_name.values()],
        "lessons": [merge_entries(v) for v in lessons_by_name.values()],
        "techniques": [merge_entries(v) for v in techniques_by_name.values()],
    }


def main():
    if len(sys.argv) > 1:
        pdf_paths = sys.argv[1:]
    else:
        pdf_paths = RAG_BOOKS

    if not pdf_paths:
        print("No PDFs found. Pass a path or place a PDF in data/.")
        return 1

    for path in pdf_paths:
        validate_file(path, "PDF")

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("GEMINI_API_KEY is not set. The extractor requires it.")
        return 1

    ensure_dir(OUTPUT_DIR)

    raw_log = []
    results = []
    for path in pdf_paths:
        print(f"Extracting from {path} ...")
        partial = load_partial(path)
        resume_from = partial.get("last_window") if partial else None
        if resume_from:
            print(f"  Resuming after window {resume_from}")
        try:
            results.append(extract_for_book(path, api_key, raw_log, resume_from=resume_from))
        except RuntimeError as exc:
            print(f"\nExtractor failed partway: {exc}")
            print("Re-run later (it will resume from the saved partial state).")
            return 2

    combined = merge(*results)
    combined["source_books"] = [os.path.basename(p) for p in pdf_paths]

    raw_log_path = os.path.join(DATA_DIR, "book_extracted_raw.json")
    with open(raw_log_path, "w", encoding="utf-8") as file:
        json.dump(raw_log, file, indent=2)

    output_path = os.path.join(DATA_DIR, "book_extracted.json")
    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(combined, file, indent=2)

    if os.path.isfile(PARTIAL_PATH):
        os.remove(PARTIAL_PATH)

    print(f"\nWrote {output_path}")
    print(f"  Ragas: {len(combined['ragas'])}")
    print(f"  Lessons: {len(combined['lessons'])}")
    print(f"  Techniques: {len(combined['techniques'])}")
    print("Review the JSON, then run book_seed.py to update ragas.json + LESSONS.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
