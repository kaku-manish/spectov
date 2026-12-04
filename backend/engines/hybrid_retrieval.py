"""Phase 5 hybrid Neo4j graph + ChromaDB semantic retrieval engine."""

from typing import Any

from backend.database.chroma_db import ChromaDatabase
from backend.engines.context_extraction import ContextExtractionEngine
from backend.engines.graph_retrieval import GraphRetrievalEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.engines.semantic_matching import cosine_distance_to_similarity
from backend.models.memory import MemoryRecordResponse
from backend.models.query import QueryIntent, StructuredQuery
from backend.models.source import SourceResponse
from backend.repositories.memory_repository import MemoryRepository
from backend.repositories.source_repository import SourceRepository
from backend.services.embedding_service import EmbeddingService
from backend.utils.exceptions import ServiceUnavailableError


class HybridRetrievalEngine:
    """Combines structured Neo4j graph retrieval and ChromaDB vector similarity with Neo4j hydration."""

    def __init__(
        self,
        *,
        graph_retrieval: GraphRetrievalEngine,
        chroma_db: ChromaDatabase,
        memory_repo: MemoryRepository,
        source_repo: SourceRepository,
        embedding_service: EmbeddingService,
        property_engine: PropertyNormalizationEngine | None = None,
        context_engine: ContextExtractionEngine | None = None,
    ) -> None:
        self._graph = graph_retrieval
        self._chroma = chroma_db
        self._memory_repo = memory_repo
        self._source_repo = source_repo
        self._embeddings = embedding_service
        self._prop_engine = property_engine or PropertyNormalizationEngine()
        self._ctx_engine = context_engine or ContextExtractionEngine()

    def retrieve(
        self,
        structured_query: StructuredQuery,
        *,
        top_k: int = 10,
    ) -> dict[str, Any]:
        """Execute dual-path Neo4j + ChromaDB candidate retrieval and return deduplicated Neo4j-hydrated candidates."""
        graph_memories, source_lookup = self._graph.retrieve_graph_candidates(structured_query)
        merged: dict[str, MemoryRecordResponse] = {
            m.memory_id: m for m in graph_memories
        }
        sources_used: dict[str, set[str]] = {
            m.memory_id: {"graph"} for m in graph_memories
        }
        vector_sims: dict[str, float] = {}
        vector_count = 0

        # Vector retrieval path (hydrated strictly via Neo4j, never trusting stale Chroma metadata)
        try:
            if self._embeddings is not None:
                query_vec = self._embeddings.embed_text(structured_query.original_question)
                raw_hits = self._chroma.query_similar(
                    embedding=query_vec,
                    top_k=max(top_k, 10),
                    where=None,
                )
                vector_count = len(raw_hits)
                for hit in raw_hits:
                    mid = hit["memory_id"]
                    sim = cosine_distance_to_similarity(hit.get("distance", 1.0))
                    vector_sims[mid] = max(vector_sims.get(mid, 0.0), sim)
                    sources_used.setdefault(mid, set()).add("vector")
                    if mid not in merged:
                        hydrated = self._memory_repo.get_by_id(mid)
                        if hydrated is not None:
                            merged[mid] = hydrated
                            if hydrated.source_id and hydrated.source_id not in source_lookup:
                                try:
                                    src = self._source_repo.get_by_id(hydrated.source_id)
                                    if src is not None:
                                        source_lookup[hydrated.source_id] = src
                                except Exception:
                                    pass
        except (ServiceUnavailableError, Exception):
            # Cleanly continue with authoritative Neo4j graph candidates if Chroma/embeddings fail
            pass

        # If query explicitly references unknown entity (e.g. "Server Q"), drop unrelated vector noise
        if structured_query.entities and not structured_query.resolved_entity_ids:
            # No resolved Neo4j entity matched requested entities: remove unrelated entities fetched by broad vector search
            requested_norm = {
                " ".join(e.lower().split()) for e in structured_query.entities
            }
            filtered_merged: dict[str, MemoryRecordResponse] = {}
            for mid, mem in merged.items():
                mem_ent_norm = " ".join(mem.entity.lower().split())
                if mem_ent_norm in requested_norm:
                    filtered_merged[mid] = mem
            merged = filtered_merged
        elif (
            structured_query.resolved_entity_ids
            and structured_query.query_intent
            not in {QueryIntent.DEPENDENCY_IMPACT, QueryIntent.GENERAL_MEMORY_SEARCH}
        ):
            # Keep retrieval scoped to the explicitly resolved target entity/entities
            allowed_eids = set(structured_query.resolved_entity_ids)
            merged = {
                mid: mem
                for mid, mem in merged.items()
                if mem.entity_id in allowed_eids
            }

        return {
            "memories": list(merged.values()),
            "source_lookup": source_lookup,
            "retrieval_sources": {
                mid: sorted(list(tags)) for mid, tags in sources_used.items()
            },
            "semantic_similarities": vector_sims,
            "graph_candidate_count": len(graph_memories),
            "vector_candidate_count": vector_count,
            "merged_candidate_count": len(merged),
        }
