"""Temporal expression parsing and precision-preserving normalization engine."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import re
from zoneinfo import ZoneInfo

from dateutil import parser as dateutil_parser

from backend.models.extraction import TemporalPrecision

_MONTH_YEAR_RE = re.compile(
    r"^(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
    r"[\s,/-]+\d{4}$",
    re.IGNORECASE,
)
_ISO_YEAR_MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
_ISO_YEAR_RE = re.compile(r"^\d{4}$")
_ISO_FULL_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_VAGUE_TEMPORAL_PHRASES = (
    "recently",
    "previously",
    "formerly",
    "earlier",
    "in the past",
    "a while ago",
    "soon",
    "shortly",
    "sometime",
)


@dataclass(frozen=True)
class ResolvedTemporal:
    """Normalized temporal output preserving original expression and precision."""

    valid_from: str | None
    valid_until: str | None
    event_time: str | None
    temporal_expression: str | None
    temporal_precision: TemporalPrecision
    missing_valid_from: bool = False


class TemporalExtractionEngine:
    """Resolves explicit, partial, relative, and vague temporal references safely."""

    def __init__(self, default_timezone: str = "Asia/Kolkata") -> None:
        self._default_timezone = default_timezone

    def resolve_reference_now(
        self,
        *,
        effective_date: str | None = None,
        timezone_name: str | None = None,
        now_utc: datetime | None = None,
    ) -> datetime:
        """Compute reference datetime in configured user timezone."""
        tz = ZoneInfo(timezone_name or self._default_timezone)
        if effective_date and effective_date.strip():
            parsed = dateutil_parser.parse(effective_date.strip())
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=tz)
            return parsed.astimezone(tz)
        base = now_utc or datetime.now(timezone.utc)
        return base.astimezone(tz)

    def parse_expression(
        self,
        expression: str | None,
        *,
        reference_dt: datetime | None = None,
    ) -> tuple[str | None, TemporalPrecision]:
        """Parse an explicit, partial, relative, or vague temporal phrase."""
        if not expression or not expression.strip():
            return (None, TemporalPrecision.NONE)

        text = " ".join(expression.strip().split())
        lowered = text.lower()
        ref = reference_dt or self.resolve_reference_now()

        if any(
            phrase == lowered or re.search(rf"\b{re.escape(phrase)}\b", lowered)
            for phrase in _VAGUE_TEMPORAL_PHRASES
        ):
            return (None, TemporalPrecision.UNKNOWN)

        if lowered == "today":
            return (ref.date().isoformat(), TemporalPrecision.DAY)
        if lowered == "yesterday":
            return ((ref.date() - timedelta(days=1)).isoformat(), TemporalPrecision.DAY)
        if lowered == "tomorrow":
            return ((ref.date() + timedelta(days=1)).isoformat(), TemporalPrecision.DAY)
        if lowered == "last week":
            return ((ref.date() - timedelta(days=7)).isoformat(), TemporalPrecision.RELATIVE)

        if _ISO_YEAR_RE.match(text):
            return (text, TemporalPrecision.YEAR)
        if _ISO_YEAR_MONTH_RE.match(text):
            return (text, TemporalPrecision.MONTH)
        if _ISO_FULL_DATE_RE.match(text):
            return (text, TemporalPrecision.DAY)

        if _MONTH_YEAR_RE.match(text):
            parsed = dateutil_parser.parse(text, default=datetime(2000, 1, 15))
            return (f"{parsed.year:04d}-{parsed.month:02d}", TemporalPrecision.MONTH)

        try:
            # Parse full date using two distinct sentinel defaults so we detect missing day/month.
            sentinel_a = datetime(1901, 1, 1)
            sentinel_b = datetime(1902, 2, 28)
            parsed_a = dateutil_parser.parse(text, default=sentinel_a)
            parsed_b = dateutil_parser.parse(text, default=sentinel_b)
            if parsed_a.year != parsed_b.year:
                return (None, TemporalPrecision.UNKNOWN)
            if parsed_a.month != parsed_b.month:
                return (f"{parsed_a.year:04d}", TemporalPrecision.YEAR)
            if parsed_a.day != parsed_b.day:
                return (f"{parsed_a.year:04d}-{parsed_a.month:02d}", TemporalPrecision.MONTH)
            return (parsed_a.date().isoformat(), TemporalPrecision.DAY)
        except (ValueError, TypeError, OverflowError):
            return (None, TemporalPrecision.UNKNOWN)

    def normalize_extracted_temporal(
        self,
        *,
        valid_from: str | None,
        valid_until: str | None,
        event_time: str | None,
        temporal_expression: str | None,
        temporal_precision: TemporalPrecision,
        raw_text: str,
        effective_date: str | None = None,
        timezone_name: str | None = None,
        now_utc: datetime | None = None,
    ) -> ResolvedTemporal:
        """Reconcile LLM temporal output with deterministic parsing to avoid fabricated days."""
        ref = self.resolve_reference_now(
            effective_date=effective_date,
            timezone_name=timezone_name,
            now_utc=now_utc,
        )

        # Check vague phrases in temporal_expression or raw_text when no concrete date exists
        expr_text = (temporal_expression or "").strip()
        raw_lower = raw_text.lower()

        if expr_text:
            parsed_expr, parsed_prec = self.parse_expression(expr_text, reference_dt=ref)
            if parsed_prec == TemporalPrecision.UNKNOWN:
                return ResolvedTemporal(
                    valid_from=None,
                    valid_until=None,
                    event_time=None,
                    temporal_expression=expr_text,
                    temporal_precision=TemporalPrecision.UNKNOWN,
                    missing_valid_from=True,
                )
            if parsed_prec in {
                TemporalPrecision.MONTH,
                TemporalPrecision.YEAR,
                TemporalPrecision.DAY,
                TemporalPrecision.RELATIVE,
            } and parsed_expr is not None:
                # Guard against LLM fabricating "-01" when expression was month/year or relative.
                norm_until, _ = self.parse_expression(valid_until, reference_dt=ref)
                return ResolvedTemporal(
                    valid_from=parsed_expr,
                    valid_until=norm_until,
                    event_time=parsed_expr,
                    temporal_expression=expr_text,
                    temporal_precision=parsed_prec,
                    missing_valid_from=False,
                )

        if valid_from:
            norm_from, prec_from = self.parse_expression(valid_from, reference_dt=ref)
            norm_until, _ = self.parse_expression(valid_until, reference_dt=ref)
            norm_event = event_time or norm_from
            return ResolvedTemporal(
                valid_from=norm_from,
                valid_until=norm_until,
                event_time=norm_event,
                temporal_expression=expr_text or None,
                temporal_precision=prec_from if prec_from != TemporalPrecision.NONE else temporal_precision,
                missing_valid_from=norm_from is None,
            )

        # Detect relative words in raw_text if model left valid_from empty
        for rel_word in ("yesterday", "today", "last week", "tomorrow"):
            if re.search(rf"\b{re.escape(rel_word)}\b", raw_lower):
                parsed_rel, prec_rel = self.parse_expression(rel_word, reference_dt=ref)
                return ResolvedTemporal(
                    valid_from=parsed_rel,
                    valid_until=None,
                    event_time=parsed_rel,
                    temporal_expression=expr_text or rel_word,
                    temporal_precision=prec_rel,
                    missing_valid_from=False,
                )

        # Detect vague markers if model didn't populate temporal_expression
        for vague in _VAGUE_TEMPORAL_PHRASES:
            if re.search(rf"\b{re.escape(vague)}\b", raw_lower):
                return ResolvedTemporal(
                    valid_from=None,
                    valid_until=None,
                    event_time=None,
                    temporal_expression=expr_text or vague,
                    temporal_precision=TemporalPrecision.UNKNOWN,
                    missing_valid_from=True,
                )

        if effective_date and effective_date.strip():
            eff_val, eff_prec = self.parse_expression(effective_date, reference_dt=ref)
            return ResolvedTemporal(
                valid_from=eff_val,
                valid_until=None,
                event_time=eff_val,
                temporal_expression=expr_text or effective_date.strip(),
                temporal_precision=eff_prec,
                missing_valid_from=False,
            )

        return ResolvedTemporal(
            valid_from=None,
            valid_until=None,
            event_time=None,
            temporal_expression=expr_text or None,
            temporal_precision=TemporalPrecision.NONE,
            missing_valid_from=False,
        )
