"""Idempotent Neo4j & ChromaDB schema initialization script.

Usage:
    python -m backend.scripts.initialize_database
"""

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import load_settings  # noqa: E402
from backend.database.chroma_db import ChromaDatabase  # noqa: E402
from backend.database.neo4j_db import Neo4jDatabase  # noqa: E402
from backend.database.schema_init import initialize_neo4j_schema  # noqa: E402
from backend.utils.logger import configure_logging, get_logger  # noqa: E402


def main() -> int:
    """Initialize Neo4j constraints/indexes and ChromaDB persistent collection."""
    settings = load_settings()
    configure_logging(app_env=settings.app_env)
    logger = get_logger("init_db")

    chroma_db = ChromaDatabase(persist_directory=settings.chroma_path)
    chroma_db.initialize()
    chroma_stats = chroma_db.get_collection_stats()

    neo4j_db = Neo4jDatabase(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        database=settings.neo4j_database,
    )
    neo4j_db.initialize()
    try:
        neo4j_result = initialize_neo4j_schema(neo4j_db, raise_on_unavailable=False)
    finally:
        neo4j_db.close()
        chroma_db.close()

    logger.info(
        "Database initialization completed",
        extra={"neo4j": neo4j_result, "chroma": chroma_stats},
    )
    print("Neo4j:", neo4j_result)
    print("ChromaDB:", chroma_stats)
    return 0 if neo4j_result.get("initialized") else 1


if __name__ == "__main__":
    raise SystemExit(main())
