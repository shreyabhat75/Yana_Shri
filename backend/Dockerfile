# ==========================================
# Backend Dockerfile for YanaShri Platform
# ==========================================
FROM python:3.11-slim

# Prevent Python from writing .pyc files and enable unbuffered output for real-time logs
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive \
    PORT=5000 \
    FLASK_ENV=production

# Install essential system libraries:
# - ffmpeg: audio and video decoding/extraction
# - libsndfile1: C library for reading/writing audio files (soundfile/librosa)
# - libportaudio2: PortAudio library for audio I/O support
# - curl: required for container healthcheck probe
# - build-essential: C/C++ compiler for native packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libsndfile1 \
    libportaudio2 \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Upgrade pip to latest version
RUN pip install --no-cache-dir --upgrade pip

# Install Python dependencies first to optimize Docker layer caching
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Compile the pitch tracker's cached kernels while building the image.
# The generic target lets all workers reuse them on different host CPUs.
ENV NUMBA_CPU_NAME=generic
RUN python -c "import librosa, numpy as np; librosa.yin(np.zeros(4096, dtype=np.float32), fmin=80, fmax=1000, sr=22050)"

# Copy backend application code and reference data assets
COPY backend /app/backend
COPY frontend/src/chatFaqs.json /app/frontend/src/chatFaqs.json
COPY data /app/data

# Ensure runtime directories exist with proper write permissions
RUN mkdir -p /app/backend/outputs /app/data/course_videos /app/data/extracted_lessons

# Set working directory to the backend code
WORKDIR /app/backend

# Expose backend service port
EXPOSE 5000

# Container healthcheck monitoring the /health endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
  CMD curl -f http://localhost:5000/health || exit 1

# Launch production WSGI server with Gunicorn (4 worker processes, 4 threads each)
CMD ["gunicorn", "--workers=4", "--threads=4", "--worker-class=gthread", "--bind=0.0.0.0:5000", "--timeout=120", "--access-logfile=-", "--error-logfile=-", "api:app"]
