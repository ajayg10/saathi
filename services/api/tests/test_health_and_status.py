"""Tests for Phase 0 health, versioned status, CORS, and logging."""

import json
import logging

from fastapi.testclient import TestClient

from app.core.logging import JsonLogFormatter
from app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "saathi-api"
    assert "version" in data
    assert "timestamp" in data
    assert "X-Request-ID" in response.headers


def test_api_v1_status_endpoint() -> None:
    response = client.get("/api/v1/status")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "operational"
    assert data["api_version"] == "v1"
    assert data["region"] == "ap-south-1"
    assert data["phase"] == "Phase 0 - Foundation"
    assert data["capabilities"] == {
        "auth_configured": False,
        "ai_enabled": False,
        "telephony_enabled": False,
        "emergency_workflows_enabled": False,
    }


def test_cors_headers_for_allowed_origin() -> None:
    response = client.options(
        "/api/v1/status",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_json_log_formatter() -> None:
    formatter = JsonLogFormatter()
    record = logging.LogRecord(
        name="saathi.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="Structured log test",
        args=(),
        exc_info=None,
    )
    record.request_id = "req-123"
    parsed = json.loads(formatter.format(record))
    assert parsed["level"] == "INFO"
    assert parsed["message"] == "Structured log test"
    assert parsed["request_id"] == "req-123"
