"""Derived vector index management, embedding backfill, and Neo4j reconciliation."""

from typing import Any

from backend.database.chroma_db import ChromaDatabase
from backend.models.context import build_context_identity
from backend.models.memory import MemoryRecordResponse
from backend.repositories.memory_repository import MemoryRepository
from backend.services.embedding_service import (
    EmbeddingService,
    format_memory_embedding_text,
)
from backend.utils.logger import get_logger

logger = get_logger("vector_index")


def build_chroma_metadata(
    *,
    memory_id: str,
    entity_id: str,
    entity_name: str,
    property_name: str,
    context_id: str,
    context_key: str,
    source_id: str,
    status: str,
    embedding_model: str,
    version: int,
    updated_at: str | None,
) -> dict[str, Any]:
    """Build ChromaDB-safe scalar metadata (str, int, float, bool only; no None)."""
    return {
        "memory_id": str(memory_id),
        "entity_id": str(entity_id),
        "entity_name": str(entity_name),
        "property": str(property_name),
        "context_id": str(context_id or "CTX-GLOBAL"),
        "context_key": str(context_key or "global"),
        "source_id": str(source_id),
        "status": str(status),
        "embedding_model": str(embedding_model),
        "version": int(version),
        "updated_at": str(updated_at or ""),
    }


