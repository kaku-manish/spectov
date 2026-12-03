"""Inspect Neo4j vs ChromaDB vector index synchronization status.

Usage:
    python -m backend.scripts.reconcile_vector_index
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
from backend.repositories.memory_repository import MemoryRepository  # noqa: E402
from backend.services.embedding_service import EmbeddingService  # noqa: E402
from backend.services.vector_index_service import VectorIndexService  # noqa: E402


def main() -> int:
    settings = load_settings()
    neo4j_db = Neo4jDatabase(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        database=settings.neo4j_database,
    )
    chroma_db = ChromaDatabase(persist_directory=settings.chroma_path)
    embedding_service = EmbeddingService(
        model_name=settings.embedding_model,
        device=settings.embedding_device,
        batch_size=settings.embedding_batch_size,
    )
    neo4j_db.initialize()
    chroma_db.initialize()

    try:
        memory_repo = MemoryRepository(neo4j_db)
        vector_service = VectorIndexService(chroma_db, embedding_service)
        report = vector_service.reconcile(memory_repo)
        print(json.dumps(report, indent=2))
        return 0
    finally:
        neo4j_db.close()
        chroma_db.close()


if __name__ == "__main__":
    raise SystemExit(main())
