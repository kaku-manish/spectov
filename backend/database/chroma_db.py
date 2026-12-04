"""ChromaDB persistent local storage manager and Phase 2 vector index preparation."""

import math
import os
import time
from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from backend.models.status import ServiceStatusEnum, ServiceStatusResponse
from backend.utils.logger import get_logger
from backend.utils.status_helpers import (
    build_service_status,
    elapsed_ms,
    sanitize_error_message,
)

logger = get_logger("chromadb")

MEMORY_EMBEDDINGS_COLLECTION = "memory_embeddings"
COLLECTION_METADATA = {
    "hnsw:space": "cosine",
    "description": "MemoryMesh derived semantic search index (Neo4j is authoritative)",
    "schema_version": "phase2",
}


class ChromaDatabase:
    """Manages persistent ChromaDB storage and derived vector index preparation."""

    def __init__(
        self,
        persist_directory: Path | str,
        expected_dimension: int | None = None,
    ) -> None:
        self._persist_directory = Path(persist_directory).resolve()
        self._expected_dimension = expected_dimension
        self._client: Any | None = None
        self._collection: Any | None = None
        self._init_error: str | None = None

    @property
    def persist_directory(self) -> Path:
        """Return resolved persistent storage directory path."""
        return self._persist_directory

    @property
    def is_initialized(self) -> bool:
        """Return True if the PersistentClient has been initialized."""
        return self._client is not None

    @property
    def expected_dimension(self) -> int | None:
        """Return expected embedding vector dimension if configured or observed."""
        return self._expected_dimension

    def initialize(self) -> None:
        """Create storage directory, initialize PersistentClient, and prepare collection."""
        try:
            self._persist_directory.mkdir(parents=True, exist_ok=True)
            if not self._persist_directory.is_dir():
                raise NotADirectoryError(
                    f"ChromaDB storage path is not a directory: {self._persist_directory}"
                )
            self._client = chromadb.PersistentClient(
                path=str(self._persist_directory),
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            # Explicitly set embedding_function=None so ChromaDB never downloads or runs
            # an implicit default embedding model in Phase 2.
            self._collection = self._client.get_or_create_collection(
                name=MEMORY_EMBEDDINGS_COLLECTION,
                metadata=COLLECTION_METADATA,
                embedding_function=None,
            )
            self._init_error = None
            logger.info(
                "ChromaDB persistent client initialized",
                extra={
                    "service": "chromadb",
                    "path": str(self._persist_directory),
                    "collection": MEMORY_EMBEDDINGS_COLLECTION,
                },
            )
        except Exception as exc:
            self._client = None
            self._collection = None
            self._init_error = sanitize_error_message(str(exc))
            logger.error(
                "Failed to initialize ChromaDB persistent client",
                extra={
                    "service": "chromadb",
                    "path": str(self._persist_directory),
                    "error": self._init_error,
                },
            )

    def close(self) -> None:
        """Release local references to ChromaDB client, collection, and underlying SQLite handles."""
        client = self._client
        self._collection = None
        self._client = None
        if client is not None:
            try:
                system = getattr(client, "_system", None)
                if system is not None and hasattr(system, "stop"):
                    system.stop()
                ident = getattr(client, "_identifier", None)
                from chromadb.api.client import SharedSystemClient
                if ident and ident in getattr(SharedSystemClient, "_identifier_to_system", {}):
                    SharedSystemClient._identifier_to_system.pop(ident, None)
            except Exception:
                pass

    def ensure_collection(self) -> Any | None:
        """Ensure PersistentClient and memory_embeddings collection are ready."""
        if self._client is None or self._collection is None:
            self.initialize()
        return self._collection

    def _validate_embedding(self, embedding: list[float]) -> list[float]:
        if not isinstance(embedding, list) or len(embedding) == 0:
            raise ValueError("Embedding vector must be a non-empty list of floats.")
        cleaned: list[float] = []
        for val in embedding:
            if not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(float(val)):
                raise ValueError("Embedding vector must contain only finite numeric values.")
            cleaned.append(float(val))

        if self._expected_dimension is not None and len(cleaned) != self._expected_dimension:
            raise ValueError(
                f"Embedding vector dimension {len(cleaned)} does not match expected dimension {self._expected_dimension}."
            )
        if self._expected_dimension is None:
            # Check existing records if any exist, otherwise lock in first seen dimension.
            col = self.ensure_collection()
            if col is not None and col.count() > 0:
                sample = col.peek(limit=1)
                sample_embeddings = sample.get("embeddings")
                if (
                    sample_embeddings is not None
                    and len(sample_embeddings) > 0
                    and len(sample_embeddings[0]) != len(cleaned)
                ):
                    raise ValueError(
                        f"Embedding vector dimension {len(cleaned)} does not match existing index dimension {len(sample_embeddings[0])}."
                    )
            self._expected_dimension = len(cleaned)
        return cleaned

    def add_record(
        self,
        *,
        memory_id: str,
        embedding: list[float],
        document: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Insert a validated vector record mapped to Neo4j memory_id."""
        col = self.ensure_collection()
        if col is None:
            return {"indexed": False, "error": self._init_error or "ChromaDB unavailable"}
        validated = self._validate_embedding(embedding)
        record_meta = {"memory_id": memory_id, **(metadata or {})}
        col.add(
            ids=[memory_id],
            embeddings=[validated],
            documents=[document],
            metadatas=[record_meta],
        )
        return {"indexed": True, "memory_id": memory_id, "dimension": len(validated)}

    def upsert_record(
        self,
        *,
        memory_id: str,
        embedding: list[float],
        document: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Insert or update a validated vector record mapped to Neo4j memory_id."""
        col = self.ensure_collection()
        if col is None:
            return {"indexed": False, "error": self._init_error or "ChromaDB unavailable"}
        validated = self._validate_embedding(embedding)
        record_meta = {"memory_id": memory_id, **(metadata or {})}
        col.upsert(
            ids=[memory_id],
            embeddings=[validated],
            documents=[document],
            metadatas=[record_meta],
        )
        return {"indexed": True, "memory_id": memory_id, "dimension": len(validated)}

    def get_record(self, memory_id: str) -> dict[str, Any] | None:
        """Retrieve stored vector metadata/document for a given memory_id."""
        col = self.ensure_collection()
        if col is None:
            return None
        result = col.get(ids=[memory_id], include=["metadatas", "documents"])
        ids = result.get("ids") or []
        if not ids:
            return None
        metadatas = result.get("metadatas") or [{}]
        documents = result.get("documents") or [""]
        return {
            "memory_id": ids[0],
            "document": documents[0] if documents else "",
            "metadata": metadatas[0] if metadatas else {},
        }

    def update_record_metadata(
        self,
        memory_id: str,
        metadata: dict[str, Any],
    ) -> bool:
        """Update metadata on an existing vector record if present."""
        col = self.ensure_collection()
        if col is None:
            return False
        existing = self.get_record(memory_id)
        if existing is None:
            return False
        merged_meta = {**existing.get("metadata", {}), **metadata, "memory_id": memory_id}
        col.update(ids=[memory_id], metadatas=[merged_meta])
        return True

    def delete_record(self, memory_id: str) -> bool:
        """Delete a vector record from ChromaDB when archiving/removing derived index data."""
        col = self.ensure_collection()
        if col is None:
            return False
        existing = self.get_record(memory_id)
        if existing is None:
            return False
        col.delete(ids=[memory_id])
        return True

    def query_similar(
        self,
        *,
        embedding: list[float],
        top_k: int = 5,
        where: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Query ChromaDB for top-k nearest vectors using cosine distance."""
        col = self.ensure_collection()
        if col is None:
            return []
        total_count = int(col.count())
        if total_count == 0:
            return []
        validated = self._validate_embedding(embedding)
        n_results = max(1, min(int(top_k), total_count))
        kwargs: dict[str, Any] = {
            "query_embeddings": [validated],
            "n_results": n_results,
            "include": ["metadatas", "documents", "distances"],
        }
        if where:
            kwargs["where"] = where

        raw = col.query(**kwargs)
        ids_list = (raw.get("ids") or [[]])[0]
        distances_list = (raw.get("distances") or [[]])[0]
        metadatas_list = (raw.get("metadatas") or [[]])[0]
        documents_list = (raw.get("documents") or [[]])[0]

        hits: list[dict[str, Any]] = []
        for idx, mem_id in enumerate(ids_list):
            hits.append(
                {
                    "memory_id": mem_id,
                    "distance": float(distances_list[idx]) if idx < len(distances_list) else None,
                    "metadata": metadatas_list[idx] if idx < len(metadatas_list) and metadatas_list[idx] else {},
                    "document": documents_list[idx] if idx < len(documents_list) else "",
                }
            )
        return hits

    def verify_collection_compatibility(self, expected_dimension: int | None = 384) -> dict[str, Any]:
        """Verify memory_embeddings uses cosine distance and compatible dimensions without destroying data."""
        col = self.ensure_collection()
        if col is None:
            return {
                "compatible": False,
                "reason": self._init_error or "Collection unavailable",
            }
        meta = dict(col.metadata or {})
        space = meta.get("hnsw:space", "l2")
        if space != "cosine":
            return {
                "compatible": False,
                "reason": f"Collection distance metric is '{space}', expected 'cosine'. Non-destructive migration recommended.",
                "space": space,
            }
        count = int(col.count())
        if count > 0 and expected_dimension is not None:
            sample = col.peek(limit=1)
            sample_embs = sample.get("embeddings")
            if (
                sample_embs is not None
                and len(sample_embs) > 0
                and len(sample_embs[0]) != expected_dimension
            ):
                return {
                    "compatible": False,
                    "reason": f"Existing vector dimension {len(sample_embs[0])} != expected {expected_dimension}.",
                    "dimension": len(sample_embs[0]),
                }
        return {
            "compatible": True,
            "space": space,
            "collection_name": col.name,
            "record_count": count,
        }

    def list_all_records(self) -> dict[str, dict[str, Any]]:
        """Return a mapping of memory_id -> stored metadata from ChromaDB."""
        col = self.ensure_collection()
        if col is None:
            return {}
        data = col.get(include=["metadatas"])
        ids = data.get("ids") or []
        metadatas = data.get("metadatas") or []
        return {
            item_id: (metadatas[idx] if idx < len(metadatas) and metadatas[idx] else {})
            for idx, item_id in enumerate(ids)
        }

    def get_collection_stats(self) -> dict[str, Any]:
        """Return safe collection metadata without raising if ChromaDB is unavailable."""
        col = self.ensure_collection()
        if col is None:
            return {
                "available": False,
                "collection_name": MEMORY_EMBEDDINGS_COLLECTION,
                "record_count": 0,
                "metadata": COLLECTION_METADATA,
                "error": self._init_error or "ChromaDB unavailable",
            }
        return {
            "available": True,
            "collection_name": col.name,
            "record_count": int(col.count()),
            "metadata": dict(col.metadata or COLLECTION_METADATA),
            "storage_path": str(self._persist_directory),
        }

    def check_connection(self) -> ServiceStatusResponse:
        """Verify ChromaDB storage accessibility, client heartbeat, and collection readiness."""
        start = time.perf_counter()

        if self._client is None or self._collection is None:
            self.initialize()

        if self._client is None:
            return build_service_status(
                service="chromadb",
                display_name="ChromaDB Vector Database",
                status=ServiceStatusEnum.ERROR,
                configured=True,
                available=False,
                latency_ms=elapsed_ms(start),
                message="ChromaDB persistent storage failed to initialize.",
                error=self._init_error or "Unable to initialize ChromaDB client.",
                details={"storage_path": str(self._persist_directory)},
            )

        try:
            if not self._persist_directory.exists() or not os.access(
                self._persist_directory, os.R_OK | os.W_OK
            ):
                raise PermissionError(
                    "ChromaDB persistent directory is not readable and writable."
                )

            heartbeat_ns = self._client.heartbeat()
            collections = self._client.list_collections()
            record_count = int(self._collection.count()) if self._collection is not None else 0
            latency = elapsed_ms(start)

            logger.info(
                "ChromaDB health check succeeded",
                extra={
                    "service": "chromadb",
                    "latency_ms": latency,
                    "collection_count": len(collections),
                },
            )
            return build_service_status(
                service="chromadb",
                display_name="ChromaDB Vector Database",
                status=ServiceStatusEnum.CONNECTED,
                configured=True,
                available=True,
                latency_ms=latency,
                message="Connected to persistent ChromaDB storage.",
                details={
                    "storage_path": str(self._persist_directory),
                    "collection_count": len(collections),
                    "active_collection": MEMORY_EMBEDDINGS_COLLECTION,
                    "vector_records": record_count,
                    "heartbeat": int(heartbeat_ns),
                },
            )
        except Exception as exc:
            latency = elapsed_ms(start)
            error_msg = sanitize_error_message(str(exc))
            logger.error(
                "ChromaDB health check failed",
                extra={"service": "chromadb", "error": error_msg},
            )
            return build_service_status(
                service="chromadb",
                display_name="ChromaDB Vector Database",
                status=ServiceStatusEnum.ERROR,
                configured=True,
                available=False,
                latency_ms=latency,
                message="ChromaDB storage check failed.",
                error=error_msg,
                details={"storage_path": str(self._persist_directory)},
            )
