"""Phase 4 temporal validity interval reasoning engine (inclusive start, exclusive end)."""

from datetime import datetime, timezone
import re
from zoneinfo import ZoneInfo

from backend.models.memory import MemoryRecordResponse, parse_temporal_instant
from backend.models.reasoning import TemporalReasoningResult, TemporalRelation

_BEFORE_EXPLICIT_RE = re.compile(r"\bbefore\b", re.IGNORECASE)
_CORRECTION_HINT_RE = re.compile(
    r"\b(?:correction|corrected|actually\s+was|previously\s+misrecorded|typo|erroneous|fixed\s+record)\b",
    re.IGNORECASE,
)
_MIGRATION_HINT_RE = re.compile(
    r"\b(?:migrat(?:ed|e|ion)|upgrad(?:ed|e)|switched|transition(?:ed)?|moved\s+from|rolled\s+out)\b",
    re.IGNORECASE,
)


def _date_upper_bound(raw_value: str | None) -> datetime | None:
    """Resolve upper boundary of a partial date ('2025' -> 2026-01-01, '2026-03' -> 2026-04-01)."""
    if not raw_value:
        return None
    text = raw_value.strip()
    dt = parse_temporal_instant(text)
    if dt is None:
        return None
    if len(text) == 4 and text.isdigit():
        return datetime(dt.year + 1, 1, 1, tzinfo=timezone.utc)
    if len(text) == 7 and text[4] == "-":
        if dt.month == 12:
            return datetime(dt.year + 1, 1, 1, tzinfo=timezone.utc)
        return datetime(dt.year, dt.month + 1, 1, tzinfo=timezone.utc)
    return dt


def intervals_overlap(
    start_a: str | None,
    end_a: str | None,
    start_b: str | None,
    end_b: str | None,
) -> bool:
    """Evaluate [start, end) half-open overlap; unknown bounds are treated conservatively as open."""
    s_a = parse_temporal_instant(start_a) if start_a else None
    e_a = parse_temporal_instant(end_a) if end_a else None
    s_b = parse_temporal_instant(start_b) if start_b else None
    e_b = parse_temporal_instant(end_b) if end_b else None

    if s_a is not None and e_b is not None and s_a >= e_b:
        return False
    if s_b is not None and e_a is not None and s_b >= e_a:
        return False
    return True


