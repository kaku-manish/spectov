"""Unit tests for Phase 4 DuplicateDetectionEngine."""

from backend.engines.duplicate_detection import DuplicateDetectionEngine
from backend.models.memory import MemoryRecordResponse, MemoryStatus


def _mem(
    memory_id: str,
    *,
    entity: str = "Server A",
    entity_id: str = "ENT-1",
    prop: str = "database_version",
    value: str = "PostgreSQL",
    context: dict | None = None,
    source_id: str = "SRC-1",
    status: MemoryStatus = MemoryStatus.CURRENT,
) -> MemoryRecordResponse:
    return MemoryRecordResponse(
        memory_id=memory_id,
        entity_id=entity_id,
        entity=entity,
        property=prop,
        value=value,
        data_type="string",
        context=context or {},
        raw_text=f"{entity} {prop} {value}",
        source_id=source_id,
        recorded_at="2026-01-01T00:00:00+00:00",
        status=status,
    )


def test_same_source_exact_duplicate_vs_independent_source() -> None:
    engine = DuplicateDetectionEngine()
    existing = _mem("MEM-1", context={"environment": "production"}, source_id="SRC-A")

    same = engine.evaluate(
        incoming_entity="Server A",
        incoming_entity_id="ENT-1",
        incoming_property="database_version",
        incoming_value="PostgreSQL",
        incoming_context={"environment": "production"},
        incoming_source_id="SRC-A",
        existing_memories=[existing],
    )
    assert same.is_duplicate is True
    assert same.duplicate_kind == "exact"
    assert same.same_source_repeat is True
    assert same.independent_source is False

    ind = engine.evaluate(
        incoming_entity="Server A",
        incoming_entity_id="ENT-1",
        incoming_property="database_version",
        incoming_value="PostgreSQL",
        incoming_context={"environment": "production"},
        incoming_source_id="SRC-B",
        existing_memories=[existing],
    )
    assert ind.is_duplicate is True
    assert ind.same_source_repeat is False
    assert ind.independent_source is True


def test_semantic_duplicate_alias_and_shorthand_equivalence() -> None:
    engine = DuplicateDetectionEngine()
    existing = _mem(
        "MEM-1",
        entity="Server A",
        prop="database_version",
        value="PostgreSQL",
        context={"environment": "production"},
        source_id="SRC-1",
    )
    sem = engine.evaluate(
        incoming_entity="server-a",
        incoming_entity_id="ENT-1",
        incoming_property="db",
        incoming_value="Postgres",
        incoming_context={"env": "prod"},
        incoming_source_id="SRC-2",
        existing_memories=[existing],
    )
    assert sem.is_duplicate is True
    assert sem.duplicate_kind == "semantic"


def test_different_context_or_version_never_falsely_merges() -> None:
    engine = DuplicateDetectionEngine()
    existing = _mem(
        "MEM-1",
        prop="python_version",
        value="3.10",
        context={"environment": "production"},
    )

    diff_ctx = engine.evaluate(
        incoming_entity="Server A",
        incoming_entity_id="ENT-1",
        incoming_property="python_version",
        incoming_value="3.10",
        incoming_context={"environment": "staging"},
        incoming_source_id="SRC-2",
        existing_memories=[existing],
    )
    assert diff_ctx.is_duplicate is False

    diff_ver = engine.evaluate(
        incoming_entity="Server A",
        incoming_entity_id="ENT-1",
        incoming_property="python_version",
        incoming_value="3.1",
        incoming_context={"environment": "production"},
        incoming_source_id="SRC-2",
        existing_memories=[existing],
    )
    assert diff_ver.is_duplicate is False


def test_negated_or_historical_backfill_does_not_merge_into_current() -> None:
    engine = DuplicateDetectionEngine()
    existing = _mem("MEM-1", value="PostgreSQL", context={"environment": "production"})

    neg = engine.evaluate(
        incoming_entity="Server A",
        incoming_entity_id="ENT-1",
        incoming_property="database_version",
        incoming_value="PostgreSQL",
        incoming_context={"environment": "production"},
        incoming_source_id="SRC-2",
        incoming_assertion_type="negated",
        existing_memories=[existing],
    )
    assert neg.is_duplicate is False

    hist = engine.evaluate(
        incoming_entity="Server A",
        incoming_entity_id="ENT-1",
        incoming_property="database_version",
        incoming_value="PostgreSQL",
        incoming_context={"environment": "production"},
        incoming_source_id="SRC-2",
        is_historical_backfill=True,
        existing_memories=[existing],
    )
    assert hist.is_duplicate is False
