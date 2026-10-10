import os
import pytest
import yaml
from api import app
from utils import PROJECT_ROOT


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_health_endpoint(client):
    """Verify that /health and /api/health return 200 OK with database health status."""
    for path in ["/health", "/api/health"]:
        response = client.get(path)
        assert response.status_code == 200
        data = response.get_json()
        assert data is not None
        assert data.get("status") in ("healthy", "ok")
        assert "database" in data
        assert data.get("database") in ("connected", "ready", "ok")


def test_production_security_headers(client):
    """Verify security headers are attached to responses."""
    response = client.get("/health")
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "SAMEORIGIN"


def test_backend_dockerfile_integrity():
    """Verify backend Dockerfile exists and contains required production directives."""
    dockerfile_path = os.path.join(PROJECT_ROOT, "backend", "Dockerfile")
    assert os.path.isfile(dockerfile_path), "backend/Dockerfile must exist"
    with open(dockerfile_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "FROM python:3.11-slim" in content
    assert "ffmpeg" in content
    assert "libsndfile1" in content
    assert "gunicorn" in content
    assert "HEALTHCHECK" in content
    assert "5000" in content


def test_frontend_dockerfile_integrity():
    """Verify frontend Dockerfile is multi-stage with node builder and nginx runner."""
    dockerfile_path = os.path.join(PROJECT_ROOT, "frontend", "Dockerfile")
    assert os.path.isfile(dockerfile_path), "frontend/Dockerfile must exist"
    with open(dockerfile_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "FROM node:20-alpine AS builder" in content
    assert "FROM nginx:alpine" in content
    assert "npm run build" in content
    assert "nginx.conf" in content
    assert "EXPOSE 80" in content
    assert "HEALTHCHECK" in content


def test_nginx_conf_integrity():
    """Verify frontend/nginx.conf has SPA routing, reverse proxy, gzip, and security headers."""
    nginx_path = os.path.join(PROJECT_ROOT, "frontend", "nginx.conf")
    assert os.path.isfile(nginx_path), "frontend/nginx.conf must exist"
    with open(nginx_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "try_files $uri $uri/ /index.html;" in content, "SPA fallback missing"
    assert "proxy_pass http://backend:5000;" in content, "Backend reverse proxy missing"
    assert "gzip on;" in content, "Gzip compression missing"
    assert "X-Content-Type-Options" in content
    assert "client_max_body_size 50M;" in content


def test_docker_compose_validity():
    """Verify root docker-compose.yml exists, is valid YAML, and has required services and volumes."""
    compose_path = os.path.join(PROJECT_ROOT, "docker-compose.yml")
    assert os.path.isfile(compose_path), "docker-compose.yml must exist"
    with open(compose_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    services = config.get("services", {})
    assert "backend" in services, "backend service missing in docker-compose.yml"
    assert "frontend" in services, "frontend service missing in docker-compose.yml"

    backend_svc = services["backend"]
    assert "healthcheck" in backend_svc
    assert "volumes" in backend_svc

    frontend_svc = services["frontend"]
    assert "depends_on" in frontend_svc
    assert frontend_svc["depends_on"]["backend"]["condition"] == "service_healthy"

    assert "volumes" in config, "volumes section missing in docker-compose.yml"
    assert "networks" in config, "networks section missing in docker-compose.yml"


def test_github_actions_ci_validity():
    """Verify .github/workflows/ci.yml exists, is valid YAML, and defines pipeline jobs."""
    ci_path = os.path.join(PROJECT_ROOT, ".github", "workflows", "ci.yml")
    assert os.path.isfile(ci_path), ".github/workflows/ci.yml must exist"
    with open(ci_path, "r", encoding="utf-8") as f:
        ci_config = yaml.safe_load(f)

    jobs = ci_config.get("jobs", {})
    assert "backend-tests" in jobs, "backend-tests job missing in ci.yml"
    assert "frontend-build" in jobs, "frontend-build job missing in ci.yml"
    assert "docker-validation" in jobs, "docker-validation job missing in ci.yml"