class VectorIndexService:
    """Manages ChromaDB collection lifecycle, indexing, backfill, and reconciliation."""

    def __init__(
        self,
        chroma_db: ChromaDatabase,
        embedding_service: EmbeddingService | None = None,
    ) -> None:
        self._chroma = chroma_db
        self._embeddings = embedding_service

    def has_loaded_embeddings(self) -> bool:
        """Return True when an initialized EmbeddingService with loaded weights is attached."""
        return bool(self._embeddings is not None and self._embeddings.is_loaded)

    def get_collection_stats(self) -> dict[str, Any]:
        """Return current memory_embeddings collection metadata, count, and compatibility."""
        try:
            stats = self._chroma.get_collection_stats()
            expected_dim = self._embeddings.dimension if self._embeddings else 384
            compat = self._chroma.verify_collection_compatibility(
                expected_dimension=expected_dim
            )
            return {**stats, "compatibility": compat}
        except Exception as exc:
            logger.warning(
                "Failed to read ChromaDB collection stats", extra={"error": str(exc)}
            )
            return {
                "available": False,
                "collection_name": "memory_embeddings",
                "record_count": 0,
                "error": str(exc),
            }

    def upsert_vector_record(
        self,
        *,
        memory_id: str,
        embedding: list[float],
        document: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Store a validated embedding vector mapped to a Neo4j memory_id."""
        try:
            return self._chroma.upsert_record(
                memory_id=memory_id,
                embedding=embedding,
                document=document,
                metadata=metadata,
            )
        except ValueError:
            raise
        except Exception as exc:
            logger.warning(
                "Vector upsert deferred; Neo4j remains authoritative",
                extra={"memory_id": memory_id, "error": str(exc)},
            )
            return {"indexed": False, "memory_id": memory_id, "error": str(exc)}

    def index_memory_record(
        self,
        memory: MemoryRecordResponse,
        *,
        memory_repo: MemoryRepository | None = None,
        precomputed_embedding: list[float] | None = None,
    ) -> dict[str, Any]:
        """Generate or store embedding for a confirmed Neo4j memory without ever failing Neo4j."""
        if memory.status.value == "archived":
            self.sync_archived_memory(memory.memory_id)
            return {"indexed": False, "memory_id": memory.memory_id, "status": "archived"}

        if precomputed_embedding is None and (
            self._embeddings is None or not self._embeddings.is_available()
        ):
            if memory_repo is not None:
                try:
                    memory_repo.update_vector_status(
                        memory_id=memory.memory_id,
                        vector_status="index_failed",
                        embedding_model=self._embeddings.model_name if self._embeddings else None,
                    )
                except Exception:
                    pass
            return {
                "indexed": False,
                "memory_id": memory.memory_id,
                "vector_status": "index_failed",
                "error": "Embedding model is unavailable.",
            }

        canonical_text = format_memory_embedding_text(
            entity=memory.entity,
            property_name=memory.property,
            value=memory.value,
            context=memory.context,
            raw_text=memory.raw_text,
        )
        model_name = (
            self._embeddings.model_name
            if self._embeddings
            else "sentence-transformers/all-MiniLM-L6-v2"
        )
        _, _, _, context_key = build_context_identity(memory.context)
        meta = build_chroma_metadata(
            memory_id=memory.memory_id,
            entity_id=memory.entity_id,
            entity_name=memory.entity,
            property_name=memory.property,
            context_id=memory.context_id or "CTX-GLOBAL",
            context_key=context_key,
            source_id=memory.source_id,
            status=memory.status.value,
            embedding_model=model_name,
            version=memory.version,
            updated_at=memory.updated_at,
        )

        try:
            vector = (
                precomputed_embedding
                if precomputed_embedding is not None
                else self._embeddings.embed_text(canonical_text)  # type: ignore[union-attr]
            )
            res = self._chroma.upsert_record(
                memory_id=memory.memory_id,
                embedding=vector,
                document=canonical_text,
                metadata=meta,
            )
            if res.get("indexed") and memory_repo is not None:
                memory_repo.update_vector_status(
                    memory_id=memory.memory_id,
                    vector_status="indexed",
                    embedding_model=model_name,
                )
            return {**res, "vector_status": "indexed" if res.get("indexed") else "index_failed"}
        except Exception as exc:
            logger.warning(
                "Memory embedding indexing failed; Neo4j preserved",
                extra={"memory_id": memory.memory_id, "error": str(exc)},
            )
            if memory_repo is not None:
                try:
                    memory_repo.update_vector_status(
                        memory_id=memory.memory_id,
                        vector_status="index_failed",
                        embedding_model=model_name,
                    )
                except Exception:
                    pass
            return {
                "indexed": False,
                "memory_id": memory.memory_id,
                "vector_status": "index_failed",
                "error": str(exc),
            }

    def backfill_pending_memories(
        self,
        memory_repo: MemoryRepository,
        *,
        include_stale: bool = True,
        batch_size: int = 32,
    ) -> dict[str, Any]:
        """Backfill real embeddings for Neo4j memories missing or stale in ChromaDB."""
        if self._embeddings is None or not self._embeddings.is_available():
            return {
                "success": False,
                "error": (
                    self._embeddings.init_error
                    if self._embeddings
                    else "Embedding service not configured."
                ),
                "processed": 0,
                "indexed": 0,
                "failed": 0,
            }

        reconcile_report = self.reconcile(memory_repo)
        target_ids = set(reconcile_report["pending_index_ids"]) | set(
            reconcile_report["missing_in_chroma_ids"]
        )
        if include_stale:
            target_ids |= set(reconcile_report["stale_in_chroma_ids"])

        # Also retry previously failed memories
        rows = memory_repo.list_for_reconciliation()
        target_rows = [
            row
            for row in rows
            if row.get("status") != "archived"
            and (
                row["memory_id"] in target_ids
                or row.get("vector_status") == "index_failed"
            )
        ]

        if not target_rows:
            return {
                "success": True,
                "processed": 0,
                "indexed": 0,
                "failed": 0,
                "model_name": self._embeddings.model_name,
                "message": "All non-archived memories are already indexed and up to date.",
            }

        indexed_count = 0
        failed_count = 0
        errors: list[str] = []
        model_name = self._embeddings.model_name

        for start in range(0, len(target_rows), max(1, batch_size)):
            chunk = target_rows[start : start + max(1, batch_size)]
            texts: list[str] = []
            valid_rows: list[dict[str, Any]] = []
            for row in chunk:
                ctx_dict = {}
                if row.get("context_json"):
                    import json

                    try:
                        ctx_dict = json.loads(row["context_json"])
                    except Exception:
                        ctx_dict = {}
                text = format_memory_embedding_text(
                    entity=row.get("entity"),
                    property_name=row.get("property"),
                    value=row.get("value"),
                    context=ctx_dict,
                    raw_text=row.get("raw_text"),
                )
                if not text:
                    failed_count += 1
                    continue
                texts.append(text)
                valid_rows.append(row)

            if not texts:
                continue

            try:
                vectors = self._embeddings.embed_batch(texts)
            except Exception as exc:
                failed_count += len(valid_rows)
                errors.append(str(exc))
                for row in valid_rows:
                    try:
                        memory_repo.update_vector_status(
                            memory_id=row["memory_id"],
                            vector_status="index_failed",
                            embedding_model=model_name,
                        )
                    except Exception:
                        pass
                continue

            for row, doc_text, vec in zip(valid_rows, texts, vectors):
                meta = build_chroma_metadata(
                    memory_id=row["memory_id"],
                    entity_id=row.get("entity_id", ""),
                    entity_name=row.get("entity", ""),
                    property_name=row.get("property", ""),
                    context_id=row.get("context_id") or "CTX-GLOBAL",
                    context_key=row.get("context_key") or "global",
                    source_id=row.get("source_id", ""),
                    status=row.get("status", "current"),
                    embedding_model=model_name,
                    version=int(row.get("version") or 1),
                    updated_at=row.get("updated_at"),
                )
                try:
                    res = self._chroma.upsert_record(
                        memory_id=row["memory_id"],
                        embedding=vec,
                        document=doc_text,
                        metadata=meta,
                    )
                    if res.get("indexed"):
                        memory_repo.update_vector_status(
                            memory_id=row["memory_id"],
                            vector_status="indexed",
                            embedding_model=model_name,
                        )
                        indexed_count += 1
                    else:
                        failed_count += 1
                except Exception as exc:
                    failed_count += 1
                    errors.append(f"{row['memory_id']}: {exc}")
                    try:
                        memory_repo.update_vector_status(
                            memory_id=row["memory_id"],
                            vector_status="index_failed",
                            embedding_model=model_name,
                        )
                    except Exception:
                        pass

        return {
            "success": failed_count == 0,
            "processed": len(target_rows),
            "indexed": indexed_count,
            "failed": failed_count,
            "model_name": model_name,
            "errors": errors[:10],
        }

    def sync_archived_memory(self, memory_id: str) -> None:
        """Remove a derived vector record when its authoritative Neo4j memory is archived."""
        try:
            self._chroma.delete_record(memory_id)
        except Exception as exc:
            logger.warning(
                "ChromaDB archive sync skipped; Neo4j archive preserved",
                extra={"memory_id": memory_id, "error": str(exc)},
            )

    def sync_updated_memory(
        self,
        memory: MemoryRecordResponse,
        *,
        memory_repo: MemoryRepository | None = None,
    ) -> dict[str, Any]:
        """Synchronize ChromaDB metadata or vector state after Neo4j updates without failing Neo4j."""
        if memory.status.value == "archived":
            self.sync_archived_memory(memory.memory_id)
            return {"synced": True, "memory_id": memory.memory_id, "action": "archived"}

        model_name = (
            self._embeddings.model_name
            if self._embeddings is not None
            else (memory.embedding_model or "sentence-transformers/all-MiniLM-L6-v2")
        )
        _, _, _, context_key = build_context_identity(memory.context)
        updated_meta = build_chroma_metadata(
            memory_id=memory.memory_id,
            entity_id=memory.entity_id,
            entity_name=memory.entity,
            property_name=memory.property,
            context_id=memory.context_id or "CTX-GLOBAL",
            context_key=context_key,
            source_id=memory.source_id,
            status=memory.status.value,
            embedding_model=model_name,
            version=memory.version,
            updated_at=memory.updated_at,
        )
        try:
            existing = self._chroma.get_record(memory.memory_id)
            if existing is not None:
                ok = self._chroma.update_record_metadata(memory.memory_id, updated_meta)
                return {"synced": ok, "memory_id": memory.memory_id, "action": "metadata_updated"}
            if self.has_loaded_embeddings():
                return self.index_memory_record(memory, memory_repo=memory_repo)
            return {"synced": False, "memory_id": memory.memory_id, "action": "pending_index"}
        except Exception as exc:
            logger.warning(
                "ChromaDB metadata sync failed; Neo4j preserved",
                extra={"memory_id": memory.memory_id, "error": str(exc)},
            )
            if memory_repo is not None:
                try:
                    memory_repo.update_vector_status(
                        memory_id=memory.memory_id,
                        vector_status="index_failed",
                        embedding_model=memory.embedding_model,
                    )
                except Exception:
                    pass
            return {"synced": False, "memory_id": memory.memory_id, "error": str(exc)}

    def reconcile(self, memory_repo: MemoryRepository) -> dict[str, Any]:
        """Compare Neo4j memory records against ChromaDB to detect pending/failed/stale/orphaned vectors."""
        stats = self.get_collection_stats()
        neo4j_rows = memory_repo.list_for_reconciliation()
        chroma_records = self._chroma.list_all_records() if stats.get("available") else {}

        neo4j_by_id = {row["memory_id"]: row for row in neo4j_rows}

        indexed_ids: list[str] = []
        pending_index: list[str] = []
        failed_index: list[str] = []
        missing_in_chroma: list[str] = []
        stale_in_chroma: list[str] = []
        orphaned_in_chroma: list[str] = []

        for memory_id, row in neo4j_by_id.items():
            status = row.get("status")
            vector_status = row.get("vector_status", "pending_index")
            if status == "archived":
                if memory_id in chroma_records:
                    orphaned_in_chroma.append(memory_id)
                continue

            if vector_status == "index_failed":
                failed_index.append(memory_id)

            if memory_id not in chroma_records:
                if vector_status == "indexed":
                    missing_in_chroma.append(memory_id)
                elif vector_status != "index_failed":
                    pending_index.append(memory_id)
            else:
                chroma_meta = chroma_records[memory_id]
                chroma_version = chroma_meta.get("version")
                chroma_updated = chroma_meta.get("updated_at") or None
                row_updated = row.get("updated_at") or None
                chroma_model = chroma_meta.get("embedding_model") or None
                expected_model = self._embeddings.model_name if self._embeddings is not None else None
                if (
                    (chroma_version is not None and chroma_version != row.get("version"))
                    or (row_updated and chroma_updated != row_updated)
                    or (expected_model is not None and chroma_model != expected_model)
                ):
                    stale_in_chroma.append(memory_id)
                else:
                    indexed_ids.append(memory_id)

        for chroma_id in chroma_records:
            if chroma_id not in neo4j_by_id:
                orphaned_in_chroma.append(chroma_id)

        return {
            "collection": stats,
            "neo4j_total": len(neo4j_by_id),
            "chroma_total": len(chroma_records),
            "indexed_count": len(indexed_ids),
            "pending_index_count": len(pending_index),
            "failed_index_count": len(failed_index),
            "missing_in_chroma_count": len(missing_in_chroma),
            "stale_in_chroma_count": len(stale_in_chroma),
            "orphaned_in_chroma_count": len(orphaned_in_chroma),
            "pending_index_ids": pending_index,
            "failed_index_ids": failed_index,
            "missing_in_chroma_ids": missing_in_chroma,
            "stale_in_chroma_ids": stale_in_chroma,
            "orphaned_in_chroma_ids": orphaned_in_chroma,
        }
