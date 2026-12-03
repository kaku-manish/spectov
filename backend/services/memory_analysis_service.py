"""Read-only AI memory analysis preview and user-confirmed persistence orchestration."""

from datetime import datetime, timedelta, timezone
import threading
import time
from typing import Any
from uuid import uuid4

from backend.engines.entity_resolution import EntityResolutionEngine
from backend.engines.extraction import ExtractionEngine
from backend.models.analysis import (
    AnalysisPreviewResponse,
    AnalyzeMemoryRequest,
    AnalyzedFactItem,
    ConfirmAnalysisRequest,
    ConfirmAnalysisResponse,
    EntityResolutionResult,
)
from backend.models.decision import (
    DecisionApplyRequest,
    DecisionOperation,
    MemoryDecisionResponse,
)
from backend.models.memory import MemoryCreateRequest, MemoryRecordResponse, MemoryStatus
from backend.models.reasoning import DependencyImpactItem, ReasoningEvaluateRequest
from backend.models.semantic_search import RelatedMemoryCandidate, RelatedSearchRequest
from backend.repositories.memory_repository import MemoryRepository
from backend.services.entity_service import EntityService
from backend.services.memory_service import MemoryService
from backend.services.semantic_search_service import SemanticSearchService
from backend.services.source_service import SourceService
from backend.services.vector_index_service import VectorIndexService
from backend.utils.exceptions import (
    DuplicateResourceError,
    NotFoundError,
    ServiceUnavailableError,
    ValidationDomainError,
)
from backend.utils.logger import get_logger
from backend.utils.status_helpers import elapsed_ms, utc_now_iso

logger = get_logger("memory_analysis")


