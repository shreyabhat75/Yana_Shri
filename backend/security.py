"""Security hardening, rate limiting, and input validation module for YanaShri."""
import os
import time
import threading
from functools import wraps
from flask import request, jsonify
from werkzeug.utils import secure_filename

# File extension whitelist
ALLOWED_VIDEO = {".mp4", ".mov", ".mkv", ".avi"}
ALLOWED_AUDIO = {".wav", ".mp3", ".m4a", ".flac", ".aac", ".ogg"}

# Binary magic signatures for file content verification
FILE_SIGNATURES = {
    ".wav": [(0, b"RIFF")],
    ".mp3": [(0, b"ID3"), (0, b"\xff\xfb"), (0, b"\xff\xf3"), (0, b"\xff\xf2")],
    ".ogg": [(0, b"OggS")],
    ".flac": [(0, b"fLaC")],
    ".mp4": [(4, b"ftyp"), (0, b"\x00\x00\x00")],
    ".mkv": [(0, b"\x1a\x45\xdf\xa3")],
    ".avi": [(0, b"RIFF")],
}


class RateLimiter:
    """Thread-safe sliding-window rate limiter with per-endpoint and IP/user keying."""

    def __init__(self):
        self.lock = threading.Lock()
        self.requests = {}
        self.enabled = os.getenv("RATE_LIMIT_ENABLED", "1").lower() not in ("0", "false", "no")

    def reset(self):
        """Clear all rate limit records (useful for testing)."""
        with self.lock:
            self.requests.clear()

    def _get_client_key(self, by="ip"):
        if by == "user":
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                return auth_header[7:].strip()
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return request.remote_addr or "127.0.0.1"

    def limit(self, limit=60, window_seconds=60, by="ip"):
        """Decorator to rate-limit a Flask route."""
        def decorator(f):
            @wraps(f)
            def wrapper(*args, **kwargs):
                # Allow bypass if testing or rate limiting disabled
                if not self.enabled or request.environ.get("TESTING") or os.getenv("FLASK_ENV") == "testing":
                    return f(*args, **kwargs)

                now = time.time()
                endpoint_key = f"{f.__name__}:{self._get_client_key(by)}"

                with self.lock:
                    history = self.requests.get(endpoint_key, [])
                    # Drop timestamps outside the sliding window
                    history = [t for t in history if now - t < window_seconds]

                    if len(history) >= limit:
                        retry_after = int(window_seconds - (now - history[0])) + 1
                        resp = jsonify({
                            "error": "Rate limit exceeded. Please try again later.",
                            "code": "RATE_LIMIT_EXCEEDED",
                            "retry_after": max(1, retry_after),
                        })
                        resp.status_code = 429
                        resp.headers["Retry-After"] = str(max(1, retry_after))
                        resp.headers["X-RateLimit-Limit"] = str(limit)
                        resp.headers["X-RateLimit-Remaining"] = "0"
                        return resp

                    history.append(now)
                    self.requests[endpoint_key] = history
                    remaining = max(0, limit - len(history))

                result = f(*args, **kwargs)

                # Inject rate limit headers into response if accessible
                if hasattr(result, "headers"):
                    result.headers["X-RateLimit-Limit"] = str(limit)
                    result.headers["X-RateLimit-Remaining"] = str(remaining)
                return result
            return wrapper
        return decorator


limiter = RateLimiter()


def validate_file_content(file_bytes: bytes, filename: str) -> bool:
    """Validate that the file header bytes match the expected extension signature."""
    if not file_bytes:
        return False
    ext = os.path.splitext(filename)[1].lower()
    if ext not in FILE_SIGNATURES:
        return True  # Allow extensions without strict signatures
    sigs = FILE_SIGNATURES[ext]
    for offset, pattern in sigs:
        if len(file_bytes) >= offset + len(pattern):
            if file_bytes[offset:offset + len(pattern)] == pattern:
                return True
    return False


def apply_security_headers(response):
    """Add standard HTTP security headers to outgoing Flask responses."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


def validate_production_secrets():
    """Verify that insecure default secrets are not running in production."""
    env = os.getenv("ENVIRONMENT") or os.getenv("FLASK_ENV") or "development"
    if env.lower() == "production":
        jwt_secret = os.getenv("JWT_SECRET")
        if not jwt_secret or jwt_secret == "yana-shri-dev-secret-change-in-prod":
            raise ValueError(
                "CRITICAL SECURITY ERROR: JWT_SECRET must be set to a secure custom value in production!"
            )


def cleanup_temporary_files(directory: str, max_age_seconds: int = 86400):
    """Purge temporary generated audio/plot files older than max_age_seconds."""
    if not os.path.isdir(directory):
        return 0
    now = time.time()
    deleted_count = 0
    protected_exts = {".db", ".wal", ".shm", ".json"}

    for root, _, files in os.walk(directory):
        for fname in files:
            ext = os.path.splitext(fname)[1].lower()
            if ext in protected_exts:
                continue
            fpath = os.path.join(root, fname)
            try:
                mtime = os.path.getmtime(fpath)
                if now - mtime > max_age_seconds:
                    os.remove(fpath)
                    deleted_count += 1
            except OSError:
                pass
    return deleted_count
