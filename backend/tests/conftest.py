"""Pytest configuration and shared fixtures for MemoryMesh backend tests."""

from pathlib import Path
import sys

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import Settings, get_settings  # noqa: E402


@pytest.fixture(autouse=True)
def clear_settings_cache() -> None:
    """Ensure cached settings do not leak across test cases."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def isolated_settings(tmp_path: Path) -> Settings:
    """Return Settings with unconfigured external credentials and a temp Chroma directory."""
    return Settings(
        app_name="MemoryMesh",
        app_version="0.1.0",
        app_env="test",
        gemini_api_key=None,
        gemini_model="gemini-2.5-flash",
        neo4j_uri=None,
        neo4j_username="neo4j",
        neo4j_password=None,
        chroma_path=tmp_path / "chroma",
        frontend_url="http://localhost:5173",
    )
