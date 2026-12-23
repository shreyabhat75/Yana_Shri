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
