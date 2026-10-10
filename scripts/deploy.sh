#!/usr/bin/env bash
# ==============================================================================
# YanaShri Platform - Production Cloud & VPS Deployment Script
# ==============================================================================
set -euo pipefail

echo "=========================================================="
echo " Starting YanaShri Platform Production Deployment"
echo "=========================================================="

# Check for Docker
if ! command -v docker &> /dev/null; then
    echo "[-] Error: docker is not installed. Please install Docker first."
    exit 1
fi

# Check for Docker Compose
if ! docker compose version &> /dev/null; then
    echo "[-] Error: docker compose plugin is not installed."
    exit 1
fi

# Ensure .env file exists
if [ ! -f .env ]; then
    if [ -f .env.example ]; then
        echo "[+] Creating .env from .env.example template..."
        cp .env.example .env
        echo "[!] WARNING: Please configure real production secrets in .env before running!"
    else
        echo "[-] Error: neither .env nor .env.example found."
        exit 1
    fi
fi

# Ensure persistent directory structure exists
echo "[+] Ensuring data and output directories exist..."
mkdir -p backend/outputs data/course_videos data/extracted_lessons logs

# Build and start services in detached mode
echo "[+] Building and starting Docker services..."
docker compose pull --ignore-pull-failures || true
docker compose up --build -d

# Wait for backend health probe
echo "[+] Probing backend readiness on http://localhost:5000/health/ready..."
MAX_ATTEMPTS=24
ATTEMPT=0
READY=0

while [ $ATTEMPT -lt $MAX_ATTEMPTS ]; do
    ATTEMPT=$((ATTEMPT + 1))
    if curl -s -f http://localhost:5000/health/ready > /dev/null 2>&1; then
        READY=1
        break
    fi
    echo "    Attempt $ATTEMPT/$MAX_ATTEMPTS: waiting for service startup (5s)..."
    sleep 5
done

if [ $READY -eq 1 ]; then
    echo "=========================================================="
    echo " [+] YanaShri Platform successfully deployed and healthy!"
    echo "=========================================================="
    echo " Frontend URL: http://localhost:3000"
    echo " Backend API:  http://localhost:5000"
    echo " Health Check: http://localhost:5000/health"
    echo " Metrics:      http://localhost:5000/metrics"
    echo "=========================================================="
    docker compose ps
else
    echo "[-] Service did not become ready in expected timeframe."
    echo "[!] Inspecting backend logs:"
    docker compose logs --tail=40 backend
    exit 1
fi
