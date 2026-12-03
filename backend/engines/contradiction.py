"""Phase 4 automatic contradiction detection engine."""

from backend.engines.context_reasoning import ContextReasoningEngine
from backend.engines.duplicate_detection import DuplicateDetectionEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.engines.temporal_reasoning import TemporalReasoningEngine
from backend.models.entity import normalize_entity_name
from backend.models.memory import MemoryRecordResponse, MemoryStatus
from backend.models.reasoning import (
    ConflictClassification,
    ContextCompatibility,
    ContradictionAssessment,
    TemporalRelation,
)


class ContradictionDetectionEngine:
    """Classifies factual relationships & contradictions across entity, property, context, temporal, and polarity."""

    def __init__(
        self,
        *,
        property_engine: PropertyNormalizationEngine | None = None,
        context_reasoning: ContextReasoningEngine | None = None,
        temporal_reasoning: TemporalReasoningEngine | None = None,
        duplicate_detection: DuplicateDetectionEngine | None = None,
    ) -> None:
        self._prop_engine = property_engine or PropertyNormalizationEngine()
        self._ctx_reasoning = context_reasoning or ContextReasoningEngine()
        self._temp_reasoning = temporal_reasoning or TemporalReasoningEngine()
        self._dup_engine = duplicate_detection or DuplicateDetectionEngine(
            property_engine=self._prop_engine,
            context_reasoning=self._ctx_reasoning,
        )

    def evaluate(
        self,
        *,
        incoming_entity: str,
        incoming_entity_id: str | None,
        incoming_property: str,
        incoming_value: str,
        incoming_context: dict | None,
        incoming_source_id: str,
        incoming_valid_from: str | None = None,
        incoming_valid_until: str | None = None,
        incoming_precision: str = "none",
        incoming_expression: str | None = None,
        incoming_raw_text: str | None = None,
        incoming_previous_value: str | None = None,
        incoming_assertion_type: str = "affirmed",
        event_type: str | None = None,
        entity_ambiguous: bool = False,
        existing_memories: list[MemoryRecordResponse] = (),  # type: ignore[assignment]
        reference_now: str | None = None,
    ) -> ContradictionAssessment:
        """Compare incoming memory against all relevant Neo4j + Chroma candidates."""
        in_prop, in_val, prop_cardinality = self._prop_engine.normalize_fact(
            incoming_property,
            value=incoming_value,
            raw_text=incoming_raw_text,
        )
        in_prop = in_prop or incoming_property
        in_val = in_val if in_val is not None else incoming_value

        if entity_ambiguous:
            return ContradictionAssessment(
                classification=ConflictClassification.AMBIGUOUS_ENTITY,
                contradicts=False,
                property_cardinality=prop_cardinality,
                reason_codes=["ENTITY_RESOLUTION_AMBIGUOUS"],
                explanation=(
                    f"Entity '{incoming_entity}' matches candidate entities ambiguously; human confirmation required."
                ),
            )

        in_assertion = (incoming_assertion_type or "affirmed").lower()
        if in_assertion in {"uncertain", "conditional"}:
            return ContradictionAssessment(
                classification=ConflictClassification.INSUFFICIENT_EVIDENCE,
                contradicts=False,
                property_cardinality=prop_cardinality,
                reason_codes=["UNCERTAIN_OR_CONDITIONAL_ASSERTION"],
                explanation="Incoming statement expresses uncertainty/conditionality; retain as unverified review item.",
            )

        same_ent_prop_active: list[MemoryRecordResponse] = []
        for ex in existing_memories:
            if ex.status in {MemoryStatus.ARCHIVED, MemoryStatus.REJECTED}:
                continue
            same_entity = (
                bool(incoming_entity_id and ex.entity_id == incoming_entity_id)
                or normalize_entity_name(incoming_entity) == normalize_entity_name(ex.entity)
            )
            if not same_entity:
                continue
            ex_prop, _, _ = self._prop_engine.normalize_fact(
                ex.property, value=ex.value, raw_text=ex.raw_text
            )
            ex_prop = ex_prop or ex.property
            if ex_prop == in_prop:
                same_ent_prop_active.append(ex)

        # Evaluate temporal state first (handles future scheduled & historical backfill safely)
        primary_current = next(
            (m for m in same_ent_prop_active if m.status == MemoryStatus.CURRENT),
            same_ent_prop_active[0] if same_ent_prop_active else None,
        )
        temp_res = self._temp_reasoning.evaluate(
            incoming_valid_from=incoming_valid_from,
            incoming_valid_until=incoming_valid_until,
            incoming_precision=incoming_precision,
            incoming_expression=incoming_expression,
            incoming_raw_text=incoming_raw_text,
            incoming_previous_value=incoming_previous_value,
            assertion_type=in_assertion,
            event_type=event_type,
            existing_memory=primary_current,
            reference_now=reference_now,
        )

        # Duplicate check across active memories
        dup_res = self._dup_engine.evaluate(
            incoming_entity=incoming_entity,
            incoming_entity_id=incoming_entity_id,
            incoming_property=in_prop,
            incoming_value=in_val,
            incoming_context=incoming_context,
            incoming_source_id=incoming_source_id,
            incoming_valid_from=incoming_valid_from,
            incoming_valid_until=incoming_valid_until,
            incoming_assertion_type=in_assertion,
            is_historical_backfill=temp_res.is_historical_backfill,
            is_future_scheduled=temp_res.is_future_scheduled,
            existing_memories=same_ent_prop_active,
        )
        if dup_res.is_duplicate:
            return ContradictionAssessment(
                classification=ConflictClassification.SEMANTIC_DUPLICATE,
                contradicts=False,
                same_entity=True,
                same_property=True,
                same_context=True,
                different_value=False,
                overlapping_validity=True,
                property_cardinality=prop_cardinality,
                matched_memory_id=dup_res.matched_memory_id,
                reason_codes=dup_res.reason_codes,
                explanation=dup_res.explanation,
            )

        if not same_ent_prop_active:
            return ContradictionAssessment(
                classification=ConflictClassification.NO_CONFLICT,
                contradicts=False,
                property_cardinality=prop_cardinality,
                reason_codes=["NO_CONFLICTING_CANDIDATES"],
                explanation="No existing factual records exist for this entity and property.",
            )

        # Multi-valued properties allow different values in same context!
        if prop_cardinality == "multi_valued":
            # Check negated conflict specifically against identical value
            if in_assertion == "negated":
                for ex in same_ent_prop_active:
                    if ex.status == MemoryStatus.CURRENT and self._prop_engine.values_equal(
                        in_prop, in_val, ex.value
                    ):
                        ctx_res = self._ctx_reasoning.evaluate(incoming_context, ex.context)
                        if ctx_res.is_exact_match:
                            return ContradictionAssessment(
                                classification=ConflictClassification.NEGATION_CONFLICT,
                                contradicts=True,
                                same_entity=True,
                                same_property=True,
                                same_context=True,
                                different_value=False,
                                overlapping_validity=True,
                                property_cardinality=prop_cardinality,
                                matched_memory_id=ex.memory_id,
                                conflicting_memory_ids=[ex.memory_id],
                                reason_codes=["NEGATION_CONTRADICTS_ACTIVE_FACT"],
                                explanation=(
                                    f"Negated claim directly contradicts active multi-valued fact {ex.memory_id}."
                                ),
                            )
            return ContradictionAssessment(
                classification=ConflictClassification.NO_CONFLICT,
                contradicts=False,
                same_entity=True,
                same_property=True,
                different_value=True,
                property_cardinality=prop_cardinality,
                matched_memory_id=primary_current.memory_id if primary_current else None,
                reason_codes=["MULTI_VALUED_PROPERTY_COEXISTENCE"],
                explanation=(
                    f"Property '{in_prop}' is multi-valued; value '{in_val}' can legitimately coexist alongside existing values."
                ),
            )

        # Single-valued property evaluation across candidates
        same_ctx_active: list[MemoryRecordResponse] = []
        diff_ctx_active: list[MemoryRecordResponse] = []
        unknown_ctx_active: list[MemoryRecordResponse] = []

        for ex in same_ent_prop_active:
            if ex.status in {MemoryStatus.HISTORICAL, MemoryStatus.ARCHIVED, MemoryStatus.REJECTED}:
                continue
            ctx_res = self._ctx_reasoning.evaluate(incoming_context, ex.context)
            if ctx_res.compatibility in {
                ContextCompatibility.EXACT_MATCH,
                ContextCompatibility.COMPATIBLE_CONTEXT,
            }:
                same_ctx_active.append(ex)
            elif ctx_res.compatibility == ContextCompatibility.UNKNOWN_CONTEXT:
                unknown_ctx_active.append(ex)
            elif ctx_res.compatibility == ContextCompatibility.PARTIAL_CONTEXT:
                unknown_ctx_active.append(ex)
            else:
                diff_ctx_active.append(ex)

        # Negation assertions against same-context active claims
        if in_assertion == "negated":
            for ex in same_ctx_active:
                if self._prop_engine.values_equal(in_prop, in_val, ex.value):
                    return ContradictionAssessment(
                        classification=ConflictClassification.NEGATION_CONFLICT,
                        contradicts=True,
                        same_entity=True,
                        same_property=True,
                        same_context=True,
                        different_value=True,
                        overlapping_validity=True,
                        property_cardinality=prop_cardinality,
                        matched_memory_id=ex.memory_id,
                        conflicting_memory_ids=[ex.memory_id],
                        reason_codes=["NEGATION_CONTRADICTS_EXISTING_VALUE"],
                        explanation=(
                            f"Negated assertion ('not {in_val}') contradicts existing active record {ex.memory_id} ({ex.value})."
                        ),
                    )
            return ContradictionAssessment(
                classification=ConflictClassification.NO_CONFLICT,
                contradicts=False,
                same_entity=True,
                same_property=True,
                same_context=bool(same_ctx_active),
                different_value=True,
                property_cardinality=prop_cardinality,
                matched_memory_id=primary_current.memory_id if primary_current else None,
                reason_codes=["NEGATIVE_ASSERTION_NON_CONTRADICTORY"],
                explanation="Negated statement does not assert an incompatible active value; preserve negated assertion.",
            )

        if same_ctx_active:
            target = next(
                (m for m in same_ctx_active if m.status == MemoryStatus.CURRENT),
                same_ctx_active[0],
            )
            diff_val = not self._prop_engine.values_equal(in_prop, in_val, target.value)

            # Evaluate target-specific temporal relation
            target_temp = self._temp_reasoning.evaluate(
                incoming_valid_from=incoming_valid_from,
                incoming_valid_until=incoming_valid_until,
                incoming_precision=incoming_precision,
                incoming_expression=incoming_expression,
                incoming_raw_text=incoming_raw_text,
                incoming_previous_value=incoming_previous_value,
                assertion_type=in_assertion,
                event_type=event_type,
                existing_memory=target,
                reference_now=reference_now,
            )

            if target_temp.is_future_scheduled or target_temp.is_historical_backfill:
                return ContradictionAssessment(
                    classification=ConflictClassification.NO_CONFLICT,
                    contradicts=False,
                    same_entity=True,
                    same_property=True,
                    same_context=True,
                    different_value=diff_val,
                    overlapping_validity=target_temp.intervals_overlap,
                    property_cardinality=prop_cardinality,
                    matched_memory_id=target.memory_id,
                    reason_codes=target_temp.reason_codes,
                    explanation=target_temp.explanation,
                )

            if diff_val and target_temp.relation in {
                TemporalRelation.EXPLICIT_MIGRATION,
                TemporalRelation.TEMPORAL_PROGRESSION,
            }:
                return ContradictionAssessment(
                    classification=ConflictClassification.TEMPORAL_UPDATE,
                    contradicts=False,
                    same_entity=True,
                    same_property=True,
                    same_context=True,
                    different_value=True,
                    overlapping_validity=target_temp.intervals_overlap,
                    property_cardinality=prop_cardinality,
                    matched_memory_id=target.memory_id,
                    reason_codes=target_temp.reason_codes,
                    explanation=target_temp.explanation,
                )

            if diff_val and target_temp.relation == TemporalRelation.AMBIGUOUS_TEMPORAL:
                return ContradictionAssessment(
                    classification=ConflictClassification.PARTIAL_INFORMATION,
                    contradicts=True,
                    same_entity=True,
                    same_property=True,
                    same_context=True,
                    different_value=True,
                    overlapping_validity=True,
                    property_cardinality=prop_cardinality,
                    matched_memory_id=target.memory_id,
                    conflicting_memory_ids=[target.memory_id],
                    reason_codes=target_temp.reason_codes,
                    explanation=target_temp.explanation,
                )

            if diff_val:
                # Overlapping single-valued conflicting value in the same context
                conflict_ids = [
                    m.memory_id
                    for m in same_ctx_active
                    if not self._prop_engine.values_equal(in_prop, in_val, m.value)
                ]
                cls = (
                    ConflictClassification.SOURCE_DISAGREEMENT
                    if incoming_source_id != target.source_id and target_temp.relation == TemporalRelation.FACTUAL_CORRECTION
                    else ConflictClassification.DIRECT_CONTRADICTION
                )
                return ContradictionAssessment(
                    classification=cls,
                    contradicts=True,
                    same_entity=True,
                    same_property=True,
                    same_context=True,
                    different_value=True,
                    overlapping_validity=target_temp.intervals_overlap,
                    property_cardinality=prop_cardinality,
                    matched_memory_id=target.memory_id,
                    conflicting_memory_ids=conflict_ids,
                    reason_codes=[
                        "SAME_CANONICAL_ENTITY",
                        "SAME_CANONICAL_PROPERTY",
                        "MATCHING_CONTEXT",
                        "DIFFERENT_VALUE_SINGLE_VALUED",
                        "OVERLAPPING_VALIDITY",
                    ],
                    explanation=(
                        f"Incoming value '{in_val}' directly conflicts with active record {target.memory_id} "
                        f"('{target.value}') for single-valued {incoming_entity}.{in_prop} in matching context."
                    ),
                )

        if unknown_ctx_active:
            target = unknown_ctx_active[0]
            diff_val = not self._prop_engine.values_equal(in_prop, in_val, target.value)
            return ContradictionAssessment(
                classification=ConflictClassification.AMBIGUOUS_CONTEXT
                if not incoming_context
                else ConflictClassification.PARTIAL_INFORMATION,
                contradicts=False,
                same_entity=True,
                same_property=True,
                same_context=False,
                different_value=diff_val,
                overlapping_validity=True,
                property_cardinality=prop_cardinality,
                matched_memory_id=target.memory_id,
                conflicting_memory_ids=[target.memory_id] if diff_val else [],
                reason_codes=["MISSING_OR_PARTIAL_CONTEXT", "REQUIRES_SCOPE_CONFIRMATION"],
                explanation=(
                    f"Existing scoped memories exist (e.g., {target.memory_id} in {target.context}), "
                    "but incoming context is missing or partial; flagging to avoid false merge or contradiction."
                ),
            )

        if diff_ctx_active:
            return ContradictionAssessment(
                classification=ConflictClassification.CONTEXT_DIFFERENCE,
                contradicts=False,
                same_entity=True,
                same_property=True,
                same_context=False,
                different_value=any(
                    not self._prop_engine.values_equal(in_prop, in_val, m.value)
                    for m in diff_ctx_active
                ),
                overlapping_validity=False,
                property_cardinality=prop_cardinality,
                matched_memory_id=diff_ctx_active[0].memory_id,
                reason_codes=["DISTINCT_CONTEXT_COEXISTENCE"],
                explanation=(
                    f"Existing records belong to distinct contexts ({[m.context for m in diff_ctx_active[:2]]}); facts may safely coexist."
                ),
            )

        return ContradictionAssessment(
            classification=ConflictClassification.NO_CONFLICT,
            contradicts=False,
            same_entity=True,
            same_property=True,
            property_cardinality=prop_cardinality,
            matched_memory_id=primary_current.memory_id if primary_current else None,
            reason_codes=["HISTORICAL_ONLY_EXISTING"],
            explanation="Only historical or non-active memories exist for this entity and property.",
        )
