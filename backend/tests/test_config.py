"""Unit tests for application configuration and environment variable validation."""

from pathlib import Path

import pytest

from backend.config import BACKEND_DIR, DEFAULT_GEMINI_MODEL, load_settings
from backend.utils.exceptions import ConfigurationError

_ENV_KEYS = (
    "APP_NAME",
    "APP_VERSION",
    "APP_ENV",
    "APP_PHASE",
    "HOST",
    "PORT",
    "GEMINI_API_KEY",
    "GEMINI_MODEL",
    "NEO4J_URI",
    "NEO4J_USERNAME",
    "NEO4J_PASSWORD",
    "NEO4J_DATABASE",
    "CHROMA_PATH",
    "FRONTEND_URL",
)


def _clear_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_defaults_when_env_vars_and_env_file_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Backend configuration loads safe defaults even with no .env file or credentials."""
    _clear_env(monkeypatch)
    settings = load_settings(env_path=tmp_path / "missing.env", load_env_file=True)

    assert settings.app_name == "MemoryMesh"
    assert settings.app_version == "0.1.0"
    assert settings.app_env == "development"
    assert settings.host == "127.0.0.1"
    assert settings.port == 8000
    assert settings.gemini_api_key is None
    assert settings.gemini_model == DEFAULT_GEMINI_MODEL
    assert settings.neo4j_uri is None
    assert settings.neo4j_username == "neo4j"
    assert settings.neo4j_password is None
    assert settings.is_gemini_configured is False
    assert settings.is_neo4j_configured is False
    assert settings.chroma_path == (BACKEND_DIR / "storage" / "chroma").resolve()
    assert "http://localhost:5173" in settings.cors_origins
    assert "http://127.0.0.1:5173" in settings.cors_origins


def test_empty_string_env_vars_normalize_cleanly(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Blank credentials in .env should normalize to None and default model cleanly."""
    _clear_env(monkeypatch)
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "APP_NAME=MemoryMesh",
                "GEMINI_API_KEY=",
                "GEMINI_MODEL=   ",
                "NEO4J_URI=",
                "NEO4J_USERNAME=neo4j",
                "NEO4J_PASSWORD=",
                "NEO4J_DATABASE=",
                "CHROMA_PATH=./storage/chroma",
            ]
        ),
        encoding="utf-8",
    )

    settings = load_settings(env_path=env_file, load_env_file=True)

    assert settings.gemini_api_key is None
    assert settings.gemini_model == DEFAULT_GEMINI_MODEL
    assert settings.neo4j_uri is None
    assert settings.neo4j_password is None
    assert settings.neo4j_database is None
    assert settings.is_gemini_configured is False
    assert settings.is_neo4j_configured is False


def test_invalid_port_raises_configuration_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Invalid PORT values should fail validation cleanly with ConfigurationError."""
    _clear_env(monkeypatch)
    monkeypatch.setenv("PORT", "not_a_number")

    with pytest.raises(ConfigurationError):
        load_settings(env_path=tmp_path / "missing.env", load_env_file=False)


def test_out_of_range_port_raises_configuration_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Out-of-range TCP ports should fail validation."""
    _clear_env(monkeypatch)
    monkeypatch.setenv("PORT", "70000")

    with pytest.raises(ConfigurationError):
        load_settings(env_path=tmp_path / "missing.env", load_env_file=False)


def test_invalid_environment_name_raises_configuration_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Unsupported APP_ENV values should fail validation."""
    _clear_env(monkeypatch)
    monkeypatch.setenv("APP_ENV", "invalid_env")

    with pytest.raises(ConfigurationError):
        load_settings(env_path=tmp_path / "missing.env", load_env_file=False)
