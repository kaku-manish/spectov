"""Phase 4 reasoning service coordinating evaluation, pending review scan, confidence, impact, and conflict diagnosis."""

from typing import Any

from backend.engines.confidence import ConfidenceScoringEngine
from backend.engines.context_reasoning import ContextReasoningEngine
from backend.engines.contradiction import ContradictionDetectionEngine
from backend.engines.decision import DecisionEngine
from backend.engines.decision_explainer import DecisionExplainer
from backend.engines.dependency_analysis import DependencyAnalysisEngine
from backend.engines.duplicate_detection import DuplicateDetectionEngine
from backend.engines.entity_resolution import EntityResolutionEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.engines.provenance_reasoning import ProvenanceReasoningEngine
from backend.engines.temporal_reasoning import TemporalReasoningEngine
from backend.models.confidence import ConfidenceBreakdown
from backend.models.decision import (
    DecisionListResponse,
    DecisionOperation,
    MemoryDecisionResponse,
    PendingReviewEvaluationItem,
    PendingReviewEvaluationResponse,
)
from backend.models.entity import normalize_entity_name
from backend.models.memory import AuditAction, MemoryRecordResponse
from backend.models.reasoning import (
    ConflictClassification,
    ContextCompatibility,
    DependencyImpactResponse,
    ReasoningEvaluateRequest,
)
from backend.models.semantic_search import RelatedSearchRequest
from backend.models.source import SourceResponse
from backend.repositories.conflict_repository import ConflictRepository
from backend.repositories.decision_repository import DecisionRepository
from backend.repositories.entity_repository import EntityRepository
from backend.repositories.memory_repository import MemoryRepository
from backend.repositories.source_repository import SourceRepository
from backend.services.decision_audit_service import DecisionAuditService
from backend.services.policy_service import PolicyService
from backend.services.semantic_search_service import SemanticSearchService
from backend.utils.exceptions import NotFoundError, ServiceUnavailableError


