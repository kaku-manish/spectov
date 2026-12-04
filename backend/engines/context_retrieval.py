"""Phase 5 context-aware retrieval filtering and multi-context disambiguation."""

from typing import Any

from backend.engines.context_reasoning import ContextReasoningEngine
from backend.models.memory import MemoryRecordResponse
from backend.models.query import StructuredQuery
from backend.models.reasoning import ContextCompatibility


class ContextRetrievalFilter:
    """Filters and scores candidates by context compatibility without assuming unspecified defaults."""

    def __init__(self, context_reasoning: ContextReasoningEngine | None = None) -> None:
        self._ctx_reasoning = context_reasoning or ContextReasoningEngine()

    def evaluate_candidate(
        self,
        memory: MemoryRecordResponse,
        structured_query: StructuredQuery,
    ) -> tuple[bool, float, list[str]]:
        """Return (is_eligible, context_match_score [0..1], reason_codes)."""
        query_ctx = self._ctx_engine_normalize(structured_query.context)
        mem_ctx = self._ctx_engine_normalize(memory.context)

        # If the user did not constrain context, all valid contexts remain eligible for disambiguation
        if not query_ctx:
            return (True, 1.0 if not mem_ctx else 0.85, ["UNSPECIFIED_QUERY_CONTEXT"])

        # If query specifies context (e.g. production) while stored memory has {} global scope,
        # keep it only as low-specificity fallback (0.45), never equal to context-scoped matches.
        if not mem_ctx:
            return (True, 0.45, ["GLOBAL_MEMORY_UNSPECIFIED_CONTEXT"])

        res = self._ctx_reasoning.evaluate(query_ctx, mem_ctx)
        if res.compatibility == ContextCompatibility.EXACT_MATCH:
            return (True, 1.0, ["EXACT_CONTEXT_MATCH"])
        if res.compatibility == ContextCompatibility.COMPATIBLE_CONTEXT:
            return (True, 0.85, ["COMPATIBLE_CONTEXT_MATCH"])
        if res.compatibility == ContextCompatibility.PARTIAL_CONTEXT:
            return (True, 0.75, ["PARTIAL_CONTEXT_MATCH"])
        if res.compatibility == ContextCompatibility.UNKNOWN_CONTEXT:
            return (True, 0.45, ["GLOBAL_MEMORY_UNSPECIFIED_CONTEXT"])
        # DIFFERENT_CONTEXT -> strictly exclude incompatible contexts (e.g. production vs development)
        return (False, 0.0, ["EXCLUDED_DIFFERENT_CONTEXT"])

    def detect_multi_context_ambiguity(
        self,
        memories: list[MemoryRecordResponse],
        structured_query: StructuredQuery,
    ) -> tuple[bool, list[str]]:
        """Detect when no context was specified and >= 2 distinct scoped contexts exist."""
        if structured_query.context:
            return (False, [])
        seen_labels: list[str] = []
        for mem in memories:
            norm = self._ctx_engine_normalize(mem.context)
            if norm:
                label = ", ".join(f"{k}={v}" for k, v in sorted(norm.items()))
                if label not in seen_labels:
                    seen_labels.append(label)
        if len(seen_labels) >= 2:
            return (True, seen_labels)
        return (False, seen_labels)

    def _ctx_engine_normalize(self, raw: dict[str, Any] | None) -> dict[str, Any]:
        return self._ctx_reasoning.normalize(raw)
