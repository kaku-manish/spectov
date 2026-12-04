"""Phase 5 intent-specific conflict-aware eligibility filtering."""

from typing import Any

from backend.engines.context_reasoning import ContextReasoningEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.models.conflict import ConflictResponse
from backend.models.memory import MemoryRecordResponse, MemoryStatus
from backend.models.query import QueryIntent, StructuredQuery


class ConflictAwareRetrievalFilter:
    """Separates authoritative evidence from disputed, unverified, rejected, or archived records."""

    def __init__(
        self,
        *,
        property_engine: PropertyNormalizationEngine | None = None,
        context_reasoning: ContextReasoningEngine | None = None,
    ) -> None:
        self._prop_engine = property_engine or PropertyNormalizationEngine()
        self._ctx_reasoning = context_reasoning or ContextReasoningEngine()

    def evaluate_candidate(
        self,
        memory: MemoryRecordResponse,
        structured_query: StructuredQuery,
        *,
        related_conflicts: list[ConflictResponse] | None = None,
        related_decision_memory_ids: set[str] | None = None,
    ) -> tuple[str, list[str]]:
        """
        Determine factual eligibility for the given QueryIntent.

        Returns (eligibility_status, reason_codes):
          eligibility_status in {"eligible", "conflicting", "excluded"}
        """
        intent = structured_query.query_intent
        status = memory.status
        assertion = (memory.assertion_type or "affirmed").lower()
        reasons: list[str] = []

        is_audit_or_conflict = intent in {
            QueryIntent.CONFLICT_INSPECTION,
            QueryIntent.DECISION_EXPLANATION,
        }
        decision_refs = related_decision_memory_ids or set()

        if status == MemoryStatus.ARCHIVED:
            if is_audit_or_conflict and (
                memory.memory_id in decision_refs
                or any(
                    c.existing_memory_id == memory.memory_id
                    or c.incoming_memory_id == memory.memory_id
                    for c in (related_conflicts or [])
                )
            ):
                reasons.append("AUDIT_LINKED_ARCHIVED_RECORD")
                return ("conflicting", reasons)
            reasons.append("EXCLUDED_ARCHIVED_RECORD")
            return ("excluded", reasons)

        if status == MemoryStatus.REJECTED:
            linked_open = any(
                c.status.value in {"open", "under_review"}
                and (c.existing_memory_id == memory.memory_id or c.incoming_memory_id == memory.memory_id)
                for c in (related_conflicts or [])
            )
            if intent == QueryIntent.DECISION_EXPLANATION or linked_open:
                reasons.append("AUDIT_REJECTED_CLAIM_FOR_EXPLANATION")
                return ("conflicting", reasons)
            reasons.append("EXCLUDED_REJECTED_CLAIM")
            return ("excluded", reasons)

        if status == MemoryStatus.DISPUTED or assertion == "negated":
            reasons.append("DISPUTED_OR_NEGATED_CLAIM")
            if intent == QueryIntent.CONFLICT_INSPECTION:
                return ("eligible", reasons)
            return ("conflicting", reasons)

        if status == MemoryStatus.PENDING_REVIEW or assertion in {"uncertain", "conditional"}:
            reasons.append("UNVERIFIED_PENDING_OR_UNCERTAIN_CLAIM")
            if intent == QueryIntent.CONFLICT_INSPECTION:
                return ("eligible", reasons)
            # Never promote pending_review / uncertain claims as established authoritative facts
            return ("conflicting", reasons)

        reasons.append(f"AUTHORITATIVE_{status.value.upper()}")
        return ("eligible", reasons)

    def detect_unresolved_conflict(
        self,
        *,
        eligible_memories: list[MemoryRecordResponse],
        conflicting_memories: list[MemoryRecordResponse],
        open_conflicts: list[ConflictResponse],
    ) -> tuple[bool, list[str]]:
        """Identify unresolved contradictions among comparable sources or open Conflict nodes."""
        notes: list[str] = []
        unresolved = False

        if open_conflicts:
            unresolved = True
            for cf in open_conflicts[:3]:
                notes.append(
                    f"Conflict {cf.conflict_id} ({cf.status.value}, {cf.conflict_type}): {cf.description}"
                )

        # Check two settled active memories with differing values in same entity+property+context
        by_slot: dict[tuple[str, str, str], list[MemoryRecordResponse]] = {}
        for m in eligible_memories:
            if m.status != MemoryStatus.CURRENT:
                continue
            can_prop, can_val, card = self._prop_engine.normalize_fact(
                m.property, value=m.value, raw_text=m.raw_text
            )
            if card == "multi_valued":
                continue
            ctx_norm = self._ctx_reasoning.normalize(m.context)
            ctx_key = "|".join(f"{k}={v}" for k, v in sorted(ctx_norm.items()))
            slot = (m.entity_id, can_prop or m.property, ctx_key)
            by_slot.setdefault(slot, []).append(m)

        for slot, items in by_slot.items():
            distinct_vals: list[str] = []
            for item in items:
                if not any(
                    self._prop_engine.values_equal(slot[1], item.value, prev)
                    for prev in distinct_vals
                ):
                    distinct_vals.append(item.value)
            if len(distinct_vals) >= 2:
                unresolved = True
                notes.append(
                    f"Competing active values recorded for {items[0].entity}.{slot[1]}: {', '.join(distinct_vals)}."
                )

        # Check competing disputed/pending claims against verified vs unverified authoritative source
        for cm in conflicting_memories:
            src_desc = cm.source_name or cm.source_id
            ver_tag = "verified" if cm.source_verified else "unverified"
            notes.append(
                f"Competing {cm.status.value} claim [{cm.memory_id}]: {cm.entity}.{cm.property}={cm.value} (source: {src_desc}, {ver_tag})."
            )
            # If the competing claim itself is verified OR no settled authoritative memory exists, treat as unresolved
            if cm.source_verified or not eligible_memories:
                unresolved = True

        dedup_notes = list(dict.fromkeys(notes))
        return unresolved, dedup_notes
