"""Phase 5 hybrid retrieval, filtering, ranking, evidence assembly, and citation evidence inspection service."""

import time
from typing import Any
from uuid import uuid4

from backend.engines.conflict_aware_retrieval import ConflictAwareRetrievalFilter
from backend.engines.context_extraction import ContextExtractionEngine
from backend.engines.context_reasoning import ContextReasoningEngine
from backend.engines.context_retrieval import ContextRetrievalFilter
from backend.engines.graph_retrieval import GraphRetrievalEngine
from backend.engines.hybrid_retrieval import HybridRetrievalEngine
from backend.engines.memory_ranking import MemoryRankingEngine, RankingWeights
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.engines.query_understanding import QueryUnderstandingEngine
from backend.engines.temporal_extraction import TemporalExtractionEngine
from backend.engines.temporal_retrieval import TemporalRetrievalFilter
from backend.models.answer import MemoryEvidenceResponse
from backend.models.conversation import ConversationDetailResponse
from backend.models.memory import MemoryRecordResponse, MemoryStatus
from backend.models.query import QueryIntent, QueryRequest
from backend.models.retrieval import (
    ExcludedCandidate,
    RetrievalResult,
    RetrievalTrace,
    RetrievedMemoryItem,
)
from backend.models.source import SourceResponse
from backend.repositories.conflict_repository import ConflictRepository
from backend.repositories.decision_repository import DecisionRepository
from backend.repositories.entity_repository import EntityRepository
from backend.repositories.memory_repository import MemoryRepository
from backend.repositories.source_repository import SourceRepository
from backend.services.context_assembly_service import ContextAssemblyService
from backend.services.policy_service import PolicyService
from backend.services.reasoning_service import ReasoningService
from backend.services.retrieval_trace_service import RetrievalTraceService
from backend.utils.exceptions import NotFoundError
from backend.utils.status_helpers import elapsed_ms


