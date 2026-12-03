"""Hybrid ChromaDB + Neo4j semantic search and related memory candidate retrieval service."""

import time
from typing import Any

import numpy as np

from backend.database.chroma_db import ChromaDatabase
from backend.engines.context_extraction import ContextExtractionEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.engines.semantic_matching import (
    SemanticMatchingEngine,
    classify_similarity_band,
    cosine_distance_to_similarity,
)
from backend.models.entity import normalize_entity_name
from backend.models.memory import MemoryRecordResponse
from backend.models.semantic_search import (
    RelatedMemoryCandidate,
    RelatedSearchRequest,
    RelatedSearchResponse,
    SemanticSearchHit,
    SemanticSearchRequest,
    SemanticSearchResponse,
)
from backend.repositories.memory_repository import MemoryRepository
from backend.services.embedding_service import (
    EmbeddingService,
    format_memory_embedding_text,
)
from backend.utils.status_helpers import elapsed_ms


def _direct_cosine_sim(vec_a: list[float], vec_b: list[float]) -> float:
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return round(max(-1.0, min(1.0, float(np.dot(a, b) / denom))), 4)


class SemanticSearchService:
    """Combines SentenceTransformer embeddings, ChromaDB vector search, and authoritative Neo4j lookups."""

    def __init__(
        self,
        *,
        chroma_db: ChromaDatabase,
        memory_repo: MemoryRepository,
        embedding_service: EmbeddingService,
        matching_engine: SemanticMatchingEngine | None = None,
        property_engine: PropertyNormalizationEngine | None = None,
        context_engine: ContextExtractionEngine | None = None,
        default_top_k: int = 5,
        related_threshold: float = 0.65,
        strong_threshold: float = 0.85,
    ) -> None:
        self._chroma = chroma_db
        self._memory_repo = memory_repo
        self._embeddings = embedding_service
        self._prop_engine = property_engine or PropertyNormalizationEngine()
        self._ctx_engine = context_engine or ContextExtractionEngine()
        self._matching = matching_engine or SemanticMatchingEngine(
            property_engine=self._prop_engine,
            context_engine=self._ctx_engine,
            related_threshold=related_threshold,
            strong_threshold=strong_threshold,
        )
        self._default_top_k = default_top_k
        self._related_threshold = related_threshold
        self._strong_threshold = strong_threshold

    def search_semantic(self, request: SemanticSearchRequest) -> SemanticSearchResponse:
        """Execute semantic search over ChromaDB and hydrate authoritative records from Neo4j."""
        start = time.perf_counter()
        top_k = request.top_k or self._default_top_k

        query_vector = self._embeddings.embed_text(request.query)
        where_filter: dict[str, Any] = {}
        if request.entity_id:
            where_filter["entity_id"] = request.entity_id
        if request.property:
            norm_prop, _ = self._prop_engine.normalize(request.property)
            if norm_prop:
                where_filter["property"] = norm_prop
        if request.status:
            where_filter["status"] = request.status

        chroma_hits = self._chroma.query_similar(
            embedding=query_vector,
            top_k=max(top_k * 2, top_k),
            where=where_filter if len(where_filter) == 1 else ({"$and": [{k: v} for k, v in where_filter.items()]} if len(where_filter) > 1 else None),
        )

        # Also check deterministic Neo4j fallback matches (e.g. memories still pending_index)
        seen_ids: set[str] = set()
        hits: list[SemanticSearchHit] = []
        query_lower = request.query.lower()

        for raw_hit in chroma_hits:
            mem_id = raw_hit["memory_id"]
            if mem_id in seen_ids:
                continue
            memory = self._memory_repo.get_by_id(mem_id)
            if memory is None:
                continue
            if request.status and memory.status.value != request.status:
                continue
            if request.status is None:
                if memory.status.value == "archived" and not request.include_archived:
                    continue
                if memory.status.value == "rejected" and not request.include_rejected:
                    continue
            if request.context and not self._ctx_engine.contexts_match(
                request.context, memory.context
            ):
                continue

            seen_ids.add(mem_id)
            sim = cosine_distance_to_similarity(raw_hit.get("distance"), metric="cosine")
            matched_on: list[str] = ["vector_similarity"]
            boost = 0.0

            if normalize_entity_name(memory.entity) in normalize_entity_name(request.query):
                matched_on.append("entity_mention")
                boost += 0.05
            if memory.property.replace("_", " ") in query_lower or memory.property in query_lower:
                matched_on.append("property_mention")
                boost += 0.03

            band = classify_similarity_band(
                sim,
                related_threshold=self._related_threshold,
                strong_threshold=self._strong_threshold,
            )
            hits.append(
                SemanticSearchHit(
                    memory=memory,
                    semantic_similarity=sim,
                    cosine_distance=round(float(raw_hit["distance"]), 4)
                    if raw_hit.get("distance") is not None
                    else None,
                    similarity_band=band,
                    metadata_boost=round(boost, 4),
                    combined_score=round(min(1.0, sim + boost), 4),
                    matched_on=matched_on,
                )
            )

        # Merge unindexed Neo4j memories when relevant so newly added unindexed records are not invisible
        try:
            fallback_mems, _ = self._memory_repo.list_memories(
                entity_id=request.entity_id,
                status=request.status,
                limit=25,
                offset=0,
            )
            unindexed = [m for m in fallback_mems if m.memory_id not in seen_ids]
            if unindexed:
                doc_texts = [
                    format_memory_embedding_text(
                        entity=m.entity,
                        property_name=m.property,
                        value=m.value,
                        context=m.context,
                        raw_text=m.raw_text,
                    )
                    for m in unindexed
                ]
                vectors = self._embeddings.embed_batch(doc_texts)
                for mem, vec in zip(unindexed, vectors):
                    if request.status is None:
                        if mem.status.value == "archived" and not request.include_archived:
                            continue
                        if mem.status.value == "rejected" and not request.include_rejected:
                            continue
                    if request.context and not self._ctx_engine.contexts_match(
                        request.context, mem.context
                    ):
                        continue
                    sim = _direct_cosine_sim(query_vector, vec)
                    if sim < self._related_threshold:
                        continue
                    seen_ids.add(mem.memory_id)
                    matched_on = ["live_embedding_neo4j_fallback"]
                    boost = 0.0
                    if normalize_entity_name(mem.entity) in normalize_entity_name(request.query):
                        matched_on.append("entity_mention")
                        boost += 0.05
                    band = classify_similarity_band(
                        sim,
                        related_threshold=self._related_threshold,
                        strong_threshold=self._strong_threshold,
                    )
                    hits.append(
                        SemanticSearchHit(
                            memory=mem,
                            semantic_similarity=sim,
                            cosine_distance=round(1.0 - sim, 4),
                            similarity_band=band,
                            metadata_boost=round(boost, 4),
                            combined_score=round(min(1.0, sim + boost), 4),
                            matched_on=matched_on,
                        )
                    )
        except Exception:
            pass

        hits.sort(key=lambda h: h.combined_score, reverse=True)
        return SemanticSearchResponse(
            query=request.query,
            model_name=self._embeddings.model_name,
            embedding_dimension=self._embeddings.dimension or 384,
            top_k=top_k,
            results=hits[:top_k],
            processing_time_ms=elapsed_ms(start),
        )

    def find_related_memories(
        self,
        request: RelatedSearchRequest,
        *,
        entity_ambiguous: bool = False,
    ) -> RelatedSearchResponse:
        """Retrieve existing Neo4j memories related to an incoming fact candidate."""
        start = time.perf_counter()
        top_k = request.top_k or self._default_top_k

        canonical_text = format_memory_embedding_text(
            entity=request.entity,
            property_name=request.property,
            value=request.value,
            context=request.context,
            raw_text=request.raw_text,
        )

        sim_by_id: dict[str, float] = {}
        candidate_memories: dict[str, MemoryRecordResponse] = {}
        query_vec: list[float] | None = None

        if self._embeddings.is_available() and canonical_text:
            query_vec = self._embeddings.embed_text(canonical_text)
            chroma_hits = self._chroma.query_similar(
                embedding=query_vec,
                top_k=max(top_k * 2, top_k),
            )
            for hit in chroma_hits:
                mem_id = hit["memory_id"]
                mem = self._memory_repo.get_by_id(mem_id)
                if mem is None or mem.status.value == "archived":
                    continue
                candidate_memories[mem_id] = mem
                sim_by_id[mem_id] = cosine_distance_to_similarity(
                    hit.get("distance"), metric="cosine"
                )

        # Deterministic Neo4j entity/property lookup
        deterministic_matches: list[MemoryRecordResponse] = []
        if request.entity_id:
            by_ent, _ = self._memory_repo.list_memories(
                entity_id=request.entity_id, limit=25, offset=0
            )
            deterministic_matches.extend(by_ent)
        elif request.entity:
            by_name, _ = self._memory_repo.list_memories(
                search=request.entity, limit=25, offset=0
            )
            norm_req_entity = normalize_entity_name(request.entity)
            deterministic_matches.extend(
                m
                for m in by_name
                if normalize_entity_name(m.entity) == norm_req_entity
            )

        unscored_mems: list[MemoryRecordResponse] = []
        for mem in deterministic_matches:
            if mem.status.value == "archived":
                continue
            if mem.memory_id not in candidate_memories:
                candidate_memories[mem.memory_id] = mem
                unscored_mems.append(mem)

        if unscored_mems and query_vec is not None and self._embeddings.is_available():
            texts = [
                format_memory_embedding_text(
                    entity=m.entity,
                    property_name=m.property,
                    value=m.value,
                    context=m.context,
                    raw_text=m.raw_text,
                )
                for m in unscored_mems
            ]
            vecs = self._embeddings.embed_batch(texts)
            for mem, vec in zip(unscored_mems, vecs):
                sim_by_id[mem.memory_id] = _direct_cosine_sim(query_vec, vec)

        candidates: list[RelatedMemoryCandidate] = []
        for mem_id, mem in candidate_memories.items():
            sim = sim_by_id.get(mem_id, 0.0)
            built = self._matching.build_candidate(
                existing_memory=mem,
                semantic_similarity=sim,
                incoming_entity=request.entity,
                incoming_entity_id=request.entity_id,
                incoming_property=request.property,
                incoming_value=request.value,
                incoming_context=request.context,
                entity_ambiguous=entity_ambiguous,
            )
            # Keep if deterministic entity+property match OR meets related threshold
            if (built.same_entity and built.same_property) or sim >= self._related_threshold:
                candidates.append(built)

        candidates.sort(
            key=lambda c: (
                1 if (c.same_entity and c.same_property) else 0,
                c.semantic_similarity,
            ),
            reverse=True,
        )

        return RelatedSearchResponse(
            candidates=candidates[:top_k],
            model_name=self._embeddings.model_name,
            top_k=top_k,
            processing_time_ms=elapsed_ms(start),
        )
