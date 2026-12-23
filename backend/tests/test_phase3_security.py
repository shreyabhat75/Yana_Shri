import io
import os
import time
import pytest
from flask import Flask, jsonify
from api import app, make_token, decode_token
from security import (
    RateLimiter,
    validate_file_content,
    apply_security_headers,
    validate_production_secrets,
    cleanup_temporary_files,
)


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_security_headers_present(client):
    """Verify that every response carries standard security headers."""
    resp = client.get("/health")
    assert resp.status_code == 200
    headers = resp.headers
    assert headers.get("X-Content-Type-Options") == "nosniff"
    assert headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert headers.get("X-XSS-Protection") == "1; mode=block"
    assert headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


def test_health_check_endpoint(client):
    """Verify the production /health and /api/health endpoints."""
    for path in ("/health", "/api/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["status"] == "healthy"
        assert data["database"] == "connected"
        assert "environment" in data
        assert "timestamp" in data


def test_magic_byte_audio_validation():
    """Verify audio binary signatures against extensions."""
    # Valid RIFF WAV
    valid_wav = b"RIFF\x24\x08\x00\x00WAVEfmt \x10\x00\x00\x00"
    assert validate_file_content(valid_wav, "sample.wav") is True

    # Fake text file pretending to be WAV
    fake_wav = b"echo 'malicious script' >> /etc/passwd"
    assert validate_file_content(fake_wav, "evil.wav") is False

    # Valid ID3 MP3
    valid_mp3 = b"ID3\x03\x00\x00\x00\x00\x0f\x76"
    assert validate_file_content(valid_mp3, "song.mp3") is True

    # Empty content
    assert validate_file_content(b"", "empty.wav") is False


def test_upload_rejects_fake_extension(client):
    """Verify that /upload rejects files with fake or invalid signatures."""
    fake_data = {
        "file": (io.BytesIO(b"this is not real audio content at all"), "fake.wav"),
    }
    resp = client.post("/upload", data=fake_data, content_type="multipart/form-data")
    assert resp.status_code == 400
    data = resp.get_json()
    assert "error" in data


def test_rate_limiter_logic(monkeypatch):
    """Test the sliding-window rate limiter directly."""
    # CI sets FLASK_ENV=testing, which otherwise bypasses the limiter under test.
    monkeypatch.setenv("FLASK_ENV", "development")
    limiter = RateLimiter()
    limiter.enabled = True

    app_test = Flask("test_limiter")

    @app_test.route("/limited")
    @limiter.limit(limit=3, window_seconds=10)
    def limited_route():
        return jsonify({"ok": True})

    with app_test.test_client() as c:
        # First 3 requests must succeed
        for i in range(3):
            r = c.get("/limited")
            assert r.status_code == 200
            assert r.headers.get("X-RateLimit-Limit") == "3"

        # 4th request must be rate limited with 429
        r4 = c.get("/limited")
        assert r4.status_code == 429
        data = r4.get_json()
        assert data["code"] == "RATE_LIMIT_EXCEEDED"
        assert "Retry-After" in r4.headers
        assert r4.headers.get("X-RateLimit-Remaining") == "0"


def test_jwt_token_lifecycle():
    """Verify secure token creation and decoding."""
    token = make_token("test_user_phase3")
    assert token is not None

    decoded = decode_token(token)
    assert decoded is not None
    assert decoded["username"] == "test_user_phase3"
    assert "exp" in decoded
    assert "iat" in decoded

    # Invalid token fails gracefully
    assert decode_token("invalid.token.here") is None


def test_production_secret_enforcement(monkeypatch):
    """Verify that insecure default secrets fail in production environment."""
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET", "yana-shri-dev-secret-change-in-prod")

    with pytest.raises(ValueError, match="CRITICAL SECURITY ERROR"):
        validate_production_secrets()

    # With secure secret, validation passes
    monkeypatch.setenv("JWT_SECRET", "super-secret-high-entropy-production-key-998877")
    validate_production_secrets()  # should not raise


def test_cleanup_temporary_files(tmp_path):
    """Verify that temporary files older than max age are purged while protected files stay intact."""
    temp_dir = tmp_path / "temp_output"
    temp_dir.mkdir()

    # Old temporary wav
    old_wav = temp_dir / "old_audio.wav"
    old_wav.write_bytes(b"old wav")
    old_time = time.time() - 100000
    os.utime(str(old_wav), (old_time, old_time))

    # Fresh temporary wav
    new_wav = temp_dir / "new_audio.wav"
    new_wav.write_bytes(b"new wav")

    # Protected db and json files
    db_file = temp_dir / "yana.db"
    db_file.write_bytes(b"sqlite db")
    os.utime(str(db_file), (old_time, old_time))

    json_file = temp_dir / "courses.json"
    json_file.write_bytes(b"{}")
    os.utime(str(json_file), (old_time, old_time))

    purged = cleanup_temporary_files(str(temp_dir), max_age_seconds=86400)
    assert purged == 1

    # old_wav was deleted
    assert not old_wav.exists()
    # fresh wav remains
    assert new_wav.exists()
    # db and json remain intact
    assert db_file.exists()
    assert json_file.exists()
