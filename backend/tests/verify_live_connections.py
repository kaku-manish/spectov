"""Standalone real-connectivity verification script for Gemini, Neo4j, and ChromaDB.

Run manually with:
    python -m backend.tests.verify_live_connections
"""

import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import load_settings  # noqa: E402
from backend.database.chroma_db import ChromaDatabase  # noqa: E402
from backend.database.neo4j_db import Neo4jDatabase  # noqa: E402
from backend.services.gemini_service import GeminiService  # noqa: E402


def main() -> int:
    """Execute genuine connectivity checks against configured external services."""
    settings = load_settings()

    gemini = GeminiService(
        api_key=settings.gemini_api_key,
        model_name=settings.gemini_model,
    )
    neo4j = Neo4jDatabase(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
    )
    chroma = ChromaDatabase(persist_directory=settings.chroma_path)

    gemini.initialize()
    neo4j.initialize()
    chroma.initialize()

    try:
        results = {
            "gemini": gemini.check_connection().model_dump(),
            "neo4j": neo4j.check_connection().model_dump(),
            "chromadb": chroma.check_connection().model_dump(),
        }
    finally:
        neo4j.close()

    print(json.dumps(results, indent=2))
    return 0 if results["chromadb"]["available"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