class TemporalReasoningEngine:
    """Reasons over validity intervals, migrations, scheduled changes, backfills, and corrections."""

    def __init__(self, default_timezone: str = "Asia/Kolkata") -> None:
        self._default_timezone = default_timezone

    def compute_temporal_quality(
        self,
        *,
        valid_from: str | None,
        valid_until: str | None,
        temporal_precision: str = "none",
        temporal_expression: str | None = None,
        assertion_type: str = "affirmed",
    ) -> tuple[float, list[str]]:
        """Score temporal evidence specificity without penalizing historical records for age."""
        missing: list[str] = []
        prec = (temporal_precision or "none").lower()

        if prec == "unknown":
            missing.append("ambiguous_temporal_precision")
            return (0.35, missing)
        if valid_from and valid_until:
            return (1.0, [])
        if prec == "day" and valid_from:
            return (0.95, [])
        if prec in {"month", "relative"} and valid_from:
            missing.append("partial_date_precision")
            return (0.78, missing)
        if prec == "year" and valid_from:
            missing.append("year_only_date_precision")
            return (0.65, missing)
        if valid_until and not valid_from:
            missing.append("missing_valid_from")
            return (0.60, missing)
        if assertion_type == "scheduled" and not valid_from:
            missing.append("missing_scheduled_effective_date")
            return (0.30, missing)

        missing.append("missing_valid_from")
        # Present-tense observation without explicit effective date has moderate specificity.
        if temporal_expression:
            return (0.60, missing)
        return (0.55, missing)

    def evaluate(
        self,
        *,
        incoming_valid_from: str | None,
        incoming_valid_until: str | None,
        incoming_precision: str = "none",
        incoming_expression: str | None = None,
        incoming_raw_text: str | None = None,
        incoming_previous_value: str | None = None,
        assertion_type: str = "affirmed",
        event_type: str | None = None,
        existing_memory: MemoryRecordResponse | None = None,
        reference_now: datetime | str | None = None,
    ) -> TemporalReasoningResult:
        """Determine temporal relationship between incoming claim and an existing candidate memory."""
        tz = ZoneInfo(self._default_timezone)
        if isinstance(reference_now, str) and reference_now.strip():
            ref_dt = parse_temporal_instant(reference_now) or datetime.now(tz)
        elif isinstance(reference_now, datetime):
            ref_dt = (
                reference_now.replace(tzinfo=timezone.utc)
                if reference_now.tzinfo is None
                else reference_now.astimezone(timezone.utc)
            )
        else:
            ref_dt = datetime.now(tz).astimezone(timezone.utc)

        raw = incoming_raw_text or ""
        prec = (incoming_precision or "none").lower()

        # Parse incoming interval endpoints safely
        try:
            in_start = parse_temporal_instant(incoming_valid_from)
            in_end = parse_temporal_instant(incoming_valid_until)
        except ValueError as exc:
            return TemporalReasoningResult(
                relation=TemporalRelation.AMBIGUOUS_TEMPORAL,
                incoming_valid_from=incoming_valid_from,
                incoming_valid_until=incoming_valid_until,
                temporal_precision=prec,
                has_ambiguous_date=True,
                proposed_new_status="rejected",
                reason_codes=["INVALID_TEMPORAL_FORMAT"],
                explanation=f"Invalid temporal value encountered: {exc}",
            )

        if in_start is not None and in_end is not None and in_end <= in_start:
            return TemporalReasoningResult(
                relation=TemporalRelation.AMBIGUOUS_TEMPORAL,
                incoming_valid_from=incoming_valid_from,
                incoming_valid_until=incoming_valid_until,
                temporal_precision=prec,
                has_ambiguous_date=True,
                proposed_new_status="rejected",
                reason_codes=["INVALID_VALIDITY_RANGE"],
                explanation="valid_until must be strictly after valid_from under [valid_from, valid_until) semantics.",
            )

        # Handle explicit historical "before DATE" phrasing (even if valid_from is unknown)
        has_before_boundary = bool(_BEFORE_EXPLICIT_RE.search(raw)) or (
            incoming_valid_until is not None and incoming_valid_from is None
        )
        if has_before_boundary:
            resolved_until = incoming_valid_until or incoming_valid_from
            ex_start = (
                parse_temporal_instant(existing_memory.valid_from)
                if existing_memory and existing_memory.valid_from
                else None
            )
            in_until_dt = parse_temporal_instant(resolved_until)
            if existing_memory is not None and ex_start is not None and in_until_dt is not None and in_until_dt <= ex_start:
                return TemporalReasoningResult(
                    relation=TemporalRelation.HISTORICAL_BACKFILL,
                    incoming_valid_from=None if resolved_until == incoming_valid_from and _BEFORE_EXPLICIT_RE.search(raw) else incoming_valid_from,
                    incoming_valid_until=resolved_until,
                    existing_valid_from=existing_memory.valid_from,
                    existing_valid_until=existing_memory.valid_until,
                    temporal_precision=prec,
                    is_historical_backfill=True,
                    proposed_new_status="historical",
                    reason_codes=["HISTORICAL_PRIOR_BOUNDARY", "PRESERVE_CURRENT_MEMORY"],
                    explanation=(
                        f"Incoming claim covers an earlier period ending on {resolved_until}, strictly before "
                        f"existing {existing_memory.memory_id} ({existing_memory.valid_from}); store historically without replacing current state."
                    ),
                )
            return TemporalReasoningResult(
                relation=TemporalRelation.HISTORICAL_BACKFILL,
                incoming_valid_from=None if _BEFORE_EXPLICIT_RE.search(raw) else incoming_valid_from,
                incoming_valid_until=resolved_until,
                existing_valid_from=existing_memory.valid_from if existing_memory else None,
                existing_valid_until=existing_memory.valid_until if existing_memory else None,
                temporal_precision=prec,
                is_historical_backfill=True,
                has_ambiguous_date=incoming_precision == "unknown",
                proposed_new_status="historical",
                reason_codes=["PAST_BOUNDED_HISTORICAL_CLAIM"],
                explanation="Incoming statement describes an ended historical state rather than the active current state.",
            )

        # Future scheduled assertions must NEVER overwrite currently active records prematurely.
        is_future = assertion_type == "scheduled" or (
            in_start is not None and in_start.date() > ref_dt.date()
        )
        if is_future:
            return TemporalReasoningResult(
                relation=TemporalRelation.FUTURE_SCHEDULED,
                incoming_valid_from=incoming_valid_from,
                incoming_valid_until=incoming_valid_until,
                existing_valid_from=existing_memory.valid_from if existing_memory else None,
                existing_valid_until=existing_memory.valid_until if existing_memory else None,
                temporal_precision=prec,
                is_future_scheduled=True,
                has_ambiguous_date=incoming_valid_from is None,
                proposed_new_status="scheduled" if incoming_valid_from else "pending_review",
                reason_codes=["FUTURE_EFFECTIVE_DATE", "DO_NOT_PROMOTE_PREMATURELY"],
                explanation=(
                    f"Effective date {incoming_valid_from or '(unspecified)'} lies in the future relative to "
                    f"{ref_dt.date().isoformat()}; schedule without replacing the currently active memory."
                ),
            )

        if prec == "unknown":
            return TemporalReasoningResult(
                relation=TemporalRelation.AMBIGUOUS_TEMPORAL,
                incoming_valid_from=incoming_valid_from,
                incoming_valid_until=incoming_valid_until,
                existing_valid_from=existing_memory.valid_from if existing_memory else None,
                existing_valid_until=existing_memory.valid_until if existing_memory else None,
                temporal_precision=prec,
                has_ambiguous_date=True,
                proposed_new_status="pending_review",
                reason_codes=["AMBIGUOUS_TEMPORAL_EXPRESSION"],
                explanation=(
                    f"Temporal phrase '{incoming_expression or raw}' lacks a concrete date; preserve uncertainty and flag for review."
                ),
            )

        if existing_memory is None:
            return TemporalReasoningResult(
                relation=TemporalRelation.NO_EXISTING_RECORD,
                incoming_valid_from=incoming_valid_from,
                incoming_valid_until=incoming_valid_until,
                temporal_precision=prec,
                has_ambiguous_date=incoming_valid_from is None and bool(incoming_expression),
                proposed_new_status="pending_review",
                reason_codes=["NO_EXISTING_TEMPORAL_BASELINE"],
                explanation="No existing comparable temporal interval found.",
            )

        ex_start = parse_temporal_instant(existing_memory.valid_from)
        ex_end = parse_temporal_instant(existing_memory.valid_until)
        overlaps = intervals_overlap(
            incoming_valid_from,
            incoming_valid_until,
            existing_memory.valid_from,
            existing_memory.valid_until,
        )

        # Out-of-order historical record arriving after a newer current memory
        if in_start is not None and ex_start is not None and in_start < ex_start:
            in_end_effective = in_end or _date_upper_bound(incoming_valid_until)
            if (in_end_effective is not None and in_end_effective <= ex_start) or (
                existing_memory.status.value == "current" and not _CORRECTION_HINT_RE.search(raw)
            ):
                return TemporalReasoningResult(
                    relation=TemporalRelation.HISTORICAL_BACKFILL,
                    incoming_valid_from=incoming_valid_from,
                    incoming_valid_until=incoming_valid_until or existing_memory.valid_from,
                    existing_valid_from=existing_memory.valid_from,
                    existing_valid_until=existing_memory.valid_until,
                    temporal_precision=prec,
                    is_historical_backfill=True,
                    intervals_overlap=overlaps,
                    proposed_new_status="historical",
                    reason_codes=["OUT_OF_ORDER_HISTORICAL_FACT", "PRESERVE_NEWER_CURRENT_STATE"],
                    explanation=(
                        f"Incoming event start {incoming_valid_from} precedes existing {existing_memory.memory_id} "
                        f"({existing_memory.valid_from}); insert as historical record without replacing newer active memory."
                    ),
                )

        # Explicit factual correction (not a valid-over-time state transition)
        is_correction = (event_type or "").lower() == "correction" or bool(
            _CORRECTION_HINT_RE.search(raw)
        )
        if is_correction:
            return TemporalReasoningResult(
                relation=TemporalRelation.FACTUAL_CORRECTION,
                incoming_valid_from=incoming_valid_from or existing_memory.valid_from,
                incoming_valid_until=incoming_valid_until,
                existing_valid_from=existing_memory.valid_from,
                existing_valid_until=existing_memory.valid_until,
                temporal_precision=prec,
                intervals_overlap=overlaps,
                proposed_new_status="current",
                reason_codes=["EXPLICIT_FACTUAL_CORRECTION"],
                explanation=(
                    f"Statement indicates a factual correction of existing memory {existing_memory.memory_id} "
                    "rather than a legitimate change over time."
                ),
            )

        is_migration_signal = (
            (event_type or "").lower() == "migration"
            or incoming_previous_value is not None
            or bool(_MIGRATION_HINT_RE.search(raw))
        )

        # Explicit migration with effective start date after existing memory's valid_from
        if is_migration_signal:
            if in_start is not None and (ex_start is None or in_start > ex_start):
                return TemporalReasoningResult(
                    relation=TemporalRelation.EXPLICIT_MIGRATION,
                    incoming_valid_from=incoming_valid_from,
                    incoming_valid_until=incoming_valid_until,
                    existing_valid_from=existing_memory.valid_from,
                    existing_valid_until=existing_memory.valid_until,
                    temporal_precision=prec,
                    intervals_overlap=overlaps,
                    proposed_close_valid_until=incoming_valid_from,
                    proposed_new_status="current",
                    reason_codes=["EXPLICIT_MIGRATION_EVENT", "VALID_TEMPORAL_PROGRESSION"],
                    explanation=(
                        f"Verified/explicit transition from {existing_memory.valid_from or 'prior state'} "
                        f"effective {incoming_valid_from}; closes existing memory at {incoming_valid_from} under [start, end) semantics."
                    ),
                )
            return TemporalReasoningResult(
                relation=TemporalRelation.AMBIGUOUS_TEMPORAL,
                incoming_valid_from=incoming_valid_from,
                incoming_valid_until=incoming_valid_until,
                existing_valid_from=existing_memory.valid_from,
                existing_valid_until=existing_memory.valid_until,
                temporal_precision=prec,
                has_ambiguous_date=incoming_valid_from is None,
                intervals_overlap=overlaps,
                proposed_new_status="pending_review",
                reason_codes=["MIGRATION_MISSING_OR_NON_ADVANCING_DATE"],
                explanation=(
                    f"Migration phrasing detected, but effective date {incoming_valid_from or '(missing)'} "
                    f"does not strictly advance existing valid_from ({existing_memory.valid_from})."
                ),
            )

        if in_start is not None and ex_start is not None and in_start > ex_start and (existing_memory.valid_until is None or not overlaps):
            return TemporalReasoningResult(
                relation=TemporalRelation.TEMPORAL_PROGRESSION,
                incoming_valid_from=incoming_valid_from,
                incoming_valid_until=incoming_valid_until,
                existing_valid_from=existing_memory.valid_from,
                existing_valid_until=existing_memory.valid_until,
                temporal_precision=prec,
                intervals_overlap=overlaps,
                proposed_close_valid_until=incoming_valid_from if overlaps else None,
                proposed_new_status="current",
                reason_codes=["LATER_EVENT_DATE"] if overlaps else ["NON_OVERLAPPING_TEMPORAL_INTERVAL", "LATER_EVENT_DATE"],
                explanation=(
                    f"Incoming effective date {incoming_valid_from} succeeds existing record "
                    f"({existing_memory.valid_from} -> {existing_memory.valid_until or 'open'})."
                ),
            )

        if overlaps:
            return TemporalReasoningResult(
                relation=TemporalRelation.OVERLAPPING_VALIDITY,
                incoming_valid_from=incoming_valid_from,
                incoming_valid_until=incoming_valid_until,
                existing_valid_from=existing_memory.valid_from,
                existing_valid_until=existing_memory.valid_until,
                temporal_precision=prec,
                intervals_overlap=True,
                proposed_new_status="pending_review",
                reason_codes=["OVERLAPPING_VALIDITY_INTERVAL"],
                explanation=(
                    f"Incoming validity window [{incoming_valid_from or '-inf'}, {incoming_valid_until or '+inf'}) "
                    f"overlaps existing record {existing_memory.memory_id}."
                ),
            )

        return TemporalReasoningResult(
            relation=TemporalRelation.CONCURRENT_STATE,
            incoming_valid_from=incoming_valid_from,
            incoming_valid_until=incoming_valid_until,
            existing_valid_from=existing_memory.valid_from,
            existing_valid_until=existing_memory.valid_until,
            temporal_precision=prec,
            intervals_overlap=False,
            proposed_new_status="current",
            reason_codes=["NON_OVERLAPPING_TEMPORAL_INTERVAL"],
            explanation="Incoming interval does not overlap existing memory validity window.",
        )
