"""Backfill ChromaDB embeddings for existing Neo4j memories marked pending_index or stale.

Usage:
    python -m backend.scripts.backfill_embeddings
"""

import argparse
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
    parser = argparse.ArgumentParser(description="Backfill ChromaDB embeddings from Neo4j.")
    parser.add_argument(
        "--skip-stale",
        action="store_true",
        help="Only backfill pending/missing memories and skip stale records.",
    )
    args = parser.parse_args()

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
    embedding_service.initialize()

    try:
        memory_repo = MemoryRepository(neo4j_db)
        vector_service = VectorIndexService(chroma_db, embedding_service)
        result = vector_service.backfill_pending_memories(
            memory_repo,
            include_stale=not args.skip_stale,
            batch_size=settings.embedding_batch_size,
        )
        print(json.dumps(result, indent=2))
        return 0 if result.get("success") else 1
    finally:
        neo4j_db.close()
        chroma_db.close()


if __name__ == "__main__":
    raise SystemExit(main())
