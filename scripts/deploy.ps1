# ==============================================================================
# YanaShri Platform - Windows Production Deployment Script (PowerShell)
# ==============================================================================
$ErrorActionPreference = "Stop"

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " Starting YanaShri Platform Production Deployment" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# Check Docker availability
if (-not (Get-Command "docker" -ErrorAction SilentlyContinue)) {
    Write-Error "[-] Docker is not installed or not in system PATH."
    exit 1
}

# Ensure .env exists
if (-not (Test-Path ".env")) {
    if (Test-Path ".env.example") {
        Write-Host "[+] Creating .env from .env.example..." -ForegroundColor Yellow
        Copy-Item ".env.example" ".env"
        Write-Host "[!] Note: Check .env to verify secrets prior to launch." -ForegroundColor Yellow
    }
}

# Ensure directories
New-Item -ItemType Directory -Force -Path "backend\outputs", "data\course_videos", "data\extracted_lessons", "logs" | Out-Null

# Build and start services
Write-Host "[+] Building and starting Docker services..." -ForegroundColor Green
docker compose up --build -d

# Health probe check
Write-Host "[+] Checking service health on http://localhost:5000/health/ready..." -ForegroundColor Cyan
$maxAttempts = 24
$ready = $false

for ($i = 1; $i -le $maxAttempts; $i++) {
    try {
        $res = Invoke-RestMethod -Uri "http://localhost:5000/health/ready" -Method Get -TimeoutSec 3 -ErrorAction Stop
        if ($res.status -eq "ready") {
            $ready = $true
            break
        }
    } catch {
        Write-Host "    Attempt $i/$maxAttempts: waiting for service (5s)..."
        Start-Sleep -Seconds 5
    }
}

if ($ready) {
    Write-Host "==========================================================" -ForegroundColor Green
    Write-Host " [+] YanaShri Platform is UP and HEALTHY!" -ForegroundColor Green
    Write-Host "==========================================================" -ForegroundColor Green
    Write-Host " Frontend: http://localhost:3000"
    Write-Host " Backend:  http://localhost:5000"
    Write-Host " Health:   http://localhost:5000/health"
    Write-Host " Metrics:  http://localhost:5000/metrics"
    docker compose ps
} else {
    Write-Host "[-] Service health probe failed." -ForegroundColor Red
    docker compose logs --tail=30 backend
}
