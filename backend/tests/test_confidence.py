"""Unit tests for Phase 4 ProvenanceReasoningEngine and ConfidenceScoringEngine."""

from backend.engines.confidence import ConfidenceScoringEngine
from backend.engines.provenance_reasoning import ProvenanceReasoningEngine
from backend.models.memory import MemoryRecordResponse, MemoryStatus
from backend.models.reasoning import ConflictClassification
from backend.models.source import SourceResponse


def _src(
    source_id: str,
    source_name: str,
    source_type: str,
    verified: bool,
) -> SourceResponse:
    return SourceResponse(
        source_id=source_id,
        source_name=source_name,
        source_type=source_type,
        verified=verified,
        reliability_score=None,
        created_at="2026-01-01T00:00:00+00:00",
    )


def _mem(memory_id: str, source_id: str) -> MemoryRecordResponse:
    return MemoryRecordResponse(
        memory_id=memory_id,
        entity_id="ENT-1",
        entity="Backend",
        property="database_version",
        value="PostgreSQL",
        data_type="string",
        context={"environment": "production"},
        raw_text="Backend uses PostgreSQL",
        source_id=source_id,
        valid_from="2026-01-01",
        recorded_at="2026-01-01T00:00:00+00:00",
        status=MemoryStatus.CURRENT,
    )


def test_misleading_keywords_in_source_name_cannot_inflate_authority() -> None:
    prov_engine = ProvenanceReasoningEngine()
    conf_engine = ConfidenceScoringEngine()

    spoofed = _src(
        "SRC-SPOOF",
        "Official Authoritative Verified Deployment Log",
        "Unverified source",
        verified=False,
    )
    legit = _src(
        "SRC-REAL",
        "CI Pipeline Log",
        "Deployment log",
        verified=True,
    )

    p_spoof = prov_engine.evaluate(
        incoming_source_id="SRC-SPOOF",
        incoming_source=spoofed,
        entity_type="service",
        canonical_property="database_version",
        context={"environment": "production"},
        supporting_memories=[],
        contradicting_memories=[],
    )
    p_legit = prov_engine.evaluate(
        incoming_source_id="SRC-REAL",
        incoming_source=legit,
        entity_type="service",
        canonical_property="database_version",
        context={"environment": "production"},
        supporting_memories=[],
        contradicting_memories=[],
    )
    assert p_spoof.context_adjusted_authority < 0.40
    assert p_legit.context_adjusted_authority == 0.95

    c_spoof = conf_engine.compute(
        provenance=p_spoof,
        valid_from="2026-01-01",
        valid_until=None,
        temporal_precision="day",
        context={"environment": "production"},
    )
    c_legit = conf_engine.compute(
        provenance=p_legit,
        valid_from="2026-01-01",
        valid_until=None,
        temporal_precision="day",
        context={"environment": "production"},
    )
    assert c_legit.strength_band == "high"
    assert c_spoof.confidence_score < c_legit.confidence_score


def test_same_source_repeat_gives_zero_boost_vs_independent_corroboration() -> None:
    prov_engine = ProvenanceReasoningEngine()
    conf_engine = ConfidenceScoringEngine()
    src_a = _src("SRC-A", "Engineer A", "Authenticated user", verified=True)
    src_b = _src("SRC-B", "Runtime API", "Verified API", verified=True)

    # Same source repeated 3 times
    same_prov = prov_engine.evaluate(
        incoming_source_id="SRC-A",
        incoming_source=src_a,
        entity_type="service",
        canonical_property="database_version",
        context={"environment": "production"},
        supporting_memories=[_mem("M1", "SRC-A"), _mem("M2", "SRC-A")],
        contradicting_memories=[],
    )
    single_prov = prov_engine.evaluate(
        incoming_source_id="SRC-A",
        incoming_source=src_a,
        entity_type="service",
        canonical_property="database_version",
        context={"environment": "production"},
        supporting_memories=[],
        contradicting_memories=[],
    )
    assert same_prov.independent_supporting_sources == 0
    assert same_prov.same_source_repeat_count == 2

    c_single = conf_engine.compute(
        provenance=single_prov,
        valid_from="2026-01-01",
        valid_until=None,
        temporal_precision="day",
        context={"environment": "production"},
    )
    c_repeat = conf_engine.compute(
        provenance=same_prov,
        valid_from="2026-01-01",
        valid_until=None,
        temporal_precision="day",
        context={"environment": "production"},
    )
    assert c_single.confidence_score == c_repeat.confidence_score

    # Independent corroboration increases score cleanly
    ind_prov = prov_engine.evaluate(
        incoming_source_id="SRC-B",
        incoming_source=src_b,
        entity_type="service",
        canonical_property="database_version",
        context={"environment": "production"},
        supporting_memories=[_mem("M1", "SRC-A")],
        contradicting_memories=[],
    )
    assert ind_prov.independent_supporting_sources == 1
    c_ind = conf_engine.compute(
        provenance=ind_prov,
        valid_from="2026-01-01",
        valid_until=None,
        temporal_precision="day",
        context={"environment": "production"},
    )
    assert c_ind.confidence_score > c_repeat.confidence_score


def test_uncertain_claim_and_contradiction_cap_and_penalize_confidence() -> None:
    prov_engine = ProvenanceReasoningEngine()
    conf_engine = ConfidenceScoringEngine()
    src = _src("SRC-1", "Verified Log", "Deployment log", verified=True)
    prov = prov_engine.evaluate(
        incoming_source_id="SRC-1",
        incoming_source=src,
        entity_type="service",
        canonical_property="database_version",
        context={"environment": "production"},
        supporting_memories=[],
        contradicting_memories=[],
    )
    uncertain_conf = conf_engine.compute(
        provenance=prov,
        valid_from="2026-01-01",
        valid_until=None,
        temporal_precision="day",
        assertion_type="uncertain",
        context={"environment": "production"},
        contradicts=True,
        contradiction_classification=ConflictClassification.INSUFFICIENT_EVIDENCE,
    )
    assert uncertain_conf.confidence_score < 0.50
    assert uncertain_conf.strength_band == "low"
    assert "uncertain_or_conditional_claim" in uncertain_conf.missing_evidence
