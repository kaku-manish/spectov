"""Unit tests for Phase 4 ContradictionDetectionEngine."""

from backend.engines.contradiction import ContradictionDetectionEngine
from backend.models.memory import MemoryRecordResponse, MemoryStatus
from backend.models.reasoning import ConflictClassification


def _make_memory(
    memory_id: str,
    *,
    entity: str = "Backend",
    entity_id: str = "ENT-1",
    prop: str = "database_version",
    value: str = "PostgreSQL",
    context: dict | None = None,
    source_id: str = "SRC-1",
    status: MemoryStatus = MemoryStatus.CURRENT,
    valid_from: str | None = "2026-01-01",
    valid_until: str | None = None,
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
        valid_from=valid_from,
        valid_until=valid_until,
        recorded_at="2026-01-01T00:00:00+00:00",
        status=status,
    )


def test_direct_contradiction_same_context_single_valued() -> None:
    engine = ContradictionDetectionEngine()
    existing = _make_memory("MEM-1", value="PostgreSQL", context={"environment": "production"})
    res = engine.evaluate(
        incoming_entity="Backend",
        incoming_entity_id="ENT-1",
        incoming_property="database",
        incoming_value="MySQL",
        incoming_context={"environment": "production"},
        incoming_source_id="SRC-2",
        incoming_valid_from="2026-01-01",
        existing_memories=[existing],
    )
    assert res.contradicts is True
    assert res.classification == ConflictClassification.DIRECT_CONTRADICTION
    assert res.conflicting_memory_ids == ["MEM-1"]


def test_version_string_310_not_equal_to_31_triggers_contradiction() -> None:
    engine = ContradictionDetectionEngine()
    existing = _make_memory(
        "MEM-V1",
        entity="Server A",
        prop="python_version",
        value="3.1",
        context={"environment": "production"},
    )
    res = engine.evaluate(
        incoming_entity="Server A",
        incoming_entity_id="ENT-1",
        incoming_property="python_version",
        incoming_value="3.10",
        incoming_context={"environment": "production"},
        incoming_source_id="SRC-2",
        incoming_valid_from="2026-01-01",
        existing_memories=[existing],
    )
    assert res.contradicts is True
    assert res.classification == ConflictClassification.DIRECT_CONTRADICTION


def test_negation_conflicts_with_active_claim() -> None:
    engine = ContradictionDetectionEngine()
    existing = _make_memory("MEM-1", value="PostgreSQL", context={"environment": "production"})
    res = engine.evaluate(
        incoming_entity="Backend",
        incoming_entity_id="ENT-1",
        incoming_property="database_version",
        incoming_value="PostgreSQL",
        incoming_context={"environment": "production"},
        incoming_source_id="SRC-2",
        incoming_assertion_type="negated",
        existing_memories=[existing],
    )
    assert res.contradicts is True
    assert res.classification == ConflictClassification.NEGATION_CONFLICT


def test_multi_valued_property_allows_coexistence() -> None:
    engine = ContradictionDetectionEngine()
    existing = _make_memory(
        "MEM-SK1",
        entity="Alice",
        entity_id="ENT-ALC",
        prop="known_skill",
        value="Python",
    )
    res = engine.evaluate(
        incoming_entity="Alice",
        incoming_entity_id="ENT-ALC",
        incoming_property="known_skill",
        incoming_value="FastAPI",
        incoming_context={},
        incoming_source_id="SRC-1",
        existing_memories=[existing],
    )
    assert res.contradicts is False
    assert res.classification == ConflictClassification.NO_CONFLICT
    assert res.property_cardinality == "multi_valued"


def test_different_entity_or_property_does_not_contradict() -> None:
    engine = ContradictionDetectionEngine()
    existing = _make_memory("MEM-1", entity="Server A", entity_id="ENT-A", prop="python_version", value="3.11")
    res = engine.evaluate(
        incoming_entity="Server B",
        incoming_entity_id="ENT-B",
        incoming_property="python_version",
        incoming_value="3.12",
        incoming_context={},
        incoming_source_id="SRC-1",
        existing_memories=[existing],
    )
    assert res.contradicts is False
    assert res.classification == ConflictClassification.NO_CONFLICT


def test_non_overlapping_historical_bounds_do_not_contradict() -> None:
    engine = ContradictionDetectionEngine()
    existing = _make_memory(
        "MEM-OLD",
        value="MySQL",
        context={"environment": "production"},
        valid_from="2024-01-01",
        valid_until="2026-01-01",
    )
    res = engine.evaluate(
        incoming_entity="Backend",
        incoming_entity_id="ENT-1",
        incoming_property="database_version",
        incoming_value="PostgreSQL",
        incoming_context={"environment": "production"},
        incoming_source_id="SRC-1",
        incoming_valid_from="2026-01-01",
        incoming_precision="day",
        existing_memories=[existing],
    )
    assert res.contradicts is False
    assert res.classification == ConflictClassification.TEMPORAL_UPDATE


def test_ambiguous_entity_and_uncertain_claims() -> None:
    engine = ContradictionDetectionEngine()
    amb = engine.evaluate(
        incoming_entity="Server",
        incoming_entity_id=None,
        incoming_property="python_version",
        incoming_value="3.11",
        incoming_context={},
        incoming_source_id="SRC-1",
        entity_ambiguous=True,
        existing_memories=[],
    )
    assert amb.classification == ConflictClassification.AMBIGUOUS_ENTITY

    unc = engine.evaluate(
        incoming_entity="Server A",
        incoming_entity_id="ENT-1",
        incoming_property="python_version",
        incoming_value="3.11",
        incoming_context={},
        incoming_source_id="SRC-1",
        incoming_assertion_type="uncertain",
        existing_memories=[],
    )
    assert unc.classification == ConflictClassification.INSUFFICIENT_EVIDENCE
