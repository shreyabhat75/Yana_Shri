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

The web chatbot and `POST /chat` share the instant answers in
`frontend/src/chatFaqs.json`. Add a question, aliases, topic, Markdown answer
and any sources there. The browser answers complete matches locally. Include
this file alongside the backend when packaging the API outside Docker.

The browser and API use the same music vocabulary in the catalog’s `scope`
section. Unrecognized or unrelated requests receive a local reminder about
music topics. Include the musical term or instrument in each new question.
The browser restores headings and lists from older single-line chat replies.

For other questions, the API searches `data/chatbot_chunks.json` and shows
relevant excerpts with page numbers. It caches up to 150 successful answers
per worker. Rebuilding the book data clears that worker's cache.

### Optional Gemini answers

Set these variables in the project or backend `.env` file to let Gemini
compose short answers from lesson excerpts.

```dotenv
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.1-flash-lite
```

The API makes one model request with a five-second socket timeout. A missing
key or a failed request leaves the local lesson search available.

### Website connection

Set `VITE_API_URL` to the public HTTPS backend URL when building a hosted
frontend. Vercel deployments default to `https://yanashri-backend.onrender.com`.
Leave it empty for the Docker Nginx proxy. For local development, run
`python backend/api.py` and use `http://127.0.0.1:5000`.

Hosted builds preload `GET /api/health`. The header shows **Connecting**
until the API confirms readiness. After two failed attempts, **Offline**
lets you retry immediately. The site also retries automatically.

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

### 5. Production Deployment with Docker Compose

To run the complete production stack (Backend with Gunicorn + Frontend with high-performance Nginx reverse proxy):

```bash
# 1. Copy the environment configuration template
cp .env.example .env

# 2. Build and launch all services with Docker Compose
docker compose up --build -d
```

- **Frontend (Web Application):** `http://localhost:3000`
- **Backend (REST API):** `http://localhost:5000`
- **Health Diagnostics:** `http://localhost:5000/health`
- **Kubernetes Liveness Probe:** `http://localhost:5000/health/live`
- **Kubernetes Readiness Probe:** `http://localhost:5000/health/ready`
- **Prometheus Metrics:** `http://localhost:5000/metrics`

Persistent data (SQLite database, extracted audio, generated pitch plots, and uploaded course videos) are stored in named Docker volumes (`yanashri_backend_outputs` and `yanashri_backend_data`).

To view container logs or stop services:

```bash
docker compose logs -f
docker compose down
```

### 6. Observability, Metrics & Error Tracking

- **Request Correlation (`X-Request-ID`):** All incoming HTTP requests receive or preserve an `X-Request-ID` tracing header correlated across reverse-proxy and application logs.
- **Structured JSON Logging:** In production (`LOG_FORMAT=json` or `FLASK_ENV=production`), logs output structured JSON events with timestamps, request IDs, latencies, and stack traces.
- **Prometheus Metrics (`/metrics`):** Native Prometheus exposition format tracking HTTP request counts, request latency histograms, task queue statuses, and database connection availability.
- **Sentry Error Tracking:** Plug-and-play Sentry integration by specifying `SENTRY_DSN` in `.env`.
- **Frontend Error Boundary:** React component (`ErrorBoundary.jsx`) prevents blank screens on client rendering errors and offers instant recovery actions.

### 7. Cloud & VPS Deployment Automation

- **Automated Deployment Script (Linux VPS):** `bash scripts/deploy.sh`
- **Automated Deployment Script (Windows):** `powershell -ExecutionPolicy Bypass -File scripts/deploy.ps1`
- **Production SSL / HTTPS Configuration:** `frontend/nginx-ssl.conf` with Let's Encrypt Certbot challenge support and modern TLS 1.3 + HSTS headers.
- **Linux Systemd Service:** `scripts/yanashri.service` for running docker-compose as an automatic OS daemon.
- **Cloud PaaS Deployment (Render / Railway):** `render.yaml` infrastructure-as-code blueprint.

## CI/CD Pipeline

The project includes an enterprise-ready GitHub Actions CI/CD workflow (`.github/workflows/ci.yml`) triggering on pushes and pull requests to `main`, `master`, and `develop`:

1. **Backend Test Suite:** Installs native audio dependencies (`ffmpeg`, `libsndfile1`, `libportaudio2`), verifies dependencies, and executes all 66+ pytest tests.
2. **Frontend Production Build:** Compiles the React + Vite application with linting and chunk optimization checks.
3. **Docker Validation:** Validates `docker compose config` syntax and compiles container images for backend and frontend.

## Tests

Run the complete backend test suite locally:

```bash
pytest backend/tests -v
```

## Notes

- `SA_FREQ` is fixed at 220 Hz in `backend/utils.py`.
- `/upload` accepts an optional `raga` form field; detected swaras outside the
  raga's allowed set are reported as `out_of_bounds`.
- `Practice.jsx` has a "Long-note mode" toggle that records 3 s instead of 2 s,
  useful for sustained gamakas.
