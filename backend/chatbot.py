import os
import json
import re
import urllib.request

os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

import numpy as np
import faiss
from PyPDF2 import PdfReader

from utils import DATA_DIR, OUTPUT_DIR, ensure_dir, validate_file


def clean_text(text):
    if not text:
        return ""
    text = re.sub(r"\x1b\[[0-9;]*[ -/]*[@-~]", "", text)
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", " ", text)
    text = text.replace("\r", "\n")
    text = re.sub(r"-\n", "", text)
    text = re.sub(r"\n+", "\n", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def load_pdf(path):
    reader = PdfReader(path)
    pages = []
    for page in reader.pages:
        content = page.extract_text() or ""
        pages.append(clean_text(content))
    return "\n".join(pages)


def split_text(text, chunk_size=200, overlap=40):
    words = text.split()
    chunks = []
    if not words:
        return chunks

    step = max(1, chunk_size - overlap)
    for i in range(0, len(words), step):
        chunk = " ".join(words[i:i + chunk_size])
        if chunk.strip():
            chunks.append(chunk)
    return chunks


def build_index(chunks, model):
    embeddings = model.encode(
        chunks, show_progress_bar=False, normalize_embeddings=True
    )
    embeddings = np.array(embeddings, dtype=np.float32)

    dimension = embeddings.shape[1]
    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)
    return index


def retrieve(question, model, index, chunks, k=4):
    query_embedding = model.encode([question], normalize_embeddings=True)
    query_embedding = np.array(query_embedding, dtype=np.float32)
    _, indices = index.search(query_embedding, k)
    return [chunks[i] for i in indices[0] if i < len(chunks)]


def clip_text(text, max_chars=4000):
    if len(text) <= max_chars:
        return text
    return text[:max_chars]


def build_prompt(question, context):
    return (
        "You are a helpful tutor for Carnatic violin. "
        "Answer using only the context. If the answer is not in the context, "
        "say you could not find it in the book.\n\n"
        f"Context:\n{context}\n\nQuestion: {question}\nAnswer:"
    )


def generate_gemini_answer(question, context, api_key):
    if not api_key:
        return None

    prompt = build_prompt(question, clip_text(context))
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-1.5-flash:generateContent?key={api_key}"
    )
    body = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}],
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 512,
        },
    }

    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))

    candidates = payload.get("candidates") or []
    if not candidates:
        return None

    parts = candidates[0].get("content", {}).get("parts", [])
    if not parts:
        return None

    return parts[0].get("text")


def save_chunks(path, chunks):
    ensure_dir(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as file:
        json.dump(chunks, file)


def load_chunks(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def build_or_load_index(pdf_path, model, force_rebuild=False):
    index_path = os.path.join(OUTPUT_DIR, "chatbot.index")
    chunks_path = os.path.join(OUTPUT_DIR, "chatbot_chunks.json")

    if not force_rebuild and os.path.isfile(index_path) and os.path.isfile(chunks_path):
        index = faiss.read_index(index_path)
        chunks = load_chunks(chunks_path)
        return index, chunks

    text = load_pdf(pdf_path)
    chunks = split_text(text, chunk_size=200, overlap=40)
    index = build_index(chunks, model)

    ensure_dir(OUTPUT_DIR)
    faiss.write_index(index, index_path)
    save_chunks(chunks_path, chunks)
    return index, chunks


def main():
    pdf_path = os.path.join(DATA_DIR, "violin_book.pdf")
    validate_file(pdf_path, "PDF")

    print("Loading embedding model...")
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer("all-MiniLM-L6-v2")
    index, chunks = build_or_load_index(pdf_path, model)

    print("\nCarnatic Music Chatbot ready. Type 'exit' to quit.\n")
    while True:
        query = input("Ask: ").strip()
        if query.lower() == "exit":
            break
        context = "\n\n".join(retrieve(query, model, index, chunks))
        response = generate_gemini_answer(query, context, os.getenv("GEMINI_API_KEY", ""))
        if not response:
            response = context
        print("\nAnswer:\n")
        print(response)
        print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