class ReasoningService:
    """Evaluates claims across Neo4j graph state + ChromaDB semantics without mutating active memories."""

    def __init__(
        self,
        *,
        policy_service: PolicyService,
        memory_repo: MemoryRepository,
        entity_repo: EntityRepository,
        source_repo: SourceRepository,
        conflict_repo: ConflictRepository | None = None,
        decision_repo: DecisionRepository | None = None,
        entity_resolver: EntityResolutionEngine | None = None,
        semantic_search_service: SemanticSearchService | None = None,
        property_engine: PropertyNormalizationEngine | None = None,
        decision_audit_service: DecisionAuditService | None = None,
    ) -> None:
        self._policy_service = policy_service
        self._memory_repo = memory_repo
        self._entity_repo = entity_repo
        self._source_repo = source_repo
        self._conflict_repo = conflict_repo
        self._decision_repo = decision_repo
        self._entity_resolver = entity_resolver
        self._semantic_search = semantic_search_service
        self._prop_engine = property_engine or PropertyNormalizationEngine()
        self._decision_audit = decision_audit_service

        policy = self._policy_service.get_policy()
        self._context_reasoning = ContextReasoningEngine()
        self._temporal_reasoning = TemporalReasoningEngine()
        self._duplicate_detection = DuplicateDetectionEngine(
            property_engine=self._prop_engine,
            context_reasoning=self._context_reasoning,
        )
        self._contradiction_engine = ContradictionDetectionEngine(
            property_engine=self._prop_engine,
            context_reasoning=self._context_reasoning,
            temporal_reasoning=self._temporal_reasoning,
            duplicate_detection=self._duplicate_detection,
        )
        self._provenance_engine = ProvenanceReasoningEngine(policy)
        self._confidence_engine = ConfidenceScoringEngine(
            policy_config=policy,
            context_reasoning=self._context_reasoning,
            temporal_reasoning=self._temporal_reasoning,
        )
        self._dependency_engine = DependencyAnalysisEngine(
            max_depth=policy.dependency_max_depth
        )
        self._explainer = DecisionExplainer()
        self._decision_engine = DecisionEngine(
            policy_config=policy,
            property_engine=self._prop_engine,
            context_reasoning=self._context_reasoning,
            temporal_reasoning=self._temporal_reasoning,
            duplicate_detection=self._duplicate_detection,
            contradiction_engine=self._contradiction_engine,
            provenance_engine=self._provenance_engine,
            confidence_engine=self._confidence_engine,
            dependency_engine=self._dependency_engine,
            explainer=self._explainer,
        )

    def _get_source_or_404(self, source_id: str) -> SourceResponse:
        source = self._source_repo.get_by_id(source_id)
        if source is None:
            raise NotFoundError(f"Source '{source_id}' not found.")
        return source

    def _hydrate_source_lookup(
        self, memories: list[MemoryRecordResponse]
    ) -> dict[str, SourceResponse]:
        lookup: dict[str, SourceResponse] = {}
        for mem in memories:
            if mem.source_id and mem.source_id not in lookup:
                try:
                    src = self._source_repo.get_by_id(mem.source_id)
                    if src is not None:
                        lookup[mem.source_id] = src
                except Exception:
                    continue
        return lookup

    def _gather_candidates(
        self,
        *,
        entity_name: str,
        entity_id: str | None,
        canonical_property: str,
        raw_property: str,
        value: str,
        context: dict[str, Any] | None,
        raw_text: str | None,
        entity_ambiguous: bool = False,
        extra_candidates: list[MemoryRecordResponse] | None = None,
    ) -> list[MemoryRecordResponse]:
        prop_names = list(
            dict.fromkeys(
                self._prop_engine.get_query_property_names(canonical_property)
                + self._prop_engine.get_query_property_names(raw_property)
            )
        )
        norm_entity = normalize_entity_name(entity_name)
        graph_candidates = self._memory_repo.find_candidates_by_entity_and_properties(
            entity_id=entity_id,
            normalized_name=norm_entity,
            properties=prop_names,
            limit=50,
        )
        by_id: dict[str, MemoryRecordResponse] = {
            m.memory_id: m for m in graph_candidates
        }

        if extra_candidates:
            for m in extra_candidates:
                if m.memory_id not in by_id:
                    by_id[m.memory_id] = m

        if self._semantic_search is not None:
            try:
                sem = self._semantic_search.find_related_memories(
                    RelatedSearchRequest(
                        entity=entity_name,
                        entity_id=entity_id,
                        property=raw_property,
                        value=value,
                        context=context or {},
                        raw_text=raw_text or f"{entity_name} {raw_property} {value}",
                    ),
                    entity_ambiguous=entity_ambiguous,
                )
                for cand in sem.candidates:
                    if cand.existing_memory_id not in by_id:
                        fetched = self._memory_repo.get_by_id(cand.existing_memory_id)
                        if fetched is not None:
                            by_id[fetched.memory_id] = fetched
            except ServiceUnavailableError:
                pass
            except Exception:
                pass

        return list(by_id.values())

    def evaluate_claim(
        self,
        request: ReasoningEvaluateRequest,
        *,
        persist_decision: bool = True,
        entity_ambiguous: bool = False,
        extra_warnings: list[str] | None = None,
        extra_candidates: list[MemoryRecordResponse] | None = None,
        exclude_memory_ids: set[str] | None = None,
    ) -> MemoryDecisionResponse:
        """Evaluate an incoming claim against Neo4j + ChromaDB and return an explainable MemoryDecision."""
        incoming_source = self._get_source_or_404(request.source_id)

        resolved_entity_id = request.entity_id
        resolved_entity_name = request.entity
        is_ambiguous = entity_ambiguous
        if not resolved_entity_id and self._entity_resolver is not None:
            try:
                res = self._entity_resolver.resolve(
                    request.entity,
                    entity_type=request.entity_type,
                    use_semantic=True,
                )
                resolved_entity_id = res.entity_id
                if res.canonical_entity:
                    resolved_entity_name = res.canonical_entity
                if res.requires_review:
                    is_ambiguous = True
            except ServiceUnavailableError:
                pass

        can_prop, _, _ = self._prop_engine.normalize_fact(
            request.property,
            value=request.value,
            raw_text=request.raw_text,
        )
        can_prop = can_prop or request.property

        candidates = self._gather_candidates(
            entity_name=resolved_entity_name,
            entity_id=resolved_entity_id,
            canonical_property=can_prop,
            raw_property=request.property,
            value=str(request.value),
            context=request.context,
            raw_text=request.raw_text,
            entity_ambiguous=is_ambiguous,
            extra_candidates=extra_candidates,
        )
        if exclude_memory_ids:
            candidates = [m for m in candidates if m.memory_id not in exclude_memory_ids]

        source_lookup = self._hydrate_source_lookup(candidates)
        source_lookup[incoming_source.source_id] = incoming_source

        impact_report = self._dependency_engine.analyze_from_repo(
            entity_repo=self._entity_repo,
            entity_id=resolved_entity_id,
            entity_name=resolved_entity_name,
            max_depth=self._policy_service.get_policy().dependency_max_depth,
        )

        decision = self._decision_engine.evaluate(
            entity=resolved_entity_name,
            entity_id=resolved_entity_id,
            entity_type=request.entity_type,
            property_name=request.property,
            value=str(request.value),
            data_type=request.data_type,
            previous_value=request.previous_value,
            context=request.context,
            raw_text=request.raw_text,
            source_id=request.source_id,
            incoming_source=incoming_source,
            valid_from=request.valid_from,
            valid_until=request.valid_until,
            temporal_precision=request.temporal_precision,
            temporal_expression=request.temporal_expression,
            assertion_type=request.assertion_type,
            event_type=request.event_type,
            entity_ambiguous=is_ambiguous,
            target_memory_id=request.target_memory_id,
            candidate_memories=candidates,
            source_lookup=source_lookup,
            affected_entities=impact_report.potentially_affected_entities,
            reference_now=request.reference_now,
            extra_warnings=extra_warnings,
        )

        if persist_decision and self._decision_repo is not None:
            try:
                decision = self._decision_repo.save(decision)
            except ServiceUnavailableError:
                pass
            if self._decision_audit is not None:
                self._decision_audit.record_event(
                    action=AuditAction.REASONING_COMPLETED,
                    target_id=decision.decision_id,
                    reason=decision.explanation,
                    new_status=decision.execution_status,
                    new_state={
                        "decision_id": decision.decision_id,
                        "recommended_action": decision.recommended_action.value,
                        "conflict_type": decision.conflict_type.value,
                        "confidence_score": decision.confidence.confidence_score,
                    },
                )
                if decision.affected_entities:
                    self._decision_audit.record_event(
                        action=AuditAction.DEPENDENCY_IMPACT_IDENTIFIED,
                        target_id=decision.decision_id,
                        reason=impact_report.summary,
                        new_state={
                            "decision_id": decision.decision_id,
                            "affected_entity_ids": [
                                item.entity_id for item in decision.affected_entities
                            ],
                        },
                    )

        return decision

    def evaluate_pending_memories(
        self, *, limit: int = 50
    ) -> PendingReviewEvaluationResponse:
        """Read-only Phase 4 recommendation scan over existing pending_review records."""
        items, total = self._memory_repo.list_memories(
            status="pending_review", limit=limit, offset=0
        )
        evaluations: list[PendingReviewEvaluationItem] = []
        for mem in items:
            req = ReasoningEvaluateRequest(
                entity=mem.entity,
                entity_id=mem.entity_id,
                property=mem.property,
                value=mem.value,
                data_type=mem.data_type,
                previous_value=mem.previous_value,
                context=mem.context,
                raw_text=mem.raw_text,
                source_id=mem.source_id,
                event_time=mem.event_time,
                valid_from=mem.valid_from,
                valid_until=mem.valid_until,
                temporal_expression=mem.temporal_expression,
                temporal_precision=mem.temporal_precision or "none",
                assertion_type=mem.assertion_type or "affirmed",
            )
            dec = self.evaluate_claim(
                req,
                persist_decision=False,
                exclude_memory_ids={mem.memory_id},
            )
            evaluations.append(PendingReviewEvaluationItem(memory=mem, decision=dec))
        return PendingReviewEvaluationResponse(total=total, items=evaluations)

    def get_memory_confidence(self, memory_id: str) -> ConfidenceBreakdown:
        """Compute live explainable confidence breakdown for a stored memory."""
        mem = self._memory_repo.get_by_id(memory_id)
        if mem is None:
            raise NotFoundError(f"Memory '{memory_id}' not found.")

        req = ReasoningEvaluateRequest(
            entity=mem.entity,
            entity_id=mem.entity_id,
            property=mem.property,
            value=mem.value,
            data_type=mem.data_type,
            previous_value=mem.previous_value,
            context=mem.context,
            raw_text=mem.raw_text,
            source_id=mem.source_id,
            event_time=mem.event_time,
            valid_from=mem.valid_from,
            valid_until=mem.valid_until,
            temporal_expression=mem.temporal_expression,
            temporal_precision=mem.temporal_precision or "none",
            assertion_type=mem.assertion_type or "affirmed",
        )
        dec = self.evaluate_claim(
            req,
            persist_decision=False,
            exclude_memory_ids={mem.memory_id},
        )
        return dec.confidence

    def get_memory_impact(
        self, memory_id: str, *, max_depth: int | None = None
    ) -> DependencyImpactResponse:
        """Analyze upstream dependent entities potentially impacted if a memory's target entity changes."""
        mem = self._memory_repo.get_by_id(memory_id)
        if mem is None:
            raise NotFoundError(f"Memory '{memory_id}' not found.")
        return self._dependency_engine.analyze_from_repo(
            entity_repo=self._entity_repo,
            entity_id=mem.entity_id,
            entity_name=mem.entity,
            memory_id=mem.memory_id,
            max_depth=max_depth,
        )

    def get_decision(self, decision_id: str) -> MemoryDecisionResponse:
        if self._decision_repo is None:
            raise NotFoundError(f"Decision '{decision_id}' not found.")
        dec = self._decision_repo.get_by_id(decision_id)
        if dec is None:
            raise NotFoundError(f"Decision '{decision_id}' not found.")
        return dec

    def list_decisions(
        self,
        *,
        action: DecisionOperation | None = None,
        execution_status: str | None = None,
        entity: str | None = None,
        conflict_type: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> DecisionListResponse:
        if self._decision_repo is None:
            return DecisionListResponse(
                items=[], total=0, limit=limit, offset=offset, has_more=False
            )
        has_extra_filters = any(
            x is not None and str(x).strip()
            for x in (entity, conflict_type, date_from, date_to)
        )
        fetch_limit = 200 if has_extra_filters else limit
        fetch_offset = 0 if has_extra_filters else offset
        items, total = self._decision_repo.list_decisions(
            action=action.value if action else None,
            execution_status=execution_status,
            limit=fetch_limit,
            offset=fetch_offset,
        )
        if has_extra_filters:
            ent_q = entity.strip().lower() if entity and entity.strip() else None
            cnf_q = (
                conflict_type.strip().upper()
                if conflict_type and conflict_type.strip()
                else None
            )
            df_q = date_from.strip() if date_from and date_from.strip() else None
            dt_q = date_to.strip() if date_to and date_to.strip() else None

            filtered: list[MemoryDecisionResponse] = []
            for d in items:
                inc = d.incoming_memory or {}
                ent_name = str(inc.get("entity") or "").lower()
                if ent_q and ent_q not in ent_name and ent_q not in (d.explanation or "").lower():
                    continue
                if cnf_q and d.conflict_type.value.upper() != cnf_q:
                    continue
                created = (d.created_at or "")[:10]
                if df_q and created and created < df_q:
                    continue
                if dt_q and created and created > dt_q:
                    continue
                filtered.append(d)
            total = len(filtered)
            items = filtered[offset : offset + limit]
        return DecisionListResponse(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + len(items)) < total,
        )

    def evaluate_conflict(self, conflict_id: str) -> MemoryDecisionResponse:
        """Analyze an existing unresolved conflict record in read-only mode to suggest resolution."""
        if self._conflict_repo is None:
            raise NotFoundError(f"Conflict '{conflict_id}' not found.")
        cf = self._conflict_repo.get_by_id(conflict_id)
        if cf is None:
            raise NotFoundError(f"Conflict '{conflict_id}' not found.")

        incoming = self._memory_repo.get_by_id(cf.incoming_memory_id)
        existing = self._memory_repo.get_by_id(cf.existing_memory_id)
        if incoming is None or existing is None:
            raise NotFoundError(
                f"Conflict '{conflict_id}' references missing memory records."
            )

        req = ReasoningEvaluateRequest(
            entity=incoming.entity,
            entity_id=incoming.entity_id,
            property=incoming.property,
            value=incoming.value,
            data_type=incoming.data_type,
            previous_value=incoming.previous_value,
            context=incoming.context,
            raw_text=incoming.raw_text,
            source_id=incoming.source_id,
            event_time=incoming.event_time,
            valid_from=incoming.valid_from,
            valid_until=incoming.valid_until,
            temporal_expression=incoming.temporal_expression,
            temporal_precision=incoming.temporal_precision or "none",
            assertion_type=incoming.assertion_type or "affirmed",
            target_memory_id=existing.memory_id,
        )
        return self.evaluate_claim(
            req,
            persist_decision=False,
            extra_candidates=[existing],
            exclude_memory_ids={incoming.memory_id},
        )
