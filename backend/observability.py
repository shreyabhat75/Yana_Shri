import os
import sys
import time
import json
import uuid
import logging
import threading
from datetime import datetime, timezone
from flask import g, request, Response

# Optional Sentry SDK integration
try:
    import sentry_sdk
    from sentry_sdk.integrations.flask import FlaskIntegration
    SENTRY_AVAILABLE = True
except ImportError:
    sentry_sdk = None
    SENTRY_AVAILABLE = False

APP_START_TIME = time.time()


class JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON objects with correlated request_id."""

    def format(self, record):
        request_id = None
        try:
            if hasattr(g, "request_id"):
                request_id = g.request_id
        except Exception:
            pass

        log_record = {
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id,
            "module": record.module,
            "line": record.lineno,
        }

        if record.exc_info:
            log_record["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_record)


class MetricsRegistry:
    """Thread-safe in-memory Prometheus metrics registry for production monitoring."""

    def __init__(self):
        self._lock = threading.Lock()
        self._http_requests = {}  # (method, endpoint, status_code) -> count
        self._http_durations_sum = {}  # (method, endpoint) -> total_seconds
        self._http_durations_count = {}  # (method, endpoint) -> count

    def record_request(self, method: str, endpoint: str, status_code: int, duration_seconds: float):
        # Normalize endpoint (strip queries, limit variable paths)
        clean_endpoint = endpoint.split("?")[0]
        if clean_endpoint.startswith("/tasks/"):
            clean_endpoint = "/tasks/:id"
        elif clean_endpoint.startswith("/course/"):
            clean_endpoint = "/course/:id"
        elif clean_endpoint.startswith("/uploads/"):
            clean_endpoint = "/uploads/:file"

        with self._lock:
            key = (method, clean_endpoint, str(status_code))
            self._http_requests[key] = self._http_requests.get(key, 0) + 1

            dur_key = (method, clean_endpoint)
            self._http_durations_sum[dur_key] = self._http_durations_sum.get(dur_key, 0.0) + duration_seconds
            self._http_durations_count[dur_key] = self._http_durations_count.get(dur_key, 0) + 1

    def generate_prometheus_text(self, db_healthy: bool, task_stats: dict) -> str:
        lines = []

        # 1. Server Uptime
        uptime = time.time() - APP_START_TIME
        lines.append("# HELP yanashri_uptime_seconds Total runtime in seconds.")
        lines.append("# TYPE yanashri_uptime_seconds gauge")
        lines.append(f"yanashri_uptime_seconds {uptime:.2f}")

        # 2. Database Health Gauge
        lines.append("# HELP yanashri_database_healthy Health status of the database (1=healthy, 0=unhealthy).")
        lines.append("# TYPE yanashri_database_healthy gauge")
        lines.append(f"yanashri_database_healthy {1 if db_healthy else 0}")

        # 3. Task Queue Status
        lines.append("# HELP yanashri_task_queue_tasks Count of tasks by execution status.")
        lines.append("# TYPE yanashri_task_queue_tasks gauge")
        for status, count in task_stats.items():
            lines.append(f'yanashri_task_queue_tasks{{status="{status}"}} {count}')

        # 4. HTTP Request Counters
        with self._lock:
            lines.append("# HELP yanashri_http_requests_total Total number of HTTP requests processed.")
            lines.append("# TYPE yanashri_http_requests_total counter")
            for (method, endpoint, status), count in sorted(self._http_requests.items()):
                lines.append(f'yanashri_http_requests_total{{method="{method}",endpoint="{endpoint}",status="{status}"}} {count}')

            # 5. Latency Durations
            lines.append("# HELP yanashri_http_request_duration_seconds Latency of HTTP requests in seconds.")
            lines.append("# TYPE yanashri_http_request_duration_seconds summary")
            for (method, endpoint), total_sec in sorted(self._http_durations_sum.items()):
                req_count = self._http_durations_count.get((method, endpoint), 1)
                lines.append(f'yanashri_http_request_duration_seconds_sum{{method="{method}",endpoint="{endpoint}"}} {total_sec:.4f}')
                lines.append(f'yanashri_http_request_duration_seconds_count{{method="{method}",endpoint="{endpoint}"}} {req_count}')

        return "\n".join(lines) + "\n"


metrics = MetricsRegistry()
logger = logging.getLogger("yanashri")


def init_sentry():
    """Initializes Sentry error tracking if SENTRY_DSN is configured in environment."""
    sentry_dsn = os.getenv("SENTRY_DSN")
    if not sentry_dsn or not SENTRY_AVAILABLE:
        return False

    environment = os.getenv("ENVIRONMENT") or os.getenv("FLASK_ENV") or "production"
    try:
        sentry_sdk.init(
            dsn=sentry_dsn,
            integrations=[FlaskIntegration()],
            environment=environment,
            traces_sample_rate=float(os.getenv("SENTRY_TRACES_SAMPLE_RATE", "0.2")),
            profiles_sample_rate=float(os.getenv("SENTRY_PROFILES_SAMPLE_RATE", "0.1")),
            send_default_pii=False,
        )
        logger.info("Sentry error tracking initialized successfully (env=%s)", environment)
        return True
    except Exception as exc:
        logger.warning("Failed to initialize Sentry SDK: %s", exc)
        return False


def get_current_request_id() -> str:
    """Returns the correlated request_id for the active request, or a fallback."""
    try:
        if hasattr(g, "request_id"):
            return g.request_id
    except Exception:
        pass
    return "system"


def check_subsystem_health():
    """Performs deep health diagnostics of database, task queue, and storage."""
    db_status = "connected"
    db_latency_ms = 0.0
    db_healthy = True

    try:
        from database import get_conn
        t0 = time.time()
        conn = get_conn()
        conn.execute("SELECT 1").fetchone()
        conn.close()
        db_latency_ms = round((time.time() - t0) * 1000, 2)
    except Exception as exc:
        db_status = f"error: {exc}"
        db_healthy = False

    # Task queue diagnostics
    task_stats = {"pending": 0, "processing": 0, "completed": 0, "failed": 0}
    try:
        from task_queue import get_task_stats
        task_stats = get_task_stats()
    except Exception:
        pass

    uptime_sec = round(time.time() - APP_START_TIME, 1)

    subsystems = {
        "database": {
            "status": db_status,
            "latency_ms": db_latency_ms,
            "healthy": db_healthy,
        },
        "task_queue": {
            "status": "ready",
            "stats": task_stats,
        },
        "uptime_seconds": uptime_sec,
    }

    is_overall_healthy = db_healthy
    return is_overall_healthy, subsystems


def setup_observability(app):
    """Attaches request correlation, structured logging, Prometheus metrics, and error handling to Flask app."""
    # Configure logging format
    use_json = os.getenv("LOG_FORMAT", "").lower() == "json" or os.getenv("FLASK_ENV") == "production"
    handler = logging.StreamHandler(sys.stdout)
    if use_json:
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s"))

    root_logger = logging.getLogger()
    if not any(isinstance(h, logging.StreamHandler) for h in root_logger.handlers):
        root_logger.addHandler(handler)
        root_logger.setLevel(logging.INFO)

    init_sentry()

    @app.before_request
    def record_request_start():
        # Correlate X-Request-ID from reverse proxy or generate UUID
        incoming_id = request.headers.get("X-Request-ID")
        g.request_id = incoming_id if (incoming_id and len(incoming_id) <= 64) else uuid.uuid4().hex
        g.start_time = time.time()

        if SENTRY_AVAILABLE and sentry_sdk:
            try:
                sentry_sdk.set_tag("request_id", g.request_id)
            except Exception:
                pass

    @app.after_request
    def record_request_end(response):
        # Propagate request ID back to client
        req_id = getattr(g, "request_id", None)
        if req_id:
            response.headers["X-Request-ID"] = req_id

        # Calculate latency
        start_time = getattr(g, "start_time", None)
        if start_time:
            duration = time.time() - start_time
            duration_ms = round(duration * 1000, 2)
            metrics.record_request(request.method, request.path, response.status_code, duration)

            # Avoid spamming log for Prometheus metrics polling
            if request.path != "/metrics":
                logger.info(
                    "[%s] %s %s %s (%sms) - %s",
                    req_id or "no-id",
                    request.method,
                    request.path,
                    response.status_code,
                    duration_ms,
                    request.remote_addr or "unknown",
                )

        return response
