# Yana Shri

Your Carnatic Violin Companion 🎻

A modular final-year implementation that combines pitch analysis and
NLP-based knowledge retrieval for Indian classical violin learning.

## Project Structure

```
project/
  backend/
    api.py             # Flask server (port 5000)
    app.py             # CLI entry for offline evaluation
    audio_processing.py
    swara_detection.py
    evaluation.py
    realtime.py
    chatbot.py         # RAG over data/carnatic_book1.pdf
    book_extractor.py  # Gemini-assisted raga/lesson extractor
    book_seed.py       # Merges extracted data into ragas.json + LESSONS
    ragas.py
    utils.py
    env.py             # .env loader (looks in ../.env and ./.env)
    tests/             # pytest suite
  data/
    carnatic_book1.pdf
    ragas.json
    book_lessons.json  # auto-loaded by utils.py
  frontend/
    src/
  pytest.ini
  README.md
```

## Knowledge base (RAG)

Place PDFs in `data/`. They are auto-discovered by `utils.RAG_BOOKS` in this
order:

1. `data/carnatic_book1.pdf` (primary)
2. `data/violin_book.pdf` (legacy, optional)

The chatbot (`/chat`) returns source citations like
`"Carnatic Book1, p. 42"` with every answer. The frontend renders them as
pills under each reply.

## Gemini API key

Put your key in `.env` (the loader checks both `Voilin/.env` and
`Voilin/project/.env`):

```
GEMINI_API_KEY=your_key_here
```

The chatbot will use Gemini 1.5 Flash to ground its answers in retrieved
chunks. Without a key it falls back to returning the raw retrieved chunks.

## Installation

1. Create a virtual environment (recommended).
2. Install Python dependencies:

```bash
pip install -r backend/requirements.txt
```

3. Install frontend dependencies:

```bash
cd frontend
npm install
```

## How to Run

### 1. Backend (port 5000)

```bash
python backend/api.py
```

Endpoints:

- `GET  /health` — liveness
- `POST /upload` — analyze audio/video (optional `raga` form field)
- `GET  /realtime` — single-step mic feedback
- `POST /practice-step` — start-session + record a swara (body: `{retries, duration}`)
- `POST /start-session`, `POST /save-session`, `GET /sessions`
- `POST /chat`, `GET /chat/status`, `POST /chat/rebuild`
- `POST /lessons/upload`, `GET /lessons`
- `GET  /ragas`, `POST /raga-practice`
- `POST /register`, `POST /login`

### 2. Real-Time Trainer (CLI)

```bash
python backend/realtime.py
```

### 3. PDF Chatbot (CLI)

```bash
python backend/chatbot.py
```

### 4. Frontend (Vite, port 5173)

```bash
cd frontend
npm run dev
```

## Build the structured knowledge (RAG → LESSONS + ragas)

1. Set `GEMINI_API_KEY` in `.env`.
2. Extract ragas/lessons/techniques from the PDFs:

   ```bash
   python backend/book_extractor.py
   ```

   Outputs `data/book_extracted.json` + `data/book_extracted_raw.json`.

3. Review `data/book_extracted.json` (delete bogus entries, fix swara names).

4. Merge into the project:

   ```bash
   python backend/book_seed.py
   ```

   Writes `data/ragas.json` (merged) and `data/book_lessons.json` (auto-loaded
   by `utils.LESSONS` on next backend start).

5. Restart the backend.

## Tests

```bash
pip install pytest
python -m pytest
```

## Notes

- `SA_FREQ` is fixed at 220 Hz in `backend/utils.py`.
- `/upload` accepts an optional `raga` form field; detected swaras outside the
  raga's allowed set are reported as `out_of_bounds`.
- `Practice.jsx` has a "Long-note mode" toggle that records 3 s instead of 2 s,
  useful for sustained gamakas.