class MemoryAnalysisService:
    """Coordinates natural-language extraction preview and confirmed Neo4j + ChromaDB storage."""

    def __init__(
        self,
        *,
        extraction_engine: ExtractionEngine,
        entity_resolution_engine: EntityResolutionEngine,
        semantic_search_service: SemanticSearchService,
        memory_service: MemoryService,
        entity_service: EntityService,
        source_service: SourceService,
        vector_index_service: VectorIndexService,
        memory_repo: MemoryRepository,
        reasoning_service: Any = None,
        resolution_service: Any = None,
        session_ttl_seconds: int = 1800,
    ) -> None:
        self._extractor = extraction_engine
        self._entity_resolver = entity_resolution_engine
        self._search = semantic_search_service
        self._memories = memory_service
        self._entities = entity_service
        self._sources = source_service
        self._vectors = vector_index_service
        self._memory_repo = memory_repo
        self._reasoning = reasoning_service
        self._resolution = resolution_service
        self._session_ttl_seconds = session_ttl_seconds

        self._lock = threading.Lock()
        self._sessions: dict[str, tuple[AnalysisPreviewResponse, datetime]] = {}
        self._used_idempotency_keys: set[str] = set()
        self._analytics: dict[str, Any] = {
            "total_analysis_requests": 0,
            "successful_analyses": 0,
            "total_extracted_facts": 0,
            "total_latency_ms": 0.0,
            "recent_analyses": [],
        }

    def _prune_expired_sessions(self) -> None:
        now = datetime.now(timezone.utc)
        expired = [k for k, (_, exp) in self._sessions.items() if exp <= now]
        for key in expired:
            self._sessions.pop(key, None)

    def get_analytics(self) -> dict[str, Any]:
        """Return actual runtime Phase 3 extraction statistics (never fabricated)."""
        with self._lock:
            reqs = self._analytics["successful_analyses"]
            avg_latency = (
                round(self._analytics["total_latency_ms"] / reqs, 2)
                if reqs > 0
                else 0.0
            )
            return {
                "total_analysis_requests": self._analytics["total_analysis_requests"],
                "successful_analyses": reqs,
                "total_extracted_facts": self._analytics["total_extracted_facts"],
                "average_extraction_latency_ms": avg_latency,
                "recent_analyses": list(self._analytics["recent_analyses"]),
            }

    def analyze(self, request: AnalyzeMemoryRequest) -> AnalysisPreviewResponse:
        """Run read-only Gemini extraction, entity resolution, and semantic matching preview."""
        start = time.perf_counter()
        with self._lock:
            self._analytics["total_analysis_requests"] += 1

        # Verify source exists in Neo4j without mutating any records
        source = self._sources.get_source(request.source_id)

        extraction = self._extractor.extract(
            request.text,
            effective_date=request.effective_date,
            timezone_name=request.timezone,
            explicit_context=request.context,
        )

        entity_candidates: list[EntityResolutionResult] = []
        seen_entity_inputs: set[str] = set()
        all_related: list[RelatedMemoryCandidate] = []
        seen_related_keys: set[tuple[str, str]] = set()
        fact_analyses: list[AnalyzedFactItem] = []
        preview_decisions: list[MemoryDecisionResponse] = []
        affected_entities_map: dict[str, DependencyImpactItem] = {}
        batch_synthetic_candidates: list[MemoryRecordResponse] = []
        missing_fields: list[str] = []
        warnings = list(extraction.warnings)

        if not source.verified:
            warnings.append(
                f"Selected source '{source.source_name}' is unverified; extracted facts will remain pending review."
            )

        for fact in extraction.facts:
            for mf in fact.missing_fields:
                if mf not in missing_fields:
                    missing_fields.append(mf)

            resolution: EntityResolutionResult | None = None
            if fact.entity:
                try:
                    resolution = self._entity_resolver.resolve(
                        fact.entity,
                        entity_type=fact.entity_type,
                        use_semantic=True,
                    )
                except ServiceUnavailableError:
                    resolution = EntityResolutionResult(
                        input_entity=fact.entity,
                        canonical_entity=fact.entity,
                        entity_id=None,
                        match_type="new_entity",
                        requires_review=False,
                        candidates=[],
                    )
                if fact.entity not in seen_entity_inputs:
                    seen_entity_inputs.add(fact.entity)
                    entity_candidates.append(resolution)

            related_list: list[RelatedMemoryCandidate] = []
            try:
                related_res = self._search.find_related_memories(
                    RelatedSearchRequest(
                        entity=resolution.canonical_entity if resolution and resolution.canonical_entity else fact.entity,
                        entity_id=resolution.entity_id if resolution else None,
                        property=fact.property,
                        value=fact.value,
                        context=fact.context,
                        raw_text=fact.raw_text or request.text,
                    ),
                    entity_ambiguous=bool(resolution and resolution.requires_review),
                )
                related_list = related_res.candidates
            except ServiceUnavailableError as exc:
                msg = f"Semantic search skipped: {exc.message}"
                if msg not in warnings:
                    warnings.append(msg)

            for cand in related_list:
                key = (fact.fact_id, cand.existing_memory_id)
                if key not in seen_related_keys:
                    seen_related_keys.add(key)
                    all_related.append(cand)

            fact_decision: MemoryDecisionResponse | None = None
            if self._reasoning is not None:
                try:
                    can_name = (
                        resolution.canonical_entity
                        if resolution and resolution.canonical_entity
                        else fact.entity
                    )
                    res_ent_id = resolution.entity_id if resolution else None
                    eval_req = ReasoningEvaluateRequest(
                        entity=can_name,
                        entity_id=res_ent_id,
                        entity_type=fact.entity_type,
                        property=fact.property,
                        value=fact.value,
                        data_type=fact.data_type,
                        previous_value=fact.previous_value,
                        context=fact.context,
                        raw_text=fact.raw_text or request.text,
                        source_id=source.source_id,
                        event_time=fact.event_time,
                        valid_from=fact.valid_from,
                        valid_until=fact.valid_until,
                        temporal_expression=fact.temporal_expression,
                        temporal_precision=fact.temporal_precision or "none",
                        assertion_type=fact.assertion_type or "affirmed",
                    )
                    fact_decision = self._reasoning.evaluate_claim(
                        eval_req,
                        persist_decision=False,
                        entity_ambiguous=bool(resolution and resolution.requires_review),
                        extra_candidates=batch_synthetic_candidates,
                    )
                    preview_decisions.append(fact_decision)
                    for imp in fact_decision.affected_entities:
                        if imp.entity_id not in affected_entities_map:
                            affected_entities_map[imp.entity_id] = imp
                    for w in fact_decision.warnings:
                        if w not in warnings:
                            warnings.append(w)
                    # Add synthetic candidate for intra-batch contradiction detection across later facts
                    batch_synthetic_candidates.append(
                        MemoryRecordResponse(
                            memory_id=f"BATCH-{fact.fact_id}",
                            entity_id=res_ent_id or f"BATCH-ENT-{can_name.lower()}",
                            entity=can_name,
                            property=fact.property,
                            value=str(fact.value),
                            data_type=fact.data_type,
                            context=fact.context,
                            raw_text=fact.raw_text or request.text,
                            source_id=source.source_id,
                            source_name=source.source_name,
                            source_type=source.source_type,
                            source_verified=source.verified,
                            valid_from=fact.valid_from,
                            valid_until=fact.valid_until,
                            recorded_at=utc_now_iso(),
                            status=MemoryStatus.CURRENT,
                            assertion_type=fact.assertion_type,
                        )
                    )
                except ServiceUnavailableError:
                    pass

            fact_analyses.append(
                AnalyzedFactItem(
                    fact=fact,
                    entity_resolution=resolution,
                    related_memories=related_list,
                    decision=fact_decision,
                )
            )

        # Also resolve entities referenced solely in extracted relationships
        for rel in extraction.relationships:
            for ent_name in (rel.source_entity, rel.target_entity):
                if ent_name and ent_name not in seen_entity_inputs:
                    try:
                        res = self._entity_resolver.resolve(ent_name, use_semantic=True)
                    except ServiceUnavailableError:
                        res = EntityResolutionResult(
                            input_entity=ent_name,
                            canonical_entity=ent_name,
                            entity_id=None,
                            match_type="new_entity",
                            requires_review=False,
                            candidates=[],
                        )
                    seen_entity_inputs.add(ent_name)
                    entity_candidates.append(res)

        created_dt = datetime.now(timezone.utc)
        expires_dt = created_dt + timedelta(seconds=self._session_ttl_seconds)
        latency = elapsed_ms(start)
        analysis_id = f"ANL-{uuid4().hex[:12].upper()}"

        preview = AnalysisPreviewResponse(
            analysis_id=analysis_id,
            status="review_required",
            source_id=source.source_id,
            source_name=source.source_name,
            source_verified=source.verified,
            input_text=request.text,
            created_at=created_dt.isoformat(),
            expires_at=expires_dt.isoformat(),
            extracted_facts=extraction.facts,
            extracted_relationships=extraction.relationships,
            entity_candidates=entity_candidates,
            related_memories=all_related,
            fact_analyses=fact_analyses,
            decisions=preview_decisions,
            affected_entities=list(affected_entities_map.values()),
            warnings=warnings,
            missing_fields=missing_fields,
            processing_time_ms=latency,
        )

        with self._lock:
            self._prune_expired_sessions()
            self._sessions[analysis_id] = (preview, expires_dt)
            self._analytics["successful_analyses"] += 1
            self._analytics["total_extracted_facts"] += len(extraction.facts)
            self._analytics["total_latency_ms"] += latency
            self._analytics["recent_analyses"].insert(
                0,
                {
                    "analysis_id": analysis_id,
                    "timestamp": created_dt.isoformat(),
                    "fact_count": len(extraction.facts),
                    "relationship_count": len(extraction.relationships),
                    "processing_time_ms": latency,
                    "source_id": source.source_id,
                },
            )
            self._analytics["recent_analyses"] = self._analytics["recent_analyses"][:10]

        logger.info(
            "Completed read-only AI memory analysis",
            extra={
                "analysis_id": analysis_id,
                "facts": len(extraction.facts),
                "relationships": len(extraction.relationships),
                "processing_time_ms": latency,
            },
        )
        return preview

    def get_analysis(self, analysis_id: str) -> AnalysisPreviewResponse:
        """Retrieve a previously computed non-expired analysis preview."""
        with self._lock:
            self._prune_expired_sessions()
            entry = self._sessions.get(analysis_id)
        if entry is None:
            raise NotFoundError(
                f"Analysis session '{analysis_id}' was not found or has expired."
            )
        return entry[0]

    def confirm(self, request: ConfirmAnalysisRequest) -> ConfirmAnalysisResponse:
        """Persist user-confirmed memories & relationships into Neo4j and index embeddings in ChromaDB."""
        with self._lock:
            self._prune_expired_sessions()
            if request.idempotency_key in self._used_idempotency_keys:
                raise DuplicateResourceError(
                    f"Duplicate submission blocked for idempotency_key '{request.idempotency_key}'."
                )
            session_entry = self._sessions.get(request.analysis_id)

        if session_entry is None:
            raise NotFoundError(
                f"Analysis session '{request.analysis_id}' does not exist or has expired. Re-run analysis before saving."
            )

        if not request.facts and not request.relationships:
            raise ValidationDomainError(
                "Select at least one fact or relationship to save."
            )

        # Revalidate source exists before mutating Neo4j
        self._sources.get_source(request.source_id)

        with self._lock:
            if request.idempotency_key in self._used_idempotency_keys:
                raise DuplicateResourceError(
                    f"Duplicate submission blocked for idempotency_key '{request.idempotency_key}'."
                )
            self._used_idempotency_keys.add(request.idempotency_key)

        stored_memories: list[MemoryRecordResponse] = []
        indexing_results: list[dict[str, Any]] = []
        stored_relationships: list[dict[str, Any]] = []
        applied_decisions: list[dict[str, Any]] = []
        warnings: list[str] = []

        session_preview = session_entry[0]
        decision_by_id = {d.decision_id: d for d in session_preview.decisions}

        for fact in request.facts:
            # Optionally attach confirmed alias before creating memory
            if fact.entity_id and fact.register_alias:
                try:
                    self._entities.register_alias(fact.entity_id, fact.register_alias)
                except Exception as exc:
                    warnings.append(f"Alias registration skipped: {exc}")

            if fact.apply_decision and self._resolution is not None and self._reasoning is not None:
                preview_dec = (
                    decision_by_id.get(fact.decision_id)
                    if fact.decision_id
                    else None
                )
                # Server-side re-evaluation (never trust unverified client decision state alone)
                if preview_dec is None:
                    preview_dec = self._reasoning.evaluate_claim(
                        ReasoningEvaluateRequest(
                            entity=fact.entity,
                            entity_id=fact.entity_id,
                            entity_type=fact.entity_type,
                            property=fact.property,
                            value=fact.value,
                            data_type=fact.data_type,
                            previous_value=fact.previous_value,
                            context=fact.context,
                            raw_text=fact.raw_text,
                            source_id=request.source_id,
                            event_time=fact.event_time,
                            valid_from=fact.valid_from,
                            valid_until=fact.valid_until,
                            temporal_expression=fact.temporal_expression,
                            temporal_precision=fact.temporal_precision or "none",
                            assertion_type=fact.assertion_type or "affirmed",
                            target_memory_id=fact.target_memory_id,
                        ),
                        persist_decision=True,
                    )
                elif getattr(self._reasoning, "_decision_repo", None) is not None:
                    try:
                        preview_dec = self._reasoning._decision_repo.save(preview_dec)
                    except ServiceUnavailableError:
                        pass

                selected_enum = (
                    DecisionOperation(fact.selected_action)
                    if fact.selected_action
                    else preview_dec.recommended_action
                )
                dec_res = self._resolution.apply_decision_object(
                    preview_dec,
                    DecisionApplyRequest(
                        selected_action=selected_enum,
                        target_memory_id=fact.target_memory_id,
                        source_id=request.source_id,
                        reason=fact.decision_reason,
                        actor=fact.actor or "user",
                        confirm_replace=fact.confirm_replace,
                    ),
                )
                stored_memories.extend(dec_res.stored_memories)
                warnings.extend(dec_res.warnings)
                applied_decisions.append(
                    {
                        "decision_id": dec_res.decision.decision_id,
                        "applied_action": dec_res.applied_action.value,
                        "stored_memory_ids": [m.memory_id for m in dec_res.stored_memories],
                        "conflict_id": dec_res.conflict_id,
                        "superseded_memory_id": dec_res.superseded_memory.memory_id
                        if dec_res.superseded_memory
                        else None,
                        "corrected_memory_id": dec_res.corrected_memory.memory_id
                        if dec_res.corrected_memory
                        else None,
                    }
                )
                for m in dec_res.stored_memories:
                    indexing_results.append(
                        {"memory_id": m.memory_id, "indexed": m.vector_status == "indexed"}
                    )
                continue

            status_to_save = fact.status or MemoryStatus.PENDING_REVIEW
            if fact.assertion_type in {"uncertain", "conditional", "negated"}:
                # Uncertain, conditional, and negated claims must stay pending_review in Phase 3/3.1.
                if status_to_save == MemoryStatus.SCHEDULED:
                    status_to_save = MemoryStatus.PENDING_REVIEW
            elif fact.assertion_type == "scheduled" and status_to_save == MemoryStatus.PENDING_REVIEW:
                status_to_save = MemoryStatus.SCHEDULED

            mem_payload = MemoryCreateRequest(
                entity_id=fact.entity_id,
                entity=fact.entity,
                entity_type=fact.entity_type,
                property=fact.property,
                value=fact.value,
                data_type=fact.data_type,
                context=fact.context,
                raw_text=fact.raw_text,
                source_id=request.source_id,
                confidence=None,
                valid_from=fact.valid_from,
                valid_until=fact.valid_until,
                event_time=fact.event_time,
                temporal_expression=fact.temporal_expression,
                temporal_precision=fact.temporal_precision,
                assertion_type=fact.assertion_type,
                previous_value=fact.previous_value,
                analysis_id=request.analysis_id,
                status=status_to_save,
                tags=fact.tags,
                metadata={
                    **fact.metadata,
                    "extracted_via": "phase3_ai_preview",
                    "analysis_id": request.analysis_id,
                },
            )
            created_mem = self._memories.create_memory(mem_payload)
            stored_memories.append(created_mem)

            idx_res = self._vectors.index_memory_record(
                created_mem,
                memory_repo=self._memory_repo,
            )
            indexing_results.append(idx_res)
            if not idx_res.get("indexed"):
                warnings.append(
                    f"Memory {created_mem.memory_id} stored in Neo4j, but vector indexing failed: {idx_res.get('error', 'unknown error')}"
                )
            else:
                # Reflect updated vector_status in returned memory response
                created_mem = created_mem.model_copy(
                    update={"vector_status": "indexed"}
                )
                stored_memories[-1] = created_mem

        for rel in request.relationships:
            if rel.source_entity.strip() == rel.target_entity.strip():
                continue
            src_ent = self._entities.resolve_or_create_entity(entity_name=rel.source_entity)
            dst_ent = self._entities.resolve_or_create_entity(entity_name=rel.target_entity)
            if src_ent.entity_id == dst_ent.entity_id:
                continue
            from backend.models.entity import DependencyCreateRequest

            try:
                created_dep = self._entities.add_dependency(
                    src_ent.entity_id,
                    DependencyCreateRequest(
                        target_entity_id=dst_ent.entity_id,
                        relationship_type=rel.relationship_type,
                        description=f"Confirmed from analysis {request.analysis_id}",
                    ),
                )
                stored_relationships.append(created_dep.model_dump())
            except DuplicateResourceError:
                warnings.append(
                    f"Dependency {src_ent.canonical_name} -> {dst_ent.canonical_name} already exists."
                )

        # Invalidate session after successful confirmation to prevent replay
        with self._lock:
            self._sessions.pop(request.analysis_id, None)

        return ConfirmAnalysisResponse(
            analysis_id=request.analysis_id,
            idempotency_key=request.idempotency_key,
            stored_memories=stored_memories,
            stored_relationships=stored_relationships,
            indexing_results=indexing_results,
            applied_decisions=applied_decisions,
            warnings=list(dict.fromkeys(warnings)),
        )
