"""Phase 4 deterministic 14-step intelligent memory decision engine."""

from datetime import datetime, timezone
import time
from typing import Any
from uuid import uuid4

from backend.engines.confidence import ConfidenceScoringEngine
from backend.engines.context_reasoning import ContextReasoningEngine
from backend.engines.contradiction import ContradictionDetectionEngine
from backend.engines.decision_explainer import DecisionExplainer
from backend.engines.dependency_analysis import DependencyAnalysisEngine
from backend.engines.duplicate_detection import DuplicateDetectionEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.engines.provenance_reasoning import ProvenanceReasoningEngine
from backend.engines.temporal_reasoning import TemporalReasoningEngine
from backend.models.decision import (
    DecisionOperation,
    MemoryDecisionResponse,
    ProposedGraphOperation,
)
from backend.models.entity import normalize_entity_name
from backend.models.memory import MemoryRecordResponse, MemoryStatus
from backend.models.policy import ReasoningPolicyConfig
from backend.models.reasoning import (
    ConflictClassification,
    ContextCompatibility,
    ContextReasoningResult,
    DependencyImpactItem,
    TemporalRelation,
)
from backend.models.source import SourceResponse


class DecisionEngine:
    """Orchestrates context, temporal, duplicate, contradiction, provenance, dependency, and confidence engines."""

    def __init__(
        self,
        *,
        policy_config: ReasoningPolicyConfig | None = None,
        property_engine: PropertyNormalizationEngine | None = None,
        context_reasoning: ContextReasoningEngine | None = None,
        temporal_reasoning: TemporalReasoningEngine | None = None,
        duplicate_detection: DuplicateDetectionEngine | None = None,
        contradiction_engine: ContradictionDetectionEngine | None = None,
        provenance_engine: ProvenanceReasoningEngine | None = None,
        confidence_engine: ConfidenceScoringEngine | None = None,
        dependency_engine: DependencyAnalysisEngine | None = None,
        explainer: DecisionExplainer | None = None,
    ) -> None:
        self._policy = policy_config or ReasoningPolicyConfig()
        self._prop_engine = property_engine or PropertyNormalizationEngine()
        self._ctx_reasoning = context_reasoning or ContextReasoningEngine()
        self._temp_reasoning = temporal_reasoning or TemporalReasoningEngine()
        self._dup_engine = duplicate_detection or DuplicateDetectionEngine(
            property_engine=self._prop_engine,
            context_reasoning=self._ctx_reasoning,
        )
        self._contradiction = contradiction_engine or ContradictionDetectionEngine(
            property_engine=self._prop_engine,
            context_reasoning=self._ctx_reasoning,
            temporal_reasoning=self._temp_reasoning,
            duplicate_detection=self._dup_engine,
        )
        self._provenance = provenance_engine or ProvenanceReasoningEngine(self._policy)
        self._confidence = confidence_engine or ConfidenceScoringEngine(
            policy_config=self._policy,
            context_reasoning=self._ctx_reasoning,
            temporal_reasoning=self._temp_reasoning,
        )
        self._dependency = dependency_engine or DependencyAnalysisEngine(
            max_depth=self._policy.dependency_max_depth
        )
        self._explainer = explainer or DecisionExplainer()

    @staticmethod
    def _new_decision_id() -> str:
        return f"DEC-{uuid4().hex[:12].upper()}"

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def _build_proposed_operations(
        self,
        *,
        action: DecisionOperation,
        entity: str,
        canonical_property: str,
        normalized_value: str,
        target_memory_id: str | None,
        new_status: str,
        close_valid_until: str | None,
        affected_entities: list[DependencyImpactItem],
    ) -> list[ProposedGraphOperation]:
        ops: list[ProposedGraphOperation] = []
        if action == DecisionOperation.ADD:
            ops.append(
                ProposedGraphOperation(
                    operation_type="CREATE_MEMORY",
                    description=f"Create {entity}.{canonical_property}='{normalized_value}' with status='{new_status}'.",
                    details={"status": new_status},
                )
            )
        elif action == DecisionOperation.COEXIST:
            ops.append(
                ProposedGraphOperation(
                    operation_type="CREATE_COEXISTING_MEMORY",
                    target_id=target_memory_id,
                    description=(
                        f"Create coexisting active memory for {entity}.{canonical_property}='{normalized_value}' "
                        f"without modifying {target_memory_id or 'existing scoped memories'}."
                    ),
                    details={"status": "current"},
                )
            )
        elif action == DecisionOperation.MERGE:
            ops.append(
                ProposedGraphOperation(
                    operation_type="MERGE_CORROBORATION",
                    target_id=target_memory_id,
                    description=(
                        f"Attach SUPPORTS / corroboration provenance to existing memory {target_memory_id} "
                        "without creating duplicate active facts."
                    ),
                )
            )
        elif action == DecisionOperation.UPDATE:
            ops.append(
                ProposedGraphOperation(
                    operation_type="SUPERSEDE_MEMORY",
                    target_id=target_memory_id,
                    description=(
                        f"Set prior memory {target_memory_id} status='historical' "
                        f"(valid_until={close_valid_until or 'event_time'}), link SUPERSEDES, and set new memory status='current'."
                    ),
                    details={"close_valid_until": close_valid_until},
                )
            )
        elif action == DecisionOperation.REPLACE:
            ops.append(
                ProposedGraphOperation(
                    operation_type="FACTUAL_CORRECTION_REPLACE",
                    target_id=target_memory_id,
                    description=(
                        f"Requires explicit confirmation (confirm_replace=true): archive erroneous memory {target_memory_id} "
                        "and activate corrected replacement with CORRECTS audit trail."
                    ),
                    details={"requires_confirm_replace": True},
                )
            )
        elif action == DecisionOperation.DISPUTE:
            ops.append(
                ProposedGraphOperation(
                    operation_type="REGISTER_CONFLICT",
                    target_id=target_memory_id,
                    description=(
                        f"Store incoming claim as status='pending_review', preserve active memory {target_memory_id}, "
                        "and register an unresolved Conflict node."
                    ),
                )
            )
        elif action == DecisionOperation.REJECT:
            ops.append(
                ProposedGraphOperation(
                    operation_type="REJECT_CLAIM",
                    target_id=target_memory_id,
                    description="Store incoming claim with status='rejected' and preserve authoritative active state unchanged.",
                )
            )
        else:  # FLAG
            ops.append(
                ProposedGraphOperation(
                    operation_type="FLAG_FOR_REVIEW",
                    target_id=target_memory_id,
                    description="Persist claim as status='pending_review' requiring human verification before modifying active graph.",
                )
            )

        if affected_entities and action in {
            DecisionOperation.UPDATE,
            DecisionOperation.REPLACE,
            DecisionOperation.DISPUTE,
            DecisionOperation.ADD,
        }:
            ops.append(
                ProposedGraphOperation(
                    operation_type="RECORD_DEPENDENCY_IMPACT",
                    description=(
                        f"Notify review of {len(affected_entities)} upstream dependent entity/entities (no automatic rewrite)."
                    ),
                    details={"affected_entity_ids": [e.entity_id for e in affected_entities]},
                )
            )
        return ops

    def evaluate(
        self,
        *,
        entity: str,
        entity_id: str | None = None,
        entity_type: str = "concept",
        property_name: str,
        value: str,
        data_type: str = "string",
        previous_value: str | None = None,
        context: dict[str, Any] | None = None,
        raw_text: str | None = None,
        source_id: str,
        incoming_source: SourceResponse | None = None,
        valid_from: str | None = None,
        valid_until: str | None = None,
        temporal_precision: str = "none",
        temporal_expression: str | None = None,
        assertion_type: str = "affirmed",
        event_type: str | None = None,
        entity_ambiguous: bool = False,
        target_memory_id: str | None = None,
        candidate_memories: list[MemoryRecordResponse] = (),  # type: ignore[assignment]
        source_lookup: dict[str, SourceResponse] | None = None,
        affected_entities: list[DependencyImpactItem] = (),  # type: ignore[assignment]
        reference_now: datetime | str | None = None,
        extra_warnings: list[str] | None = None,
    ) -> MemoryDecisionResponse:
        """Run all Phase 4 reasoning engines in deterministic 14-step priority order."""
        started = time.perf_counter()

        in_prop, in_val, prop_cardinality = self._prop_engine.normalize_fact(
            property_name,
            value=value,
            raw_text=raw_text,
        )
        in_prop = in_prop or property_name
        in_val = in_val if in_val is not None else value
        prop_spec = self._prop_engine.get_spec(in_prop)
        normalized_ctx = self._ctx_reasoning.normalize(context)
        in_assertion = (assertion_type or "affirmed").strip().lower()

        same_ent_prop_active: list[MemoryRecordResponse] = []
        same_ent_prop_all: list[MemoryRecordResponse] = []
        for ex in candidate_memories:
            same_ent = (
                bool(entity_id and ex.entity_id == entity_id)
                or normalize_entity_name(entity) == normalize_entity_name(ex.entity)
            )
            if not same_ent:
                continue
            ex_prop, _, _ = self._prop_engine.normalize_fact(
                ex.property, value=ex.value, raw_text=ex.raw_text
            )
            ex_prop = ex_prop or ex.property
            if ex_prop != in_prop:
                continue
            same_ent_prop_all.append(ex)
            if ex.status not in {MemoryStatus.ARCHIVED, MemoryStatus.REJECTED}:
                same_ent_prop_active.append(ex)

        # Anchor candidate for single-record context / temporal comparisons
        anchor_memory: MemoryRecordResponse | None = None
        if target_memory_id:
            anchor_memory = next(
                (m for m in same_ent_prop_all if m.memory_id == target_memory_id),
                None,
            )
        if anchor_memory is None:
            anchor_memory = next(
                (m for m in same_ent_prop_active if m.status == MemoryStatus.CURRENT),
                same_ent_prop_active[0] if same_ent_prop_active else None,
            )

        temporal_res = self._temp_reasoning.evaluate(
            incoming_valid_from=valid_from,
            incoming_valid_until=valid_until,
            incoming_precision=temporal_precision,
            incoming_expression=temporal_expression,
            incoming_raw_text=raw_text,
            incoming_previous_value=previous_value,
            assertion_type=in_assertion,
            event_type=event_type,
            existing_memory=anchor_memory,
            reference_now=reference_now,
        )

        duplicate_res = self._dup_engine.evaluate(
            incoming_entity=entity,
            incoming_entity_id=entity_id,
            incoming_property=in_prop,
            incoming_value=in_val,
            incoming_context=normalized_ctx,
            incoming_source_id=source_id,
            incoming_valid_from=valid_from,
            incoming_valid_until=valid_until,
            incoming_assertion_type=in_assertion,
            is_historical_backfill=temporal_res.is_historical_backfill,
            is_future_scheduled=temporal_res.is_future_scheduled,
            existing_memories=same_ent_prop_active,
        )

        contradiction_res = self._contradiction.evaluate(
            incoming_entity=entity,
            incoming_entity_id=entity_id,
            incoming_property=in_prop,
            incoming_value=in_val,
            incoming_context=normalized_ctx,
            incoming_source_id=source_id,
            incoming_valid_from=valid_from,
            incoming_valid_until=valid_until,
            incoming_precision=temporal_precision,
            incoming_expression=temporal_expression,
            incoming_raw_text=raw_text,
            incoming_previous_value=previous_value,
            incoming_assertion_type=in_assertion,
            event_type=event_type,
            entity_ambiguous=entity_ambiguous,
            existing_memories=same_ent_prop_active,
            reference_now=reference_now,
        )

        primary_matched_id = (
            target_memory_id
            or duplicate_res.matched_memory_id
            or contradiction_res.matched_memory_id
            or (anchor_memory.memory_id if anchor_memory else None)
        )
        matched_memory = next(
            (m for m in same_ent_prop_all if m.memory_id == primary_matched_id),
            anchor_memory,
        )

        # Refine temporal assessment specifically against the matched target memory if it differed from anchor
        if matched_memory is not None and matched_memory != anchor_memory:
            temporal_res = self._temp_reasoning.evaluate(
                incoming_valid_from=valid_from,
                incoming_valid_until=valid_until,
                incoming_precision=temporal_precision,
                incoming_expression=temporal_expression,
                incoming_raw_text=raw_text,
                incoming_previous_value=previous_value,
                assertion_type=in_assertion,
                event_type=event_type,
                existing_memory=matched_memory,
                reference_now=reference_now,
            )

        context_res: ContextReasoningResult | None = (
            self._ctx_reasoning.evaluate(normalized_ctx, matched_memory.context)
            if matched_memory is not None
            else self._ctx_reasoning.evaluate(normalized_ctx, normalized_ctx)
        )

        supporting_memories = [
            m
            for m in same_ent_prop_active
            if self._prop_engine.values_equal(in_prop, in_val, m.value)
            and self._ctx_reasoning.evaluate(normalized_ctx, m.context).compatibility
            == ContextCompatibility.EXACT_MATCH
        ]
        contradicting_memories = [
            m
            for m in same_ent_prop_active
            if m.memory_id in contradiction_res.conflicting_memory_ids
        ]

        provenance_res = self._provenance.evaluate(
            incoming_source_id=source_id,
            incoming_source=incoming_source,
            entity_type=entity_type,
            canonical_property=in_prop,
            context=normalized_ctx,
            supporting_memories=supporting_memories,
            contradicting_memories=contradicting_memories,
            source_lookup=source_lookup,
        )

        # Deterministic 14-step action selection
        warnings: list[str] = list(extra_warnings or [])
        reason_codes: list[str] = list(provenance_res.reason_codes)
        ambiguity_flags: list[str] = []
        recommended_action = DecisionOperation.ADD
        conflict_type = contradiction_res.classification
        proposed_new_status = "current"
        requires_review = True

        # Step 1: Ambiguous entity resolution
        if entity_ambiguous:
            recommended_action = DecisionOperation.FLAG
            conflict_type = ConflictClassification.AMBIGUOUS_ENTITY
            proposed_new_status = "pending_review"
            ambiguity_flags.append("ambiguous_entity_resolution")
            reason_codes.append("STEP1_AMBIGUOUS_ENTITY")

        # Step 2: Invalid temporal bounds or uncertain/conditional assertion
        elif temporal_res.proposed_new_status == "rejected":
            recommended_action = DecisionOperation.REJECT
            conflict_type = ConflictClassification.INSUFFICIENT_EVIDENCE
            proposed_new_status = "rejected"
            ambiguity_flags.append("invalid_validity_interval")
            reason_codes.append("STEP2_INVALID_TEMPORAL_INTERVAL")
            warnings.append("Invalid validity interval: valid_until must follow valid_from.")

        elif in_assertion in {"uncertain", "conditional"}:
            recommended_action = DecisionOperation.FLAG
            conflict_type = ConflictClassification.INSUFFICIENT_EVIDENCE
            proposed_new_status = "pending_review"
            ambiguity_flags.append("uncertain_assertion")
            reason_codes.append("STEP2_UNCERTAIN_OR_CONDITIONAL_CLAIM")
            warnings.append(
                "Uncertain or conditional phrasing detected; flagged for review instead of updating active memory."
            )

        # Step 3: Ambiguous temporal date (precision == unknown)
        elif temporal_res.relation == TemporalRelation.AMBIGUOUS_TEMPORAL:
            recommended_action = DecisionOperation.FLAG
            if contradiction_res.conflicting_memory_ids:
                conflict_type = ConflictClassification.PARTIAL_INFORMATION
            else:
                conflict_type = ConflictClassification.INSUFFICIENT_EVIDENCE
            proposed_new_status = "pending_review"
            ambiguity_flags.append("ambiguous_temporal_date")
            reason_codes.append("STEP3_AMBIGUOUS_TEMPORAL_DATE")
            warnings.append("Ambiguous temporal phrase lacks a resolved effective date.")

        # Step 4: Future scheduled claim
        elif temporal_res.is_future_scheduled:
            if temporal_res.has_ambiguous_date:
                recommended_action = DecisionOperation.FLAG
                conflict_type = ConflictClassification.PARTIAL_INFORMATION
                proposed_new_status = "pending_review"
                ambiguity_flags.append("missing_future_effective_date")
            else:
                recommended_action = DecisionOperation.ADD
                conflict_type = ConflictClassification.NO_CONFLICT
                proposed_new_status = "scheduled"
                requires_review = False
            reason_codes.append("STEP4_FUTURE_SCHEDULED_PRESERVES_CURRENT")

        # Step 5: Historical backfill
        elif temporal_res.is_historical_backfill:
            if duplicate_res.is_duplicate:
                recommended_action = DecisionOperation.MERGE
                conflict_type = ConflictClassification.SEMANTIC_DUPLICATE
                proposed_new_status = "historical"
                requires_review = False
                reason_codes.append("STEP5_HISTORICAL_DUPLICATE_MERGE")
            else:
                recommended_action = DecisionOperation.ADD
                conflict_type = ConflictClassification.NO_CONFLICT
                proposed_new_status = "historical"
                requires_review = False
                reason_codes.append("STEP5_HISTORICAL_BACKFILL_PRESERVES_CURRENT")

        # Step 6: Semantic or exact duplicate
        elif duplicate_res.is_duplicate:
            recommended_action = DecisionOperation.MERGE
            conflict_type = ConflictClassification.SEMANTIC_DUPLICATE
            proposed_new_status = "merged"
            requires_review = duplicate_res.same_source_repeat
            reason_codes.extend(duplicate_res.reason_codes)
            reason_codes.append("STEP6_DUPLICATE_CORROBORATION_MERGE")
            if duplicate_res.same_source_repeat:
                warnings.append(
                    "Repeated claim from the same source_id adds no independent corroboration."
                )

        # Step 7: Negation conflict against active claim
        elif conflict_type == ConflictClassification.NEGATION_CONFLICT:
            recommended_action = DecisionOperation.DISPUTE
            proposed_new_status = "pending_review"
            requires_review = True
            reason_codes.append("STEP8_NEGATION_CONTRADICTION")

        # Step 8: Clean new fact (no active conflicting/scoped records for same entity+property)
        elif not [
            m
            for m in same_ent_prop_active
            if m.status in {MemoryStatus.CURRENT, MemoryStatus.PENDING_REVIEW, MemoryStatus.SCHEDULED}
        ]:
            recommended_action = DecisionOperation.ADD
            conflict_type = ConflictClassification.NO_CONFLICT
            proposed_new_status = "current"
            requires_review = not provenance_res.source_verified
            reason_codes.append("STEP7_CLEAN_NEW_FACT_ADD")

        # Step 9: Multi-valued distinct fact OR distinct explicit context coexistence
        elif prop_cardinality == "multi_valued":
            recommended_action = DecisionOperation.COEXIST
            conflict_type = ConflictClassification.NO_CONFLICT
            proposed_new_status = "current"
            requires_review = False
            reason_codes.append("STEP9_MULTI_VALUED_COEXIST")

        elif conflict_type == ConflictClassification.CONTEXT_DIFFERENCE:
            recommended_action = DecisionOperation.COEXIST
            proposed_new_status = "current"
            requires_review = False
            reason_codes.append("STEP10_DISTINCT_CONTEXT_COEXIST")

        # Step 10: Ambiguous / missing context against existing scoped records
        elif conflict_type in {
            ConflictClassification.AMBIGUOUS_CONTEXT,
            ConflictClassification.PARTIAL_INFORMATION,
        }:
            recommended_action = DecisionOperation.FLAG
            proposed_new_status = "pending_review"
            ambiguity_flags.append("missing_or_partial_context")
            requires_review = True
            reason_codes.append("STEP10_AMBIGUOUS_CONTEXT_FLAG")

        # Step 11: Explicit migration / valid temporal progression
        elif conflict_type == ConflictClassification.TEMPORAL_UPDATE:
            if (
                provenance_res.authority_margin is not None
                and provenance_res.authority_margin <= -0.30
                and not provenance_res.source_verified
            ):
                recommended_action = DecisionOperation.DISPUTE
                proposed_new_status = "pending_review"
                requires_review = True
                reason_codes.append("STEP11_LOW_AUTHORITY_MIGRATION_DISPUTED")
                warnings.append(
                    "Low-authority unverified source cannot supersede a higher-authority current record without review."
                )
            else:
                recommended_action = DecisionOperation.UPDATE
                proposed_new_status = "current"
                requires_review = not provenance_res.source_verified
                reason_codes.append("STEP11_TEMPORAL_UPDATE_SUPERSEDE")

        # Step 12: Direct contradiction / factual correction / source disagreement
        else:
            is_correction = temporal_res.relation == TemporalRelation.FACTUAL_CORRECTION
            stronger_or_equal_verified = (
                provenance_res.source_verified
                and (provenance_res.authority_margin is None or provenance_res.authority_margin >= 0.0)
            )
            if is_correction and stronger_or_equal_verified:
                recommended_action = DecisionOperation.REPLACE
                proposed_new_status = "current"
                requires_review = True  # Explicit confirm_replace gate enforced downstream
                reason_codes.append("STEP12_AUTHORIZED_FACTUAL_CORRECTION_REPLACE")
                warnings.append(
                    "REPLACE supersedes an erroneous active record; explicit confirmation (confirm_replace=true) required."
                )
            elif (
                (provenance_res.existing_strongest_authority or 0.0) >= 0.75
                and not provenance_res.source_verified
                and provenance_res.context_adjusted_authority <= 0.45
                and provenance_res.independent_supporting_sources == 0
                and (provenance_res.authority_margin or 0.0) <= -0.35
            ):
                recommended_action = DecisionOperation.REJECT
                proposed_new_status = "rejected"
                requires_review = True
                reason_codes.append("STEP12_WEAK_UNVERIFIED_CLAIM_REJECTED")
                warnings.append(
                    "Weak unverified claim contradicts verified authoritative memory and will be recorded as rejected."
                )
            else:
                recommended_action = DecisionOperation.DISPUTE
                proposed_new_status = "pending_review"
                requires_review = True
                reason_codes.append("STEP12_UNRESOLVED_CONTRADICTION_DISPUTE")

        # Compute heuristic confidence breakdown
        confidence = self._confidence.compute(
            provenance=provenance_res,
            valid_from=temporal_res.incoming_valid_from if temporal_res.incoming_valid_from is not None else valid_from,
            valid_until=temporal_res.incoming_valid_until if temporal_res.incoming_valid_until is not None else valid_until,
            temporal_precision=temporal_precision,
            temporal_expression=temporal_expression,
            assertion_type=in_assertion,
            context=normalized_ctx,
            context_scoped=prop_spec.context_scoped if prop_spec is not None else True,
            contradicts=contradiction_res.contradicts,
            contradiction_classification=conflict_type,
            temporal_relation=temporal_res.relation,
            ambiguity_flags=ambiguity_flags,
        )

        # Downgrade unverified low-confidence UPDATE to FLAG cleanly
        if (
            recommended_action == DecisionOperation.UPDATE
            and confidence.strength_band == "low"
            and not provenance_res.source_verified
        ):
            recommended_action = DecisionOperation.FLAG
            proposed_new_status = "pending_review"
            requires_review = True
            reason_codes.append("STEP13_LOW_CONFIDENCE_DOWNGRADED_TO_FLAG")

        affected_list = list(affected_entities)
        if affected_list and recommended_action in {
            DecisionOperation.UPDATE,
            DecisionOperation.REPLACE,
            DecisionOperation.DISPUTE,
        }:
            requires_review = True
            warnings.append(
                f"{len(affected_list)} dependent entity/entities may be affected and should be reviewed."
            )

        matched_ids: list[str] = []
        if duplicate_res.matched_memory_id:
            matched_ids.append(duplicate_res.matched_memory_id)
        for mid in contradiction_res.conflicting_memory_ids:
            if mid not in matched_ids:
                matched_ids.append(mid)
        if contradiction_res.matched_memory_id and contradiction_res.matched_memory_id not in matched_ids:
            matched_ids.append(contradiction_res.matched_memory_id)

        proposed_ops = self._build_proposed_operations(
            action=recommended_action,
            entity=entity,
            canonical_property=in_prop,
            normalized_value=in_val,
            target_memory_id=primary_matched_id,
            new_status=proposed_new_status,
            close_valid_until=temporal_res.proposed_close_valid_until,
            affected_entities=affected_list,
        )

        explanation = self._explainer.explain(
            recommended_action=recommended_action,
            conflict_type=conflict_type,
            entity=entity,
            canonical_property=in_prop,
            normalized_value=in_val,
            matched_memory_ids=matched_ids,
            context_assessment=context_res,
            temporal_assessment=temporal_res,
            duplicate_assessment=duplicate_res,
            contradiction_assessment=contradiction_res,
            provenance_assessment=provenance_res,
            confidence=confidence,
            affected_entities=affected_list,
        )

        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        dedup_reason_codes = list(dict.fromkeys(reason_codes + temporal_res.reason_codes))
        dedup_warnings = list(dict.fromkeys(warnings))

        return MemoryDecisionResponse(
            decision_id=self._new_decision_id(),
            recommended_action=recommended_action,
            selected_action=None,
            conflict_type=conflict_type,
            incoming_memory={
                "entity": entity,
                "entity_id": entity_id,
                "entity_type": entity_type,
                "property": in_prop,
                "original_property": property_name,
                "value": in_val,
                "original_value": value,
                "data_type": data_type,
                "previous_value": previous_value,
                "context": normalized_ctx,
                "source_id": source_id,
                "valid_from": temporal_res.incoming_valid_from
                if temporal_res.is_historical_backfill
                else (temporal_res.incoming_valid_from or valid_from),
                "valid_until": temporal_res.incoming_valid_until
                if temporal_res.is_historical_backfill
                else (temporal_res.incoming_valid_until or valid_until),
                "temporal_precision": temporal_precision,
                "temporal_expression": temporal_expression,
                "assertion_type": in_assertion,
                "proposed_status": proposed_new_status,
                "proposed_close_valid_until": temporal_res.proposed_close_valid_until,
                "raw_text": raw_text,
            },
            matched_memory_ids=matched_ids,
            reason_codes=dedup_reason_codes,
            explanation=explanation,
            confidence=confidence,
            requires_review=requires_review,
            proposed_operations=proposed_ops,
            affected_entities=affected_list,
            warnings=dedup_warnings,
            policy_version=self._policy.policy_version,
            execution_status="pending_review",
            created_at=self._now_iso(),
            reasoning_latency_ms=latency_ms,
            context_assessment=context_res,
            temporal_assessment=temporal_res,
            duplicate_assessment=duplicate_res,
            contradiction_assessment=contradiction_res,
            provenance_assessment=provenance_res,
        )
