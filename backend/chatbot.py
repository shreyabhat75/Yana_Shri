import os
import sys
import json
import re
import urllib.request
import urllib.error

os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import numpy as np
import faiss

try:
    from pypdf import PdfReader
except ImportError:
    from PyPDF2 import PdfReader

from env import load_env

load_env()

from utils import (
    DATA_DIR,
    OUTPUT_DIR,
    RAG_BOOKS,
    book_display_name,
    ensure_dir,
    validate_file,
)


def clean_text(text):
    if not text:
        return ""
    text = re.sub(r"\x1b\[[0-9;]*[ -/]*[@-~]", "", text)
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", " ", text)
    text = text.replace("\r", "\n")
    text = re.sub(r"-\n", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


def load_pdf_pages(path):
    reader = PdfReader(path)
    pages = []
    for index, page in enumerate(reader.pages):
        content = page.extract_text() or ""
        pages.append({"page": index + 1, "text": clean_text(content)})
    return pages


def chunk_pages(pages, chunk_size=500, overlap=50):
    chunks = []
    for entry in pages:
        paragraphs = re.split(r"\n\s*\n", entry["text"])
        paragraphs = [p.strip() for p in paragraphs if p.strip()]
        if not paragraphs:
            continue
        buffer = []
        buffer_len = 0
        for para in paragraphs:
            para_words = len(para.split())
            if buffer_len + para_words <= chunk_size:
                buffer.append(para)
                buffer_len += para_words
            else:
                if buffer:
                    text = "\n\n".join(buffer)
                    chunks.append({"page": entry["page"], "text": text})
                if para_words > chunk_size:
                    words = para.split()
                    step = max(1, chunk_size - overlap)
                    for i in range(0, len(words), step):
                        piece = " ".join(words[i : i + chunk_size])
                        if piece.strip():
                            chunks.append({"page": entry["page"], "text": piece.strip()})
                    buffer = []
                    buffer_len = 0
                else:
                    buffer = [para]
                    buffer_len = para_words
        if buffer:
            chunks.append({"page": entry["page"], "text": "\n\n".join(buffer)})
    return chunks


def build_chunks_for_book(path, chunk_size=500, overlap=50):
    pages = load_pdf_pages(path)
    raw_chunks = chunk_pages(pages, chunk_size=chunk_size, overlap=overlap)
    book = book_display_name(path)
    for chunk in raw_chunks:
        chunk["book"] = book
        chunk["source"] = f"{book}, p. {chunk['page']}"
    return raw_chunks


def build_index(chunks, model):
    if not chunks:
        raise ValueError("No chunks to index")
    texts = [chunk["text"] for chunk in chunks]
    embeddings = model.encode(
        texts, show_progress_bar=False, normalize_embeddings=True
    )
    embeddings = np.array(embeddings, dtype=np.float32)
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)
    return index


def retrieve(question, model, index, chunks, k=4, diversity_lambda=0.2):
    if not chunks or index is None:
        return []
    query_embedding = model.encode([question], normalize_embeddings=True)
    query_embedding = np.array(query_embedding, dtype=np.float32)
    initial_k = min(k * 2, len(chunks))
    scores, indices = index.search(query_embedding, initial_k)
    idx_list = indices[0].tolist()
    score_list = scores[0].tolist()
    valid = [(i, s) for i, s in zip(idx_list, score_list) if 0 <= i < len(chunks)]
    if not valid:
        return []
    if diversity_lambda <= 0 or len(valid) <= k:
        return [chunks[i] for i, _ in valid[:k]]
    selected_idxs = [valid[0][0]]
    candidate_texts = [chunks[i]["text"] for i, _ in valid[1:]]
    candidate_idxs = [i for i, _ in valid[1:]]
    candidate_embs = model.encode(candidate_texts, normalize_embeddings=True)
    candidate_embs = np.array(candidate_embs, dtype=np.float32)
    for _ in range(1, min(k, len(valid))):
        if len(candidate_idxs) == 0:
            break
        selected_texts = [chunks[i]["text"] for i in selected_idxs]
        if selected_texts:
            selected_embs = model.encode(selected_texts, normalize_embeddings=True)
            selected_embs = np.array(selected_embs, dtype=np.float32)
            max_sim_to_selected = np.max(
                candidate_embs @ selected_embs.T, axis=1
            )
        else:
            max_sim_to_selected = np.zeros(len(candidate_idxs))
        mmr_scores = np.array([s for _, s in valid if _ in candidate_idxs]) - diversity_lambda * max_sim_to_selected
        best_pos = int(np.argmax(mmr_scores))
        selected_idxs.append(candidate_idxs[best_pos])
        candidate_idxs.pop(best_pos)
        candidate_embs = np.delete(candidate_embs, best_pos, axis=0)
    return [chunks[i] for i in selected_idxs]


def clip_text(text, max_chars=8000):
    if len(text) <= max_chars:
        return text
    paragraphs = text.split("\n\n")
    result = []
    total = 0
    for para in paragraphs:
        if total + len(para) + 2 <= max_chars:
            result.append(para)
            total += len(para) + 2
        else:
            remaining = max_chars - total
            if remaining > 200:
                result.append(para[:remaining])
            break
    return "\n\n".join(result)


