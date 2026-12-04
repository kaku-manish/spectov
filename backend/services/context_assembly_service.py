"""Phase 5 knowledge context assembly service building sanitized, bounded evidence payloads for Gemini."""

from typing import Any

from backend.models.conflict import ConflictResponse
from backend.models.decision import MemoryDecisionResponse
from backend.models.query import StructuredQuery
from backend.models.reasoning import DependencyImpactItem
from backend.models.retrieval import AssembledEvidenceContext, RetrievedMemoryItem
from backend.models.source import SourceResponse


class ContextAssemblyService:
    """Packages only relevant, deduplicated, sanitized evidence items for grounded answering."""

    def __init__(self, max_context_memories: int = 12) -> None:
        self._max_memories = max(1, min(50, max_context_memories))

    @staticmethod
    def _serialize_memory(item: RetrievedMemoryItem) -> dict[str, Any]:
        return {
            "memory_id": item.memory_id,
            "entity": item.entity,
            "property": item.property,
            "value": item.value,
            "previous_value": item.previous_value,
            "status": item.status,
            "context": item.context,
            "valid_from": item.valid_from,
            "valid_until": item.valid_until,
            "temporal_precision": item.temporal_precision,
            "assertion_type": item.assertion_type,
            "recorded_at": item.recorded_at,
            "source_id": item.source_id,
            "source_name": item.source_name,
            "source_type": item.source_type,
            "source_verified": item.source_verified,
            "confidence_score": item.confidence_score,
            "ranking_score": item.ranking_score,
            "raw_text": item.raw_text[:400],
        }

    def assemble(
        self,
        *,
        query_id: str,
        structured_query: StructuredQuery,
        selected_memories: list[RetrievedMemoryItem],
        conflicting_memories: list[RetrievedMemoryItem],
        scheduled_memories: list[RetrievedMemoryItem],
        source_lookup: dict[str, SourceResponse],
        conflicts: list[ConflictResponse],
        decisions: list[MemoryDecisionResponse],
        dependency_paths: list[DependencyImpactItem],
        available_contexts: list[str],
        clarification_needed: bool,
        clarification_prompt: str | None,
        unresolved_conflict: bool,
        warnings: list[str],
    ) -> AssembledEvidenceContext:
        """Build a compact, non-redundant AssembledEvidenceContext capped by MAX_CONTEXT_MEMORIES."""
        budget = self._max_memories
        sel_capped = selected_memories[:budget]
        rem = max(2, budget - len(sel_capped))
        conf_capped = conflicting_memories[:rem]
        sched_capped = scheduled_memories[:4]

        permitted_ids = list(
            dict.fromkeys(
                [m.memory_id for m in sel_capped]
                + [m.memory_id for m in conf_capped]
                + [m.memory_id for m in sched_capped]
            )
        )

        # Collect distinct referenced sources cleanly
        used_source_ids = list(
            dict.fromkeys(
                m.source_id
                for m in (sel_capped + conf_capped + sched_capped)
                if m.source_id
            )
        )
        supporting_sources: list[dict[str, Any]] = []
        for sid in used_source_ids:
            src = source_lookup.get(sid)
            if src is not None:
                supporting_sources.append(
                    {
                        "source_id": src.source_id,
                        "source_name": src.source_name,
                        "source_type": src.source_type,
                        "verified": src.verified,
                        "reliability_score": src.reliability_score,
                    }
                )
            else:
                mem_match = next(
                    (m for m in sel_capped + conf_capped if m.source_id == sid), None
                )
                supporting_sources.append(
                    {
                        "source_id": sid,
                        "source_name": mem_match.source_name if mem_match else sid,
                        "source_type": mem_match.source_type if mem_match else "unknown",
                        "verified": bool(mem_match.source_verified) if mem_match else False,
                    }
                )

        relevant_conflicts = [
            {
                "conflict_id": cf.conflict_id,
                "conflict_type": cf.conflict_type,
                "status": cf.status.value,
                "existing_memory_id": cf.existing_memory_id,
                "incoming_memory_id": cf.incoming_memory_id,
                "description": cf.description,
                "resolution": cf.resolution,
            }
            for cf in conflicts[:6]
        ]

        decision_explanations = [
            {
                "decision_id": dec.decision_id,
                "recommended_action": dec.recommended_action.value,
                "selected_action": dec.selected_action.value if dec.selected_action else None,
                "conflict_type": dec.conflict_type.value,
                "confidence_score": dec.confidence.confidence_score,
                "strength_band": dec.confidence.strength_band,
                "matched_memory_ids": dec.matched_memory_ids,
                "resulting_memory_ids": dec.resulting_memory_ids,
                "reason_codes": dec.reason_codes[:8],
                "explanation": dec.explanation,
            }
            for dec in decisions[:5]
        ]

        temporal_information = [
            {
                "memory_id": m.memory_id,
                "value": m.value,
                "status": m.status,
                "valid_from": m.valid_from,
                "valid_until": m.valid_until,
                "temporal_precision": m.temporal_precision,
                "recorded_at": m.recorded_at,
            }
            for m in (sel_capped + sched_capped)
        ]

        dep_dicts = [d.model_dump() for d in dependency_paths[:10]]

        has_any_evidence = bool(
            sel_capped
            or conf_capped
            or sched_capped
            or dep_dicts
            or decision_explanations
            or relevant_conflicts
        )

        return AssembledEvidenceContext(
            query_id=query_id,
            user_query=structured_query.original_question,
            query_intent=structured_query.query_intent.value,
            selected_memories=[self._serialize_memory(m) for m in sel_capped],
            conflicting_memories=[self._serialize_memory(m) for m in conf_capped],
            scheduled_memories=[self._serialize_memory(m) for m in sched_capped],
            supporting_sources=supporting_sources,
            relevant_conflicts=relevant_conflicts,
            temporal_information=temporal_information,
            dependency_paths=dep_dicts,
            decision_explanations=decision_explanations,
            available_contexts=available_contexts,
            retrieval_warnings=list(dict.fromkeys(warnings)),
            clarification_needed=clarification_needed,
            clarification_prompt=clarification_prompt,
            insufficient_evidence=not has_any_evidence,
            unresolved_conflict=unresolved_conflict,
            permitted_memory_ids=permitted_ids,
        )
