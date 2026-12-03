"""Unit tests for Phase 4 TemporalReasoningEngine."""

from backend.engines.temporal_reasoning import TemporalReasoningEngine, intervals_overlap
from backend.models.memory import MemoryRecordResponse, MemoryStatus
from backend.models.reasoning import TemporalRelation


def _mem(
    valid_from: str | None = "2025-01-01",
    valid_until: str | None = None,
    status: MemoryStatus = MemoryStatus.CURRENT,
) -> MemoryRecordResponse:
    return MemoryRecordResponse(
        memory_id="MEM-1",
        entity_id="ENT-1",
        entity="Backend",
        property="database_version",
        value="PostgreSQL",
        data_type="string",
        raw_text="Backend uses PostgreSQL",
        source_id="SRC-1",
        valid_from=valid_from,
        valid_until=valid_until,
        recorded_at="2025-01-01T00:00:00+00:00",
        status=status,
    )


def test_half_open_interval_overlap_boundaries() -> None:
    # [2025-01-01, 2026-03-01) and [2026-03-01, None) touch cleanly without overlapping
    assert intervals_overlap("2025-01-01", "2026-03-01", "2026-03-01", None) is False
    assert intervals_overlap("2025-01-01", "2026-03-02", "2026-03-01", None) is True


def test_explicit_migration_and_progression() -> None:
    engine = TemporalReasoningEngine()
    existing = _mem(valid_from="2025-01-01", valid_until=None)
    res = engine.evaluate(
        incoming_valid_from="2026-03-01",
        incoming_valid_until=None,
        incoming_precision="day",
        incoming_raw_text="Backend migrated from PostgreSQL to MongoDB on 2026-03-01",
        incoming_previous_value="PostgreSQL",
        event_type="migration",
        existing_memory=existing,
        reference_now="2026-12-01",
    )
    assert res.relation == TemporalRelation.EXPLICIT_MIGRATION
    assert res.proposed_close_valid_until == "2026-03-01"
    assert res.proposed_new_status == "current"


def test_historical_backfill_preserves_current_state() -> None:
    engine = TemporalReasoningEngine()
    existing = _mem(valid_from="2025-01-01")
    res = engine.evaluate(
        incoming_valid_from=None,
        incoming_valid_until="2025-01-01",
        incoming_precision="day",
        incoming_raw_text="Before 2025-01-01, Backend used MySQL",
        existing_memory=existing,
        reference_now="2026-12-01",
    )
    assert res.relation == TemporalRelation.HISTORICAL_BACKFILL
    assert res.is_historical_backfill is True
    assert res.proposed_new_status == "historical"


def test_future_scheduled_and_invalid_intervals() -> None:
    engine = TemporalReasoningEngine()
    existing = _mem(valid_from="2026-01-01")

    fut = engine.evaluate(
        incoming_valid_from="2027-02-01",
        incoming_valid_until=None,
        incoming_precision="day",
        assertion_type="scheduled",
        existing_memory=existing,
        reference_now="2026-12-01",
    )
    assert fut.relation == TemporalRelation.FUTURE_SCHEDULED
    assert fut.is_future_scheduled is True
    assert fut.proposed_new_status == "scheduled"

    bad = engine.evaluate(
        incoming_valid_from="2026-05-01",
        incoming_valid_until="2026-04-01",
        incoming_precision="day",
        existing_memory=existing,
        reference_now="2026-12-01",
    )
    assert bad.proposed_new_status == "rejected"


def test_old_explicit_dates_not_penalized_for_age() -> None:
    engine = TemporalReasoningEngine()
    q_old, missing_old = engine.compute_temporal_quality(
        valid_from="2018-04-12",
        valid_until="2020-01-01",
        temporal_precision="day",
    )
    q_new, missing_new = engine.compute_temporal_quality(
        valid_from="2026-04-12",
        valid_until="2027-01-01",
        temporal_precision="day",
    )
    assert q_old == q_new == 1.0
    assert missing_old == missing_new == []
