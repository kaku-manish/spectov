"""Tests for FastAPI health, CORS, error handling, and system status endpoints."""

from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import create_app
from backend.models.status import ServiceStatusEnum
from backend.utils.status_helpers import build_service_status


def _assert_status_payload_shape(payload: dict, expected_service: str) -> None:
    required_keys = {
        "service",
        "display_name",
        "status",
        "configured",
        "available",
        "latency_ms",
        "checked_at",
        "message",
        "error",
        "details",
    }
    assert required_keys.issubset(payload.keys())
    assert payload["service"] == expected_service
    assert payload["status"] in {item.value for item in ServiceStatusEnum}
    assert isinstance(payload["configured"], bool)
    assert isinstance(payload["available"], bool)
    assert isinstance(payload["checked_at"], str)
    assert isinstance(payload["message"], str)
    assert isinstance(payload["details"], dict)


def test_health_endpoint_returns_expected_metadata(isolated_settings: Settings) -> None:
    """GET /api/health returns app name, version, phase, and backend availability."""
    app = create_app(settings=isolated_settings)

    with TestClient(app) as client:
        response = client.get("/api/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["app_name"] == "MemoryMesh"
    assert data["version"] == "0.1.0"
    assert data["environment"] == "test"
    assert data["backend_available"] is True
    assert data["initialization_status"] == "initialized"
    assert "timestamp" in data


def test_root_endpoint_and_cors_headers(isolated_settings: Settings) -> None:
    """Root endpoint responds cleanly and CORS allows configured local frontend origin."""
    app = create_app(settings=isolated_settings)

    with TestClient(app) as client:
        response = client.get("/", headers={"Origin": "http://localhost:5173"})

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert response.json()["health"] == "/api/health"


def test_system_status_starts_without_external_credentials(isolated_settings: Settings) -> None:
    """Backend starts and reports Not Configured for missing Gemini/Neo4j credentials."""
    app = create_app(settings=isolated_settings)

    with TestClient(app) as client:
        status_resp = client.get("/api/status")
        gemini_resp = client.get("/api/status/gemini")
        neo4j_resp = client.get("/api/status/neo4j")
        chroma_resp = client.get("/api/status/chromadb")

    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["overall_status"] == "degraded"
    assert set(status_data["services"].keys()) == {"backend", "gemini", "neo4j", "chromadb"}

    _assert_status_payload_shape(status_data["services"]["backend"], "backend")
    _assert_status_payload_shape(status_data["services"]["gemini"], "gemini")
    _assert_status_payload_shape(status_data["services"]["neo4j"], "neo4j")
    _assert_status_payload_shape(status_data["services"]["chromadb"], "chromadb")

    assert status_data["services"]["backend"]["status"] == "Connected"
    assert status_data["services"]["gemini"]["status"] == "Not Configured"
    assert status_data["services"]["neo4j"]["status"] == "Not Configured"
    assert status_data["services"]["chromadb"]["status"] == "Connected"

    assert gemini_resp.status_code == 200
    assert gemini_resp.json()["status"] == "Not Configured"
    assert neo4j_resp.status_code == 200
    assert neo4j_resp.json()["status"] == "Not Configured"
    assert chroma_resp.status_code == 200
    assert chroma_resp.json()["status"] == "Connected"


def test_system_status_healthy_when_all_services_connected(
    isolated_settings: Settings, monkeypatch
) -> None:
    """GET /api/status reports healthy when every service check succeeds."""
    app = create_app(settings=isolated_settings)

    with TestClient(app) as client:
        monkeypatch.setattr(
            app.state.gemini_service,
            "check_connection",
            lambda: build_service_status(
                service="gemini",
                display_name="Gemini AI",
                status=ServiceStatusEnum.CONNECTED,
                configured=True,
                available=True,
                latency_ms=42.5,
                message="Connected to Gemini.",
            ),
        )
        monkeypatch.setattr(
            app.state.neo4j_db,
            "check_connection",
            lambda: build_service_status(
                service="neo4j",
                display_name="Neo4j Graph Database",
                status=ServiceStatusEnum.CONNECTED,
                configured=True,
                available=True,
                latency_ms=18.0,
                message="Connected to Neo4j.",
            ),
        )

        response = client.get("/api/status")

    assert response.status_code == 200
    data = response.json()
    assert data["overall_status"] == "healthy"
    assert data["services"]["gemini"]["status"] == "Connected"
    assert data["services"]["neo4j"]["status"] == "Connected"
    assert data["services"]["chromadb"]["status"] == "Connected"


def test_unhandled_exception_returns_sanitized_json(isolated_settings: Settings) -> None:
    """Centralized exception handler hides raw stack traces from HTTP responses."""
    app = create_app(settings=isolated_settings)

    @app.get("/api/test-boom")
    async def boom_route() -> None:
        raise RuntimeError("secret_password_should_not_leak")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/test-boom")

    assert response.status_code == 500
    body = response.json()
    assert body == {
        "error": "Internal server error",
        "detail": "An unexpected internal error occurred.",
    }
    assert "secret_password_should_not_leak" not in response.text