def build_prompt(question, context):
    return (
        "You are an expert Carnatic (South Indian classical) music and violin tutor. "
        "Answer the QUESTION using ONLY the CONTEXT provided below.\n\n"
        "FORMATTING RULES - FOLLOW EXACTLY:\n"
        "1. Use MARKDOWN formatting for readability\n"
        "2. Use **bold** for key terms, swaras, and important concepts\n"
        "3. Use bullet points (•) for lists and key points\n"
        "4. Use numbered lists (1., 2., 3.) for step-by-step instructions\n"
        "5. Use `code` for swara names (Sa, Ri, Ga, Ma, Pa, Dha, Ni) and technical terms\n"
        "6. Start with a clear **Direct Answer** summary\n"
        "7. Then provide **Detailed Explanation** with bullet points\n"
        "8. End with **Sources** section citing [Book Name, p. X]\n"
        "9. If context doesn't fully answer, say: \"Based on general knowledge: ...\"\n"
        "10. If context is unrelated, say: \"I could not find this topic in the provided materials.\"\n\n"
        "RULES:\n"
        "- Do NOT make up information not in the context\n"
        "- Use musical terminology correctly (swara, raga, tala, shruti, etc.)\n"
        "- Keep paragraphs short (2-3 sentences max)\n\n"
        f"CONTEXT:\n{context}\n\nQUESTION: {question}\n\nANSWER (in markdown):"
    )


def generate_gemini_answer(question, context, api_key, model_name="gemini-2.5-flash"):
    if not api_key:
        return None

    prompt = build_prompt(question, clip_text(context))
    print(f"[gemini] generating answer with {model_name} (ctx={len(context)} chars)")

    for attempt_model in [model_name, "gemini-2.5-flash-lite"]:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{attempt_model}:generateContent?key={api_key}"
        )
        body = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 4096,
                "topP": 0.9,
                "topK": 40,
            },
        }

        data = json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            url, data=data, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            print(f"[gemini] HTTP {exc.code} on {attempt_model}: {detail[:200]}")
            if attempt_model == model_name:
                continue
            return None
        except Exception as exc:
            print(f"[gemini] error on {attempt_model}: {exc}")
            if attempt_model == model_name:
                continue
            return None

        candidates = payload.get("candidates") or []
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            if parts:
                text = parts[0].get("text")
                if text:
                    return text
        if attempt_model == model_name:
            continue
    return None


def save_chunks(path, chunks):
    ensure_dir(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as file:
        json.dump(chunks, file)


def load_chunks(path):
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def cache_paths():
    return (
        os.path.join(OUTPUT_DIR, "chatbot.index"),
        os.path.join(OUTPUT_DIR, "chatbot_chunks.json"),
        os.path.join(OUTPUT_DIR, "chatbot_books.json"),
    )


def build_or_load_index(pdf_paths, model, force_rebuild=False):
    index_path, chunks_path, books_path = cache_paths()

    if (
        not force_rebuild
        and os.path.isfile(index_path)
        and os.path.isfile(chunks_path)
        and os.path.isfile(books_path)
    ):
        cached_books = load_chunks(books_path)
        if sorted(cached_books) == sorted(pdf_paths):
            index = faiss.read_index(index_path)
            chunks = load_chunks(chunks_path)
            return index, chunks

    chunks = []
    for path in pdf_paths:
        chunks.extend(build_chunks_for_book(path))

    index = build_index(chunks, model)

    ensure_dir(OUTPUT_DIR)
    faiss.write_index(index, index_path)
    save_chunks(chunks_path, chunks)
    save_chunks(books_path, list(pdf_paths))
    return index, chunks


def summarize_sources(chunks):
    seen = set()
    sources = []
    for chunk in chunks:
        key = (chunk.get("book"), chunk.get("page"))
        if key in seen:
            continue
        seen.add(key)
        sources.append(
            {
                "book": chunk.get("book"),
                "page": chunk.get("page"),
                "label": chunk.get("source"),
            }
        )
    return sources


def main():
    pdf_paths = RAG_BOOKS or [os.path.join(DATA_DIR, "carnatic_book1.pdf")]
    for path in pdf_paths:
        validate_file(path, "PDF")

    print("Loading embedding model...")
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer("all-MiniLM-L6-v2")
    index, chunks = build_or_load_index(pdf_paths, model)

    print(f"\nIndexed {len(chunks)} chunks from {len(pdf_paths)} book(s).")
    print("Carnatic Music Chatbot ready. Type 'exit' to quit.\n")
    while True:
        query = input("Ask: ").strip()
        if query.lower() == "exit":
            break
        retrieved = retrieve(query, model, index, chunks)
        context = "\n\n".join(chunk["text"] for chunk in retrieved)
        response = generate_gemini_answer(
            query, context, os.getenv("GEMINI_API_KEY", "")
        )
        if not response:
            response = context
        print("\nAnswer:\n")
        print(response)
        print("\nSources:")
        for source in summarize_sources(retrieved):
            print(f"  - {source['label']}")
        print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
