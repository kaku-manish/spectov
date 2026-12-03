"""Unit tests for Gemini, Neo4j, and ChromaDB service connectors."""

from pathlib import Path
from unittest.mock import MagicMock

import httpx
from google.genai import errors as genai_errors
from neo4j.exceptions import (
    AuthError,
    ConfigurationError as Neo4jConfigurationError,
    ServiceUnavailable,
)

from backend.database.chroma_db import ChromaDatabase
from backend.database.neo4j_db import Neo4jDatabase
from backend.models.status import ServiceStatusEnum
from backend.services.gemini_service import GeminiService


def test_gemini_missing_key_reports_not_configured() -> None:
    service = GeminiService(api_key=None, model_name="gemini-2.5-flash")
    status = service.check_connection()

    assert status.status == ServiceStatusEnum.NOT_CONFIGURED
    assert status.configured is False
    assert status.available is False
    assert status.latency_ms is None


def test_gemini_success_returns_connected(monkeypatch) -> None:
    service = GeminiService(api_key="fake-secret-api-key", model_name="gemini-2.5-flash")
    monkeypatch.setattr(service, "_perform_connectivity_ping", lambda: "OK")

    status = service.check_connection()

    assert status.status == ServiceStatusEnum.CONNECTED
    assert status.configured is True
    assert status.available is True
    assert status.latency_ms is not None
    assert "fake-secret-api-key" not in status.model_dump_json()


def test_gemini_handles_invalid_api_key(monkeypatch) -> None:
    service = GeminiService(api_key="bad-key-12345", model_name="gemini-2.5-flash")
    api_error = genai_errors.APIError(
        401,
        {"error": {"message": "API key not valid: bad-key-12345", "status": "UNAUTHENTICATED"}},
    )
    monkeypatch.setattr(service, "_perform_connectivity_ping", MagicMock(side_effect=api_error))

    status = service.check_connection()

    assert status.status == ServiceStatusEnum.ERROR
    assert status.available is False
    assert "authentication" in status.message.lower()
    assert "bad-key-12345" not in (status.error or "")


def test_gemini_handles_quota_rate_limit(monkeypatch) -> None:
    service = GeminiService(api_key="fake-key-xyz", model_name="gemini-2.5-flash")
    quota_error = genai_errors.APIError(
        429,
        {"error": {"message": "Quota exceeded for requests", "status": "RESOURCE_EXHAUSTED"}},
    )
    monkeypatch.setattr(service, "_perform_connectivity_ping", MagicMock(side_effect=quota_error))

    status = service.check_connection()

    assert status.status == ServiceStatusEnum.ERROR
    assert status.available is False
    assert "quota" in status.message.lower()


def test_gemini_handles_unavailable_model(monkeypatch) -> None:
    service = GeminiService(api_key="fake-key-xyz", model_name="gemini-nonexistent")
    model_error = genai_errors.APIError(
        404,
        {"error": {"message": "models/gemini-nonexistent is not found", "status": "NOT_FOUND"}},
    )
    monkeypatch.setattr(service, "_perform_connectivity_ping", MagicMock(side_effect=model_error))

    status = service.check_connection()

    assert status.status == ServiceStatusEnum.ERROR
    assert status.available is False
    assert "model" in status.message.lower()


def test_gemini_handles_network_failure(monkeypatch) -> None:
    service = GeminiService(api_key="fake-key-xyz", model_name="gemini-2.5-flash")
    monkeypatch.setattr(
        service,
        "_perform_connectivity_ping",
        MagicMock(side_effect=httpx.ConnectError("DNS resolution failed")),
    )

    status = service.check_connection()

    assert status.status == ServiceStatusEnum.DISCONNECTED
    assert status.available is False


def test_neo4j_missing_credentials_reports_not_configured() -> None:
    db = Neo4jDatabase(uri=None, username="neo4j", password=None)
    status = db.check_connection()

    assert status.status == ServiceStatusEnum.NOT_CONFIGURED
    assert status.configured is False
    assert status.available is False


def test_neo4j_connected_and_clean_close() -> None:
    mock_session = MagicMock()
    mock_session.run.return_value.single.return_value = {"ok": 1}
    mock_driver = MagicMock()
    mock_driver.session.return_value.__enter__.return_value = mock_session

    db = Neo4jDatabase(uri="bolt://localhost:7687", username="neo4j", password="secret-password")
    db._driver = mock_driver

    status = db.check_connection()
    db.close()

    assert status.status == ServiceStatusEnum.CONNECTED
    assert status.available is True
    assert status.latency_ms is not None
    assert "secret-password" not in status.model_dump_json()
    mock_driver.verify_connectivity.assert_called_once()
    mock_driver.close.assert_called_once()


def test_neo4j_handles_auth_error() -> None:
    mock_driver = MagicMock()
    mock_driver.verify_connectivity.side_effect = AuthError("Invalid credentials")

    db = Neo4jDatabase(uri="bolt://localhost:7687", username="neo4j", password="wrong-password")
    db._driver = mock_driver

    status = db.check_connection()

    assert status.status == ServiceStatusEnum.ERROR
    assert status.available is False
    assert "authentication" in status.message.lower()
    assert "wrong-password" not in (status.error or "")


def test_neo4j_handles_unavailable_instance() -> None:
    mock_driver = MagicMock()
    mock_driver.verify_connectivity.side_effect = ServiceUnavailable("Connection refused")

    db = Neo4jDatabase(uri="bolt://localhost:7687", username="neo4j", password="pw")
    db._driver = mock_driver

    status = db.check_connection()

    assert status.status == ServiceStatusEnum.DISCONNECTED
    assert status.available is False


def test_neo4j_handles_invalid_uri_during_init(monkeypatch) -> None:
    monkeypatch.setattr(
        "backend.database.neo4j_db.GraphDatabase.driver",
        MagicMock(side_effect=Neo4jConfigurationError("Unsupported URI scheme")),
    )
    db = Neo4jDatabase(uri="invalid://localhost", username="neo4j", password="pw")
    db.initialize()
    status = db.check_connection()

    assert status.status == ServiceStatusEnum.ERROR
    assert status.available is False


def test_chromadb_persistent_storage_survives_restart(tmp_path: Path) -> None:
    storage_dir = tmp_path / "chroma_store"

    first_instance = ChromaDatabase(persist_directory=storage_dir)
    first_instance.initialize()
    first_status = first_instance.check_connection()

    assert first_status.status == ServiceStatusEnum.CONNECTED
    assert first_status.available is True
    assert storage_dir.exists()
    assert (storage_dir / "chroma.sqlite3").exists()

    # Re-open a fresh PersistentClient on the same directory to verify persistence across restarts.
    second_instance = ChromaDatabase(persist_directory=storage_dir)
    second_instance.initialize()
    second_status = second_instance.check_connection()

    assert second_status.status == ServiceStatusEnum.CONNECTED
    assert second_status.available is True


def test_chromadb_handles_initialization_failure(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "backend.database.chroma_db.chromadb.PersistentClient",
        MagicMock(side_effect=RuntimeError("Disk permission denied")),
    )
    db = ChromaDatabase(persist_directory=tmp_path / "broken_chroma")
    db.initialize()
    status = db.check_connection()

    assert status.status == ServiceStatusEnum.ERROR
    assert status.available is False
    assert "permission denied" in (status.error or "").lower()
