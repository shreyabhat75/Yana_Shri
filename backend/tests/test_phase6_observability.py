import os
import json
import logging
import pytest
import yaml
from api import app
from utils import PROJECT_ROOT
from observability import (
    JsonFormatter,
    metrics,
    check_subsystem_health,
    init_sentry,
)


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_request_id_generated_and_propagated(client):
    """Verify that every HTTP request receives an X-Request-ID header."""
    response = client.get("/health/live")
    assert response.status_code == 200
    assert "X-Request-ID" in response.headers
    req_id = response.headers["X-Request-ID"]
    assert len(req_id) >= 16


def test_incoming_request_id_preserved(client):
    """Verify that incoming X-Request-ID from reverse proxy or client is preserved."""
    custom_id = "test-custom-trace-uuid-998877"
    response = client.get("/health/live", headers={"X-Request-ID": custom_id})
    assert response.status_code == 200
    assert response.headers.get("X-Request-ID") == custom_id


def test_health_live_endpoint(client):
    """Verify Kubernetes/Cloud liveness probe."""
    response = client.get("/health/live")
    assert response.status_code == 200
    data = response.get_json()
    assert data == {"status": "live"}


def test_health_ready_endpoint(client):
    """Verify Kubernetes/Cloud readiness probe."""
    response = client.get("/health/ready")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ready"
    assert "subsystems" in data
    assert data["subsystems"]["database"]["healthy"] is True


def test_health_detailed_diagnostics(client):
    """Verify detailed /health endpoint returns subsystems and uptime."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "healthy"
    assert "subsystems" in data
    sub = data["subsystems"]
    assert "database" in sub
    assert "task_queue" in sub
    assert "uptime_seconds" in sub
    assert sub["database"]["status"] == "connected"


def test_prometheus_metrics_exposition(client):
    """Verify /metrics returns valid Prometheus exposition text."""
    # Generate some traffic first
    client.get("/health/live")
    client.get("/health")

    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.content_type
    body = response.get_data(as_text=True)

    assert "yanashri_uptime_seconds" in body
    assert "yanashri_database_healthy 1" in body
    assert "yanashri_task_queue_tasks" in body
    assert "yanashri_http_requests_total" in body
    assert "yanashri_http_request_duration_seconds" in body


def test_check_subsystem_health_function():
    """Verify check_subsystem_health() runs correctly and probes DB latency."""
    healthy, subsystems = check_subsystem_health()
    assert healthy is True
    assert subsystems["database"]["healthy"] is True
    assert isinstance(subsystems["database"]["latency_ms"], (int, float))
    assert "task_queue" in subsystems
    assert "uptime_seconds" in subsystems


def test_json_formatter():
    """Verify JsonFormatter outputs valid structured JSON."""
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=42,
        msg="Test structured log message",
        args=(),
        exc_info=None,
    )
    formatted = formatter.format(record)
    parsed = json.loads(formatted)
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "test_logger"
    assert parsed["message"] == "Test structured log message"
    assert "timestamp" in parsed


def test_sentry_init_resilience():
    """Verify Sentry init gracefully returns without error when DSN is empty."""
    orig_dsn = os.environ.get("SENTRY_DSN")
    try:
        os.environ.pop("SENTRY_DSN", None)
        result = init_sentry()
        assert result is False
    finally:
        if orig_dsn:
            os.environ["SENTRY_DSN"] = orig_dsn


def test_cloud_deployment_artifacts_exist():
    """Verify deployment scripts and configs exist."""
    deploy_sh = os.path.join(PROJECT_ROOT, "scripts", "deploy.sh")
    deploy_ps1 = os.path.join(PROJECT_ROOT, "scripts", "deploy.ps1")
    service_file = os.path.join(PROJECT_ROOT, "scripts", "yanashri.service")
    nginx_ssl = os.path.join(PROJECT_ROOT, "frontend", "nginx-ssl.conf")
    render_yaml = os.path.join(PROJECT_ROOT, "render.yaml")

    assert os.path.isfile(deploy_sh)
    assert os.path.isfile(deploy_ps1)
    assert os.path.isfile(service_file)
    assert os.path.isfile(nginx_ssl)
    assert os.path.isfile(render_yaml)

    with open(render_yaml, "r", encoding="utf-8") as f:
        render_cfg = yaml.safe_load(f)
    assert "services" in render_cfg
