"""Instant answers shared with the browser, independent of the textbook and Gemini."""
import json
import re
from pathlib import Path


_CATALOG = Path(__file__).resolve().parents[1] / "frontend" / "src" / "chatFaqs.json"
with _CATALOG.open(encoding="utf-8") as file:
    catalog = json.load(file)


def faq_key(question):
    """Keep in sync with frontend/src/lib/chatFaqs.js. No substring matching."""
    text = re.sub(r"what['’]s\b", "what is", question.lower())
    text = re.sub(r"\bsa['’′]", "upper sa", text)
    text = re.sub(r"[\W_]+", " ", text.replace("&", " and ")).strip()
    text = re.sub(r"^(?:please |can you |could you )+", "", text)
    text = re.sub(r"^(?:what (?:is|are)|explain|tell me about|how (?:do i|can i|to)|define) ", "", text)
    text = re.sub(r"^(?:an?|the) ", "", text).removesuffix(" please")
    return " ".join(catalog["spelling"].get(word, word) for word in text.split())


_ANSWERS = {
    faq_key(phrase): item
    for item in catalog["faqs"]
    for phrase in [item["question"], *item["aliases"]]
}


def find_faq(question):
    return _ANSWERS.get(faq_key(question))


_SCOPE = catalog["scope"]
SCOPE_REPLY = _SCOPE["reply"]
_MUSIC_WORDS = set(" ".join(_SCOPE["topics"]).split())


_NEW_REQUEST = re.compile(
    r"(?:[?!;.]\s*|,\s+|\s+(?:and|then|also|but)\s+)"
    r"(?=(?:also |please )?(?:who|what|where|when|which|why|how|tell|explain|"
    r"calculate|solve|give|write|show|list|name|define|can|could)\b)", re.I,
)


def _has_topic(key):
    return (
        key in _SCOPE["exact"]
        or not _MUSIC_WORDS.isdisjoint(key.split())
        or any(f" {phrase} " in f" {key} " for phrase in _SCOPE["phrases"])
    )


def is_music_question(question):
    """Check each request before looking up context or calling a model."""
    key = faq_key(question)
    if not _has_topic(key) or any(f" {p} " in f" {key} " for p in _SCOPE["unrelated"]):
        return False
    for index, part in enumerate(_NEW_REQUEST.split(question)):
        if _has_topic(faq_key(part)):
            continue
        if index == 0 and part.strip().lower() in {"hi", "hello", "hey", "namaste"}:
            continue
        if index and re.search(r"\b(?:it|these|those|them|its)\b", part, re.I):
            continue
        return False
    return True
