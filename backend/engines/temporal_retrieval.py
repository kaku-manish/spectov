"""Phase 5 temporal validity filtering and point-in-time evaluation for memory retrieval."""

from datetime import datetime, timezone
from typing import Any

from backend.engines.temporal_extraction import TemporalExtractionEngine
from backend.engines.temporal_reasoning import _date_upper_bound
from backend.models.memory import MemoryRecordResponse, MemoryStatus, parse_temporal_instant
from backend.models.query import QueryIntent, StructuredQuery


def _is_corrected_false_claim(memory: MemoryRecordResponse) -> bool:
    """Identify records superseded/archived specifically because they were erroneous factual corrections."""
    meta = memory.metadata or {}
    if memory.status == MemoryStatus.ARCHIVED:
        return True
    if meta.get("corrected_by") or meta.get("replaced_by"):
        return True
    if str(meta.get("decision_action") or "").upper() == "REPLACE" and memory.status != MemoryStatus.CURRENT:
        return True
    return False


class TemporalRetrievalFilter:
    """Evaluates retrieved memories against requested temporal scope using [valid_from, valid_until) semantics."""

    def __init__(self, temporal_extractor: TemporalExtractionEngine | None = None) -> None:
        self._temp_ext = temporal_extractor or TemporalExtractionEngine()

    def evaluate_candidate(
        self,
        memory: MemoryRecordResponse,
        structured_query: StructuredQuery,
        *,
        reference_now: str | None = None,
    ) -> tuple[str, float, list[str]]:
        """
        Evaluate temporal eligibility of a memory for structured_query.

        Returns (bucket, temporal_score [0..1], reason_codes):
          bucket in {"eligible", "scheduled_future", "excluded"}
        """
        ref_dt = self._temp_ext.resolve_reference_now(effective_date=reference_now).astimezone(timezone.utc)
        t_scope = structured_query.temporal_scope
        intent = structured_query.query_intent
        reasons: list[str] = []

        # Future scheduled assertions must NEVER be represented as already completed active facts.
        start_dt = parse_temporal_instant(memory.valid_from)
        end_dt = parse_temporal_instant(memory.valid_until)
        is_future = memory.status == MemoryStatus.SCHEDULED or (
            start_dt is not None and start_dt > ref_dt and t_scope.type in {"current", "unspecified"}
        )

        if _is_corrected_false_claim(memory) and intent not in {QueryIntent.DECISION_EXPLANATION, QueryIntent.CONFLICT_INSPECTION}:
            reasons.append("EXCLUDED_CORRECTED_OR_ARCHIVED_FALSE_CLAIM")
            return ("excluded", 0.0, reasons)

        # Future queries ("when will it migrate?", scheduled lookaheads)
        if t_scope.type == "future":
            if is_future:
                reasons.append("FUTURE_SCHEDULED_MATCH")
                return ("eligible", 1.0, reasons)
            if memory.status == MemoryStatus.CURRENT:
                reasons.append("CURRENT_BASELINE_FOR_FUTURE_COMPARISON")
                return ("eligible", 0.7, reasons)
            reasons.append("EXCLUDED_NON_FUTURE_HISTORICAL")
            return ("excluded", 0.0, reasons)

        # Current queries
        if t_scope.type in {"current", "unspecified"} and not structured_query.include_historical:
            if is_future:
                reasons.append("SCHEDULED_FUTURE_NOT_ACTIVE")
                return ("scheduled_future", 0.4, reasons)
            if memory.status == MemoryStatus.HISTORICAL:
                reasons.append("EXCLUDED_HISTORICAL_FOR_CURRENT_QUERY")
                return ("excluded", 0.0, reasons)
            if end_dt is not None and end_dt <= ref_dt:
                reasons.append("EXCLUDED_EXPIRED_VALID_UNTIL")
                return ("excluded", 0.0, reasons)
            if memory.valid_from is None and (memory.temporal_precision or "none") == "unknown":
                reasons.append("UNKNOWN_TEMPORAL_BOUNDARY")
                return ("eligible", 0.65, reasons)
            reasons.append("VALID_CURRENT_WINDOW")
            return ("eligible", 1.0, reasons)

        # Point-in-time historical queries ("February 2026" or "June 1, 2026")
        if t_scope.type == "historical_point" and t_scope.as_of:
            if is_future:
                reasons.append("EXCLUDED_FUTURE_SCHEDULED_FOR_PAST_QUERY")
                return ("excluded", 0.0, reasons)
            if _is_corrected_false_claim(memory):
                reasons.append("EXCLUDED_CORRECTED_FALSE_ASSERTION")
                return ("excluded", 0.0, reasons)

            req_start = parse_temporal_instant(t_scope.as_of)
            req_end = (
                _date_upper_bound(t_scope.as_of)
                if t_scope.temporal_precision in {"month", "year"}
                else req_start
            )

            # [valid_from, valid_until) vs requested point or month/year span
            if end_dt is not None and req_start is not None and end_dt <= req_start:
                reasons.append("EXCLUDED_ENDED_BEFORE_AS_OF")
                return ("excluded", 0.0, reasons)

            if start_dt is not None and req_end is not None:
                if t_scope.temporal_precision in {"month", "year"}:
                    if start_dt >= req_end:
                        reasons.append("EXCLUDED_STARTED_AFTER_AS_OF_WINDOW")
                        return ("excluded", 0.0, reasons)
                else:
                    if start_dt > req_start:  # type: ignore[operator]
                        reasons.append("EXCLUDED_STARTED_AFTER_AS_OF")
                        return ("excluded", 0.0, reasons)

            if start_dt is None and end_dt is None:
                reasons.append("HISTORICAL_UNKNOWN_BOUNDS_CAUTION")
                return ("eligible", 0.55, reasons)

            reasons.append("VALID_AT_REQUESTED_DATE")
            return ("eligible", 1.0, reasons)

        # Temporal range queries ("during 2026")
        if t_scope.type == "temporal_range" and t_scope.range_start and t_scope.range_end:
            r_start = parse_temporal_instant(t_scope.range_start)
            r_end = parse_temporal_instant(t_scope.range_end)
            if start_dt is not None and r_end is not None and start_dt >= r_end:
                reasons.append("EXCLUDED_AFTER_REQUESTED_RANGE")
                return ("excluded", 0.0, reasons)
            if end_dt is not None and r_start is not None and end_dt <= r_start:
                reasons.append("EXCLUDED_BEFORE_REQUESTED_RANGE")
                return ("excluded", 0.0, reasons)
            reasons.append("OVERLAPS_REQUESTED_RANGE")
            return ("eligible", 1.0, reasons)

        # History / Timeline / Decision / Summary / Comparison queries
        if is_future:
            reasons.append("SCHEDULED_FUTURE_EVENT")
            return ("scheduled_future", 0.5, reasons)
        if t_scope.type == "history" and memory.status == MemoryStatus.HISTORICAL:
            reasons.append("HISTORICAL_PREDECESSOR_MATCH")
            return ("eligible", 1.0, reasons)
        if (memory.temporal_precision or "none") == "unknown" or (start_dt is None and end_dt is None):
            reasons.append("UNKNOWN_TEMPORAL_BOUNDARY")
        reasons.append("ELIGIBLE_IN_TIMELINE_SCOPE")
        return ("eligible", 0.9 if memory.valid_from else 0.75, reasons)