class RetrievalService:
    """Orchestrates query parsing, hybrid graph+vector retrieval, eligibility filtering, ranking, and assembly."""

    def __init__(
        self,
        *,
        query_understanding: QueryUnderstandingEngine,
        hybrid_retrieval: HybridRetrievalEngine,
        graph_retrieval: GraphRetrievalEngine,
        temporal_filter: TemporalRetrievalFilter,
        context_filter: ContextRetrievalFilter,
        conflict_filter: ConflictAwareRetrievalFilter,
        ranking_engine: MemoryRankingEngine,
        context_assembler: ContextAssemblyService,
        trace_service: RetrievalTraceService,
        policy_service: PolicyService,
        memory_repo: MemoryRepository,
        source_repo: SourceRepository,
        conflict_repo: ConflictRepository | None = None,
        decision_repo: DecisionRepository | None = None,
        reasoning_service: ReasoningService | None = None,
        property_engine: PropertyNormalizationEngine | None = None,
        default_top_k: int = 10,
    ) -> None:
        self._parser = query_understanding
        self._hybrid = hybrid_retrieval
        self._graph = graph_retrieval
        self._temporal_filter = temporal_filter
        self._context_filter = context_filter
        self._conflict_filter = conflict_filter
        self._ranking = ranking_engine
        self._assembler = context_assembler
        self._traces = trace_service
        self._policy_service = policy_service
        self._memory_repo = memory_repo
        self._source_repo = source_repo
        self._conflict_repo = conflict_repo
        self._decision_repo = decision_repo
        self._reasoning = reasoning_service
        self._prop_engine = property_engine or PropertyNormalizationEngine()
        self._default_top_k = default_top_k

    @staticmethod
    def _new_query_id() -> str:
        return f"QRY-{uuid4().hex[:12].upper()}"

    def _to_retrieved_item(
        self,
        mem: MemoryRecordResponse,
        *,
        source: SourceResponse | None,
        retrieval_sources: list[str],
        semantic_similarity: float,
        context_score: float,
        temporal_score: float,
        structured_query: Any,
        eligibility_status: str,
        eligibility_reasons: list[str],
        conflict_ids: list[str],
        decision_ids: list[str],
    ) -> RetrievedMemoryItem:
        has_conflict = bool(conflict_ids) or eligibility_status == "conflicting"
        rank_score, factors, breakdown = self._ranking.score_candidate(
            memory=mem,
            structured_query=structured_query,
            semantic_similarity=semantic_similarity,
            context_score=context_score,
            temporal_score=temporal_score,
            source=source,
            has_conflict=has_conflict,
        )
        eff_conf = (
            float(mem.confidence)
            if mem.confidence is not None
            else breakdown.confidence_score
        )
        return RetrievedMemoryItem(
            memory_id=mem.memory_id,
            entity_id=mem.entity_id,
            entity=mem.entity,
            property=mem.property,
            value=mem.value,
            data_type=mem.data_type,
            previous_value=mem.previous_value,
            raw_text=mem.raw_text,
            context=mem.context,
            status=mem.status.value,
            valid_from=mem.valid_from,
            valid_until=mem.valid_until,
            temporal_precision=mem.temporal_precision,
            assertion_type=mem.assertion_type,
            recorded_at=mem.recorded_at,
            source_id=mem.source_id,
            source_name=source.source_name if source else mem.source_name,
            source_type=source.source_type if source else mem.source_type,
            source_verified=source.verified if source else mem.source_verified,
            source_reliability=source.reliability_score if source else mem.source_reliability,
            confidence_score=eff_conf,
            confidence_breakdown=breakdown,
            eligibility_status=eligibility_status,
            eligibility_reason_codes=eligibility_reasons,
            retrieval_sources=retrieval_sources,
            semantic_similarity=round(semantic_similarity, 4),
            ranking_score=rank_score,
            ranking_factors=factors,
            related_conflict_ids=conflict_ids,
            related_decision_ids=decision_ids,
        )

    def retrieve(
        self,
        request: QueryRequest,
        *,
        query_id: str | None = None,
        conversation: ConversationDetailResponse | None = None,
        allow_gemini_parser: bool = True,
    ) -> RetrievalResult:
        """Execute full read-only Phase 5 hybrid retrieval, eligibility filtering, ranking, and trace."""
        started = time.perf_counter()
        qid = query_id or self._new_query_id()
        top_k = request.top_k or self._default_top_k
        stages: list[str] = ["query_understanding"]

        sq = self._parser.parse(
            request.question,
            conversation=conversation,
            as_of_date=request.as_of_date,
            context_override=request.context_override,
            reference_now=request.reference_now,
            allow_gemini_fallback=allow_gemini_parser,
        )

        # Short-circuit safely on unknown / prompt-injection-only questions with zero signal
        if sq.query_intent == QueryIntent.UNKNOWN_INTENT:
            latency = elapsed_ms(started)
            empty_ctx = self._assembler.assemble(
                query_id=qid,
                structured_query=sq,
                selected_memories=[],
                conflicting_memories=[],
                scheduled_memories=[],
                source_lookup={},
                conflicts=[],
                decisions=[],
                dependency_paths=[],
                available_contexts=[],
                clarification_needed=True,
                clarification_prompt="Please clarify which system, entity, or fact you would like MemoryMesh to retrieve.",
                unresolved_conflict=False,
                warnings=["Query did not reference a resolvable entity, property, or memory question."],
            )
            trace = RetrievalTrace(
                query_id=qid,
                query_intent=sq.query_intent.value,
                entities_resolved=sq.entities,
                entity_ids_resolved=sq.resolved_entity_ids,
                properties_resolved=sq.properties,
                context=sq.context,
                temporal_scope=sq.temporal_scope.model_dump(),
                policy_version=self._policy_service.get_policy().policy_version,
                ranking_weights=self._ranking.weights_dict,
                retrieval_stages=stages,
                retrieval_latency_ms=latency,
            )
            self._traces.record_trace(qid, trace)
            return RetrievalResult(
                query_id=qid,
                structured_query=sq,
                evidence_context=empty_ctx,
                trace=trace,
                retrieval_latency_ms=latency,
            )

        stages.append("hybrid_graph_and_vector_retrieval")
        raw_bundle = self._hybrid.retrieve(sq, top_k=top_k)
        candidates: list[MemoryRecordResponse] = raw_bundle["memories"]
        source_lookup: dict[str, SourceResponse] = raw_bundle["source_lookup"]
        retrieval_sources_map: dict[str, list[str]] = raw_bundle["retrieval_sources"]
        sem_sims: dict[str, float] = raw_bundle["semantic_similarities"]

        cand_ids = {m.memory_id for m in candidates}
        conflicts, decisions = self._graph.gather_conflicts_and_decisions(cand_ids)
        decision_ref_ids: set[str] = set()
        for dec in decisions:
            decision_ref_ids.update(dec.matched_memory_ids)
            decision_ref_ids.update(dec.resulting_memory_ids)

        dependency_paths = self._graph.gather_dependency_paths(sq)
        if dependency_paths:
            stages.append("dependency_graph_traversal")

        # Strict property alignment guard when user asked for a specific property
        strict_prop_set: set[str] = set()
        if sq.properties and sq.query_intent not in {
            QueryIntent.ENTITY_SUMMARY,
            QueryIntent.DEPENDENCY_IMPACT,
            QueryIntent.GENERAL_MEMORY_SEARCH,
        }:
            strict_prop_set = {
                (self._prop_engine.normalize(p)[0] or p) for p in sq.properties
            }

        stages.extend(["temporal_filtering", "context_filtering", "conflict_aware_eligibility"])
        eligible_items: list[RetrievedMemoryItem] = []
        eligible_raw_memories: list[MemoryRecordResponse] = []
        conflicting_items: list[RetrievedMemoryItem] = []
        conflicting_raw_memories: list[MemoryRecordResponse] = []
        scheduled_items: list[RetrievedMemoryItem] = []
        excluded: list[ExcludedCandidate] = []

        hist_excluded = 0
        ctx_excluded = 0
        rej_arch_excluded = 0
        disputed_detected = 0
        scheduled_detected = 0
        warnings: list[str] = []

        for mem in candidates:
            can_prop, _, _ = self._prop_engine.normalize_fact(
                mem.property, value=mem.value, raw_text=mem.raw_text
            )
            can_prop = can_prop or mem.property

            if strict_prop_set and can_prop not in strict_prop_set:
                excluded.append(
                    ExcludedCandidate(
                        memory_id=mem.memory_id,
                        entity=mem.entity,
                        property=mem.property,
                        value=mem.value,
                        status=mem.status.value,
                        context=mem.context,
                        valid_from=mem.valid_from,
                        valid_until=mem.valid_until,
                        reason_codes=["EXCLUDED_PROPERTY_MISMATCH"],
                        reason=f"Property '{can_prop}' does not match requested {sorted(strict_prop_set)}.",
                    )
                )
                continue

            # 1. Conflict-aware & factual status eligibility
            elig_status, elig_codes = self._conflict_filter.evaluate_candidate(
                mem,
                sq,
                related_conflicts=conflicts,
                related_decision_memory_ids=decision_ref_ids,
            )
            if elig_status == "excluded":
                rej_arch_excluded += 1
                excluded.append(
                    ExcludedCandidate(
                        memory_id=mem.memory_id,
                        entity=mem.entity,
                        property=mem.property,
                        value=mem.value,
                        status=mem.status.value,
                        context=mem.context,
                        valid_from=mem.valid_from,
                        valid_until=mem.valid_until,
                        reason_codes=elig_codes,
                        reason=f"Memory excluded under {sq.query_intent.value} eligibility policy ({mem.status.value}).",
                    )
                )
                continue

            # 2. Context compatibility filtering
            ctx_ok, ctx_score, ctx_codes = self._context_filter.evaluate_candidate(mem, sq)
            if not ctx_ok:
                ctx_excluded += 1
                excluded.append(
                    ExcludedCandidate(
                        memory_id=mem.memory_id,
                        entity=mem.entity,
                        property=mem.property,
                        value=mem.value,
                        status=mem.status.value,
                        context=mem.context,
                        valid_from=mem.valid_from,
                        valid_until=mem.valid_until,
                        reason_codes=ctx_codes,
                        reason=f"Context {mem.context} does not match requested {sq.context}.",
                    )
                )
                continue

            # 3. Temporal interval filtering
            temp_bucket, temp_score, temp_codes = self._temporal_filter.evaluate_candidate(
                mem,
                sq,
                reference_now=request.reference_now,
            )
            if temp_bucket == "excluded":
                if "EXCLUDED_HISTORICAL_FOR_CURRENT_QUERY" in temp_codes or mem.status == MemoryStatus.HISTORICAL:
                    hist_excluded += 1
                excluded.append(
                    ExcludedCandidate(
                        memory_id=mem.memory_id,
                        entity=mem.entity,
                        property=mem.property,
                        value=mem.value,
                        status=mem.status.value,
                        context=mem.context,
                        valid_from=mem.valid_from,
                        valid_until=mem.valid_until,
                        reason_codes=temp_codes,
                        reason=f"Validity window [{mem.valid_from}, {mem.valid_until}) outside requested temporal scope.",
                    )
                )
                continue

            if (
                not sq.resolved_entity_ids
                and not strict_prop_set
                and not sq.context
                and "graph" not in retrieval_sources_map.get(mem.memory_id, [])
                and sem_sims.get(mem.memory_id, 0.0) < 0.30
            ):
                excluded.append(
                    ExcludedCandidate(
                        memory_id=mem.memory_id,
                        entity=mem.entity,
                        property=mem.property,
                        value=mem.value,
                        status=mem.status.value,
                        context=mem.context,
                        valid_from=mem.valid_from,
                        valid_until=mem.valid_until,
                        reason_codes=["EXCLUDED_LOW_SEMANTIC_RELEVANCE"],
                        reason="Vector similarity below minimum relevance threshold without entity or property match.",
                    )
                )
                continue

            mem_cids = [
                cf.conflict_id
                for cf in conflicts
                if cf.existing_memory_id == mem.memory_id or cf.incoming_memory_id == mem.memory_id
            ]
            mem_dids = [
                dec.decision_id
                for dec in decisions
                if mem.memory_id in dec.matched_memory_ids or mem.memory_id in dec.resulting_memory_ids
            ]

            combined_codes = list(dict.fromkeys(elig_codes + ctx_codes + temp_codes))
            if "UNKNOWN_TEMPORAL_BOUNDARY" in combined_codes or "HISTORICAL_UNKNOWN_BOUNDS_CAUTION" in combined_codes:
                warnings.append(
                    f"Memory {mem.memory_id} has unknown temporal precision or unverified bounds; validity interval cannot be assumed unlimited."
                )

            item = self._to_retrieved_item(
                mem,
                source=source_lookup.get(mem.source_id),
                retrieval_sources=retrieval_sources_map.get(mem.memory_id, ["graph"]),
                semantic_similarity=sem_sims.get(mem.memory_id, 0.0),
                context_score=ctx_score,
                temporal_score=temp_score,
                structured_query=sq,
                eligibility_status="scheduled_future" if temp_bucket == "scheduled_future" else elig_status,
                eligibility_reasons=combined_codes,
                conflict_ids=mem_cids,
                decision_ids=mem_dids,
            )

            if temp_bucket == "scheduled_future":
                scheduled_detected += 1
                scheduled_items.append(item)
            elif elig_status == "conflicting":
                disputed_detected += 1
                conflicting_items.append(item)
                conflicting_raw_memories.append(mem)
            else:
                eligible_items.append(item)
                eligible_raw_memories.append(mem)

        # Prefer exact context matches over global ({}) memories when explicit context is specified
        if sq.context and any(i.ranking_factors and i.ranking_factors.context_match == 1.0 for i in eligible_items):
            exact_el = [
                i for i in eligible_items if i.ranking_factors and i.ranking_factors.context_match >= 0.75
            ]
            global_el = [
                i for i in eligible_items if not (i.ranking_factors and i.ranking_factors.context_match >= 0.75)
            ]
            for g in global_el:
                excluded.append(
                    ExcludedCandidate(
                        memory_id=g.memory_id,
                        entity=g.entity,
                        property=g.property,
                        value=g.value,
                        status=g.status,
                        context=g.context,
                        valid_from=g.valid_from,
                        valid_until=g.valid_until,
                        reason_codes=["LOWER_CONTEXT_SPECIFICITY_THAN_EXACT_MATCH"],
                        reason="Deferred to context-specific matching records.",
                    )
                )
            eligible_items = exact_el
            eligible_ids = {i.memory_id for i in exact_el}
            eligible_raw_memories = [m for m in eligible_raw_memories if m.memory_id in eligible_ids]

        # Sort eligible, conflicting, scheduled chronologically / by evidence ranking
        stages.append("evidence_ranking")
        if sq.query_intent in {QueryIntent.MEMORY_HISTORY, QueryIntent.TEMPORAL_RANGE}:
            eligible_items.sort(
                key=lambda x: (x.valid_from or x.recorded_at, x.ranking_score, x.memory_id)
            )
        else:
            eligible_items.sort(
                key=lambda x: (
                    self._ranking.status_priority(x.status),
                    x.ranking_score,
                    x.confidence_score or 0.0,
                    x.valid_from or x.recorded_at,
                ),
                reverse=True,
            )
        conflicting_items.sort(
            key=lambda x: (x.ranking_score, x.confidence_score or 0.0),
            reverse=True,
        )
        scheduled_items.sort(key=lambda x: (x.valid_from or x.recorded_at, x.memory_id))

        open_conflicts = [
            c for c in conflicts if c.status.value in {"open", "under_review"}
        ]
        unresolved_conflict, conflict_notes = self._conflict_filter.detect_unresolved_conflict(
            eligible_memories=eligible_raw_memories,
            conflicting_memories=conflicting_raw_memories,
            open_conflicts=open_conflicts,
        )
        warnings.extend(conflict_notes)

        if not eligible_items and conflicting_items:
            warnings.append(
                "Only disputed or unverified pending_review claims exist for this query; no authoritative fact has been established."
            )

        clarification_needed, available_contexts = self._context_filter.detect_multi_context_ambiguity(
            eligible_raw_memories, sq
        )
        clarification_prompt = None
        if clarification_needed:
            sq = sq.model_copy(
                update={
                    "requires_clarification": True,
                    "clarification_reason": f"Multiple distinct contexts exist ({', '.join(available_contexts)}).",
                }
            )
            clarification_prompt = (
                f"Multiple contexts exist for this query ({', '.join(available_contexts)}). "
                "Specify which context you mean, or review all contextual values below."
            )

        stages.append("knowledge_context_assembly")
        evidence_context = self._assembler.assemble(
            query_id=qid,
            structured_query=sq,
            selected_memories=eligible_items,
            conflicting_memories=conflicting_items,
            scheduled_memories=scheduled_items,
            source_lookup=source_lookup,
            conflicts=conflicts,
            decisions=decisions,
            dependency_paths=dependency_paths,
            available_contexts=available_contexts,
            clarification_needed=clarification_needed,
            clarification_prompt=clarification_prompt,
            unresolved_conflict=unresolved_conflict,
            warnings=warnings,
        )

        latency = elapsed_ms(started)
        selected_ids = [m.memory_id for m in eligible_items]
        conf_ids = [m.memory_id for m in conflicting_items]
        used_sources = list(
            dict.fromkeys(
                m.source_id for m in (eligible_items + conflicting_items + scheduled_items) if m.source_id
            )
        )

        trace = RetrievalTrace(
            query_id=qid,
            query_intent=sq.query_intent.value,
            entities_resolved=sq.entities,
            entity_ids_resolved=sq.resolved_entity_ids,
            properties_resolved=sq.properties,
            context=sq.context,
            temporal_scope=sq.temporal_scope.model_dump(),
            graph_candidate_count=raw_bundle["graph_candidate_count"],
            vector_candidate_count=raw_bundle["vector_candidate_count"],
            merged_candidate_count=raw_bundle["merged_candidate_count"],
            eligible_memory_count=len(eligible_items),
            historical_excluded_count=hist_excluded,
            context_excluded_count=ctx_excluded,
            rejected_or_archived_excluded_count=rej_arch_excluded,
            disputed_detected_count=disputed_detected,
            scheduled_detected_count=scheduled_detected,
            selected_memory_ids=selected_ids,
            conflicting_memory_ids=conf_ids,
            excluded_candidates=excluded[:20],
            evidence_source_ids=used_sources,
            policy_version=self._policy_service.get_policy().policy_version,
            ranking_weights=self._ranking.weights_dict,
            retrieval_stages=stages,
            retrieval_latency_ms=latency,
        )
        self._traces.record_trace(qid, trace)

        return RetrievalResult(
            query_id=qid,
            structured_query=sq,
            selected_memories=eligible_items,
            conflicting_memories=conflicting_items,
            scheduled_memories=scheduled_items,
            excluded_candidates=excluded,
            dependency_paths=dependency_paths,
            relevant_conflicts=[c.model_dump() for c in conflicts],
            decision_explanations=evidence_context.decision_explanations,
            evidence_context=evidence_context,
            trace=trace,
            retrieval_latency_ms=latency,
        )

    def get_memory_evidence(self, memory_id: str) -> MemoryEvidenceResponse:
        """Return full source, confidence breakdown, version chain, events, conflicts, decisions, and dependencies."""
        mem = self._memory_repo.get_by_id(memory_id)
        if mem is None:
            raise NotFoundError(f"Memory '{memory_id}' not found.")

        source = self._source_repo.get_by_id(mem.source_id) if mem.source_id else None
        if self._reasoning is not None:
            confidence = self._reasoning.get_memory_confidence(memory_id)
            impact = self._reasoning.get_memory_impact(memory_id)
        else:
            confidence = self._ranking.compute_evidence_breakdown(mem, source=source)
            impact = None

        version_chain = self._memory_repo.get_version_chain(memory_id) or [mem]
        events = self._memory_repo.get_events(memory_id)
        conflicts, decisions = self._graph.gather_conflicts_and_decisions({memory_id})

        return MemoryEvidenceResponse(
            memory=mem,
            source=source,
            confidence=confidence,
            version_chain=version_chain,
            events=events,
            conflicts=conflicts,
            decisions=decisions,
            dependency_impact=impact,
        )
