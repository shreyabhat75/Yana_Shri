# Yana Shri

Your Carnatic Violin Companion 🎻

This project is a modular final-year implementation that combines pitch
analysis and NLP-based knowledge retrieval for Indian classical violin
learning. The backend provides audio extraction, pitch detection, swara
mapping, DTW-based evaluation, real-time practice feedback, and a PDF chatbot.

## Project Structure

```
project/
  backend/
    app.py
    audio_processing.py
    swara_detection.py
    evaluation.py
    realtime.py
    chatbot.py
    utils.py
    requirements.txt
  data/
    violin_book.pdf
  frontend/
    index.html
  README.md
```

## Installation

1. Create a virtual environment (recommended).
2. Install Python dependencies:

```bash
pip install -r backend/requirements.txt
```

## How to Run

### 1. Video Processing + Evaluation

```bash
python backend/app.py --video path/to/video.mp4 --lesson lesson1
```

- Extracts audio from a video (or defaults to `test.mp4` if present)
- Detects pitch (YIN)
- Maps to swaras
- Evaluates with DTW
- Saves pitch plot to `backend/outputs/pitch_plot.png`

### 2. Real-Time Trainer

```bash
python backend/realtime.py
```

- Prompts swaras from a lesson
- Records microphone input
- Detects pitch and gives feedback

### 3. PDF Chatbot

```bash
python backend/chatbot.py
```

### 4. API Server

```bash
python backend/api.py
```

- Loads `data/violin_book.pdf`
- Uses SentenceTransformers + FAISS
- Returns relevant text for questions

## Example Usage

```bash
python backend/app.py
python backend/realtime.py
python backend/chatbot.py
```

## Notes

- `SA_FREQ` is fixed at 220 Hz in `backend/utils.py`.
- Add or edit lessons inside `backend/utils.py`.
- The frontend lives in `frontend/` and uses Vite + Tailwind.

## Frontend (Vite + Tailwind)

```bash
cd frontend
npm install
npm run dev
```

The frontend expects backend APIs on `http://localhost:5000`:

- `POST /upload`
- `GET /realtime`
- `POST /chat`

## Quick Start (End-to-End)

1) Start backend (port 5000)

```bash
python backend/api.py
```

2) Start frontend (port 5173)

```bash
cd frontend
npm install
npm run dev
```
