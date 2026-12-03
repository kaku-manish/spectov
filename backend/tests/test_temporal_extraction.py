"""Automated tests for explicit, partial, relative, and vague temporal extraction."""

from datetime import datetime, timezone

from backend.engines.temporal_extraction import TemporalExtractionEngine
from backend.models.extraction import TemporalPrecision


def test_explicit_and_partial_date_precision_preserved() -> None:
    engine = TemporalExtractionEngine(default_timezone="Asia/Kolkata")

    res_day = engine.normalize_extracted_temporal(
        valid_from="2026-06-01",
        valid_until=None,
        event_time=None,
        temporal_expression="June 1, 2026",
        temporal_precision=TemporalPrecision.DAY,
        raw_text="Server A migrated on June 1, 2026.",
    )
    assert res_day.valid_from == "2026-06-01"
    assert res_day.temporal_precision == TemporalPrecision.DAY

    # Even if an LLM padded "October 2026" to "2026-10-01", precision guard restores "2026-10".
    res_month = engine.normalize_extracted_temporal(
        valid_from="2026-10-01",
        valid_until=None,
        event_time=None,
        temporal_expression="October 2026",
        temporal_precision=TemporalPrecision.MONTH,
        raw_text="Alice joined Google in October 2026.",
    )
    assert res_month.valid_from == "2026-10"
    assert res_month.temporal_precision == TemporalPrecision.MONTH

    res_year = engine.normalize_extracted_temporal(
        valid_from="2026-01-01",
        valid_until=None,
        event_time=None,
        temporal_expression="2026",
        temporal_precision=TemporalPrecision.YEAR,
        raw_text="Launched in 2026.",
    )
    assert res_year.valid_from == "2026"
    assert res_year.temporal_precision == TemporalPrecision.YEAR


def test_relative_and_vague_temporal_handling() -> None:
    engine = TemporalExtractionEngine(default_timezone="Asia/Kolkata")
    # 2026-11-26T18:00:00Z -> 2026-11-26 23:30 IST
    fixed_now = datetime(2026, 11, 26, 18, 0, tzinfo=timezone.utc)

    res_yesterday = engine.normalize_extracted_temporal(
        valid_from=None,
        valid_until=None,
        event_time=None,
        temporal_expression="yesterday",
        temporal_precision=TemporalPrecision.RELATIVE,
        raw_text="Server A was updated yesterday.",
        now_utc=fixed_now,
    )
    assert res_yesterday.valid_from == "2026-11-25"
    assert res_yesterday.temporal_expression == "yesterday"
    assert res_yesterday.temporal_precision == TemporalPrecision.DAY

    res_vague = engine.normalize_extracted_temporal(
        valid_from=None,
        valid_until=None,
        event_time=None,
        temporal_expression="recently",
        temporal_precision=TemporalPrecision.UNKNOWN,
        raw_text="The server was upgraded recently.",
        now_utc=fixed_now,
    )
    assert res_vague.valid_from is None
    assert res_vague.temporal_precision == TemporalPrecision.UNKNOWN
    assert res_vague.missing_valid_from is True
