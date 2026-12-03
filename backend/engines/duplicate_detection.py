"""Phase 4 exact & semantic duplicate detection engine."""

from backend.engines.context_reasoning import ContextReasoningEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.models.entity import normalize_entity_name
from backend.models.memory import MemoryRecordResponse, MemoryStatus
from backend.models.reasoning import ContextCompatibility, DuplicateAssessment


class DuplicateDetectionEngine:
    """Identifies semantically equivalent factual claims without blindly collapsing by vector similarity alone."""

    def __init__(
        self,
        *,
        property_engine: PropertyNormalizationEngine | None = None,
        context_reasoning: ContextReasoningEngine | None = None,
    ) -> None:
        self._prop_engine = property_engine or PropertyNormalizationEngine()
        self._ctx_reasoning = context_reasoning or ContextReasoningEngine()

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
        incoming_assertion_type: str = "affirmed",
        is_historical_backfill: bool = False,
        is_future_scheduled: bool = False,
        existing_memories: list[MemoryRecordResponse] = (),  # type: ignore[assignment]
    ) -> DuplicateAssessment:
        """Return DuplicateAssessment when all equivalence criteria hold."""
        in_prop, in_val, _ = self._prop_engine.normalize_fact(
            incoming_property,
            value=incoming_value,
        )
        in_prop = in_prop or incoming_property
        in_val = in_val if in_val is not None else incoming_value

        for existing in existing_memories:
            if existing.status in {MemoryStatus.ARCHIVED, MemoryStatus.REJECTED}:
                continue

            same_entity = (
                bool(incoming_entity_id and existing.entity_id == incoming_entity_id)
                or normalize_entity_name(incoming_entity) == normalize_entity_name(existing.entity)
            )
            if not same_entity:
                continue

            ex_prop, ex_val, _ = self._prop_engine.normalize_fact(
                existing.property,
                value=existing.value,
                raw_text=existing.raw_text,
            )
            ex_prop = ex_prop or existing.property
            if in_prop != ex_prop:
                continue

            if not self._prop_engine.values_equal(in_prop, in_val, ex_val or existing.value):
                continue

            ctx_res = self._ctx_reasoning.evaluate(incoming_context, existing.context)
            if ctx_res.compatibility != ContextCompatibility.EXACT_MATCH:
                continue

            # Assertion polarity must match (never merge negated/uncertain with affirmed claim).
            ex_assertion = (existing.assertion_type or "affirmed").lower()
            in_assertion = (incoming_assertion_type or "affirmed").lower()
            assertion_compatible = in_assertion == ex_assertion
            if not assertion_compatible:
                continue

            # Never merge a historical fact with an active current fact, or a scheduled future transition with current.
            if is_historical_backfill and existing.status == MemoryStatus.CURRENT:
                continue
            if is_future_scheduled and existing.status == MemoryStatus.CURRENT:
                continue
            if existing.status == MemoryStatus.HISTORICAL and not is_historical_backfill:
                # Re-stating an old historical version as if current is not an equivalent active duplicate.
                continue

            # Check existing provenance + prior merged supporting sources
            known_sources: set[str] = {existing.source_id}
            sup_sources = (existing.metadata or {}).get("supporting_source_ids")
            if isinstance(sup_sources, list):
                known_sources.update(str(s) for s in sup_sources if s)

            same_source_repeat = incoming_source_id in known_sources
            exact_text_match = (existing.value or "").strip().lower() == incoming_value.strip().lower() and existing.property == incoming_property

            codes = [
                "SAME_CANONICAL_ENTITY",
                "SAME_CANONICAL_PROPERTY",
                "EQUIVALENT_NORMALIZED_VALUE",
                "EXACT_CONTEXT_MATCH",
                "COMPATIBLE_TEMPORAL_STATE",
            ]
            if same_source_repeat:
                codes.append("SAME_SOURCE_REPEATED_EVIDENCE")
            else:
                codes.append("INDEPENDENT_CORROBORATING_SOURCE")

            return DuplicateAssessment(
                is_duplicate=True,
                duplicate_kind="exact" if exact_text_match else "semantic",
                matched_memory_id=existing.memory_id,
                same_source_repeat=same_source_repeat,
                independent_source=not same_source_repeat,
                temporal_compatible=True,
                assertion_compatible=True,
                reason_codes=codes,
                explanation=(
                    f"Matches existing memory {existing.memory_id} on {existing.entity}.{in_prop}={in_val} "
                    f"in identical context ({'repeated claim from same source' if same_source_repeat else 'corroborated by independent source'})."
                ),
            )

        return DuplicateAssessment(
            is_duplicate=False,
            duplicate_kind="none",
            explanation="No equivalent existing memory with matching entity, property, value, context, and temporal state.",
        )
