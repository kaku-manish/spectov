"""Phase 5 thread-safe retrieval trace storage and operational query telemetry."""

import threading
from typing import Any

from backend.models.retrieval import RetrievalTrace
from backend.utils.status_helpers import utc_now_iso


class RetrievalTraceService:
    """Stores recent RetrievalTrace objects (non-secret) and real operational query counts."""

    def __init__(self, max_traces: int = 200) -> None:
        self._lock = threading.Lock()
        self._max_traces = max(20, max_traces)
        self._traces: dict[str, RetrievalTrace] = {}
        self._order: list[str] = []
        self._stats: dict[str, Any] = {
            "total_questions_asked": 0,
            "successfully_answered": 0,
            "insufficient_evidence_responses": 0,
            "conflict_aware_responses": 0,
            "historical_retrieval_requests": 0,
            "context_specific_requests": 0,
            "total_retrieval_latency_ms": 0.0,
            "total_generation_latency_ms": 0.0,
            "recent_questions": [],
        }

    def record_trace(self, query_id: str, trace: RetrievalTrace) -> RetrievalTrace:
        """Persist a query trace for GET /api/query/{query_id}/trace inspection."""
        stored = trace.model_copy(update={"query_id": query_id})
        with self._lock:
            self._traces[query_id] = stored
            if query_id in self._order:
                self._order.remove(query_id)
            self._order.append(query_id)
            while len(self._order) > self._max_traces:
                evict = self._order.pop(0)
                self._traces.pop(evict, None)
        return stored

    def get_trace(self, query_id: str) -> RetrievalTrace | None:
        with self._lock:
            return self._traces.get(query_id)

    def record_query_outcome(
        self,
        *,
        query_id: str,
        question: str,
        intent: str,
        has_context: bool,
        insufficient_evidence: bool,
        has_conflict_awareness: bool,
        retrieval_latency_ms: float,
        generation_latency_ms: float,
    ) -> None:
        """Record actual runtime operational stats (never fabricated accuracy metrics)."""
        with self._lock:
            self._stats["total_questions_asked"] += 1
            if insufficient_evidence:
                self._stats["insufficient_evidence_responses"] += 1
            else:
                self._stats["successfully_answered"] += 1
            if has_conflict_awareness:
                self._stats["conflict_aware_responses"] += 1
            if intent in {"historical_fact", "temporal_range", "memory_history"}:
                self._stats["historical_retrieval_requests"] += 1
            if intent == "context_specific" or has_context:
                self._stats["context_specific_requests"] += 1
            self._stats["total_retrieval_latency_ms"] += float(retrieval_latency_ms)
            self._stats["total_generation_latency_ms"] += float(generation_latency_ms)
            self._stats["recent_questions"].insert(
                0,
                {
                    "query_id": query_id,
                    "question": question[:160],
                    "intent": intent,
                    "insufficient_evidence": insufficient_evidence,
                    "retrieval_latency_ms": round(float(retrieval_latency_ms), 2),
                    "generation_latency_ms": round(float(generation_latency_ms), 2),
                    "timestamp": utc_now_iso(),
                },
            )
            self._stats["recent_questions"] = self._stats["recent_questions"][:10]

    def get_query_metrics(self) -> dict[str, Any]:
        """Return actual recorded Ask MemoryMesh operational query statistics."""
        with self._lock:
            total = self._stats["total_questions_asked"]
            avg_ret = (
                round(self._stats["total_retrieval_latency_ms"] / total, 2)
                if total > 0
                else 0.0
            )
            avg_gen = (
                round(self._stats["total_generation_latency_ms"] / total, 2)
                if total > 0
                else 0.0
            )
            return {
                "total_questions_asked": total,
                "successfully_answered": self._stats["successfully_answered"],
                "insufficient_evidence_responses": self._stats["insufficient_evidence_responses"],
                "conflict_aware_responses": self._stats["conflict_aware_responses"],
                "historical_retrieval_requests": self._stats["historical_retrieval_requests"],
                "context_specific_requests": self._stats["context_specific_requests"],
                "avg_retrieval_latency_ms": avg_ret,
                "avg_generation_latency_ms": avg_gen,
                "recent_questions": list(self._stats["recent_questions"]),
            }
