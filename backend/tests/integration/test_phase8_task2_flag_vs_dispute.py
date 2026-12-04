"""Task 2 deterministic regression tests verifying DISPUTE, FLAG, COEXIST, and UPDATE boundaries cleanly."""

from __future__ import annotations

from backend.models.decision import DecisionApplyRequest, DecisionOperation
from backend.models.memory import MemoryStatus
from backend.models.reasoning import ConflictClassification, ReasoningEvaluateRequest
from backend.models.source import SourceCategory, SourceCreateRequest
from backend.scripts.phase7_common import build_isolated_stack, get_shared_embeddings


def _seed_base_verified_fact(stack) -> tuple[object, str]:
    src = stack["source_service"]
    src.create_source(
        SourceCreateRequest(
            source_id="SRC-CORE-CMDB",
            source_name="Authoritative Infrastructure Registry",
            source_type=SourceCategory.OFFICIAL_DATABASE,
            reliability_score=0.95,
            verified=True,
        )
    )
    src.create_source(
        SourceCreateRequest(
            source_id="SRC-EDGE-TELEMETRY",
            source_name="Cluster Telemetry Probe",
            source_type=SourceCategory.VERIFIED_API,
            reliability_score=0.90,
            verified=True,
        )
    )
    src.create_source(
        SourceCreateRequest(
            source_id="SRC-DEPLOY-CI",
            source_name="Production Release Pipeline",
            source_type=SourceCategory.DEPLOYMENT_LOG,
            reliability_score=0.96,
            verified=True,
        )
    )

    reason = stack["reasoning_service"]
    resolve = stack["resolution_service"]

    d0 = reason.evaluate_claim(
        ReasoningEvaluateRequest(
            entity="Gateway Cluster B",
            entity_type="infrastructure",
            property="runtime_engine",
            value="Node 20",
            source_id="SRC-CORE-CMDB",
            context={"environment": "production"},
            valid_from="2026-01-01",
            temporal_precision="day",
            temporal_expression="2026-01-01",
            raw_text="Gateway Cluster B uses Node 20 in production starting 2026-01-01.",
            reference_now="2026-12-01T10:00:00Z",
        )
    )
    res0 = resolve.apply_decision_object(
        d0,
        DecisionApplyRequest(selected_action=d0.recommended_action, actor="verifier"),
    )
    assert res0.applied_action == DecisionOperation.ADD
    return res0.stored_memories[0], res0.stored_memories[0].memory_id


def test_task2_explicit_temporal_overlap_with_stronger_existing_evidence_yields_dispute() -> None:
    """Case 1: Concrete overlapping effective date against higher-authority active record -> DISPUTE without overwriting current."""
    stack = build_isolated_stack(embedding_service=get_shared_embeddings())
    try:
        base_mem, base_id = _seed_base_verified_fact(stack)
        reason = stack["reasoning_service"]
        resolve = stack["resolution_service"]

        dec = reason.evaluate_claim(
            ReasoningEvaluateRequest(
                entity="Gateway Cluster B",
                entity_type="infrastructure",
                property="runtime_engine",
                value="Node 18",
                source_id="SRC-EDGE-TELEMETRY",
                context={"environment": "production"},
                valid_from="2026-01-01",
                temporal_precision="day",
                temporal_expression="2026-01-01",
                raw_text="Gateway Cluster B reports Node 18 in production as of 2026-01-01.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert dec.recommended_action == DecisionOperation.DISPUTE
        assert dec.contradiction_assessment is not None
        assert dec.contradiction_assessment.contradicts is True

        applied = resolve.apply_decision_object(
            dec,
            DecisionApplyRequest(selected_action=dec.recommended_action, actor="verifier"),
        )
        assert applied.applied_action == DecisionOperation.DISPUTE
        assert applied.conflict_id is not None

        surviving = stack["memory_repo"].get_by_id(base_id)
        assert surviving is not None
        assert surviving.status == MemoryStatus.CURRENT
        assert surviving.value == base_mem.value
    finally:
        stack["cleanup"]()


def test_task2_missing_or_ambiguous_temporal_evidence_yields_conservative_flag() -> None:
    """Case 2: Ambiguous temporal phrase ('currently'/'recently' with unknown precision and null valid_from) -> FLAG leaving authoritative memory safe."""
    stack = build_isolated_stack(embedding_service=get_shared_embeddings())
    try:
        base_mem, base_id = _seed_base_verified_fact(stack)
        reason = stack["reasoning_service"]
        resolve = stack["resolution_service"]

        dec = reason.evaluate_claim(
            ReasoningEvaluateRequest(
                entity="Gateway Cluster B",
                entity_type="infrastructure",
                property="runtime_engine",
                value="Node 18",
                source_id="SRC-EDGE-TELEMETRY",
                context={"environment": "production"},
                valid_from=None,
                temporal_precision="unknown",
                temporal_expression="currently",
                raw_text="Gateway Cluster B currently runs Node 18 in production.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert dec.recommended_action == DecisionOperation.FLAG
        assert "STEP3_AMBIGUOUS_TEMPORAL_DATE" in dec.reason_codes
        assert "AMBIGUOUS_TEMPORAL_EXPRESSION" in dec.reason_codes
        assert dec.requires_review is True

        applied = resolve.apply_decision_object(
            dec,
            DecisionApplyRequest(selected_action=dec.recommended_action, actor="verifier"),
        )
        assert applied.applied_action == DecisionOperation.FLAG
        assert applied.stored_memories[0].status == MemoryStatus.PENDING_REVIEW

        surviving = stack["memory_repo"].get_by_id(base_id)
        assert surviving is not None
        assert surviving.status == MemoryStatus.CURRENT
        assert surviving.value == base_mem.value
    finally:
        stack["cleanup"]()


def test_task2_different_valid_context_yields_coexist() -> None:
    """Case 3: Distinct explicit context ('staging' vs 'production') -> COEXIST cleanly with both ACTIVE."""
    stack = build_isolated_stack(embedding_service=get_shared_embeddings())
    try:
        _, base_id = _seed_base_verified_fact(stack)
        reason = stack["reasoning_service"]
        resolve = stack["resolution_service"]

        dec = reason.evaluate_claim(
            ReasoningEvaluateRequest(
                entity="Gateway Cluster B",
                entity_type="infrastructure",
                property="runtime_engine",
                value="Node 22",
                source_id="SRC-CORE-CMDB",
                context={"environment": "staging"},
                valid_from="2026-01-15",
                temporal_precision="day",
                temporal_expression="2026-01-15",
                raw_text="Gateway Cluster B uses Node 22 in staging starting 2026-01-15.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert dec.recommended_action == DecisionOperation.COEXIST
        assert dec.conflict_type == ConflictClassification.CONTEXT_DIFFERENCE

        applied = resolve.apply_decision_object(
            dec,
            DecisionApplyRequest(selected_action=dec.recommended_action, actor="verifier"),
        )
        assert applied.applied_action == DecisionOperation.COEXIST
        assert applied.stored_memories[0].status == MemoryStatus.CURRENT
        assert stack["memory_repo"].get_by_id(base_id).status == MemoryStatus.CURRENT
    finally:
        stack["cleanup"]()


def test_task2_verified_temporal_change_yields_update_with_historical_preservation() -> None:
    """Case 4: Verified explicit migration date -> UPDATE closing previous record as HISTORICAL [valid_until] + SUPERSEDES link."""
    stack = build_isolated_stack(embedding_service=get_shared_embeddings())
    try:
        _, base_id = _seed_base_verified_fact(stack)
        reason = stack["reasoning_service"]
        resolve = stack["resolution_service"]

        dec = reason.evaluate_claim(
            ReasoningEvaluateRequest(
                entity="Gateway Cluster B",
                entity_type="infrastructure",
                property="runtime_engine",
                value="Node 22",
                source_id="SRC-DEPLOY-CI",
                context={"environment": "production"},
                valid_from="2026-06-01",
                temporal_precision="day",
                temporal_expression="2026-06-01",
                event_type="migration",
                raw_text="Gateway Cluster B migrated from Node 20 to Node 22 in production on June 1, 2026.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert dec.recommended_action == DecisionOperation.UPDATE
        assert dec.conflict_type == ConflictClassification.TEMPORAL_UPDATE

        applied = resolve.apply_decision_object(
            dec,
            DecisionApplyRequest(selected_action=dec.recommended_action, actor="verifier"),
        )
        assert applied.applied_action == DecisionOperation.UPDATE
        assert applied.superseded_memory is not None
        assert applied.superseded_memory.memory_id == base_id
        assert applied.superseded_memory.status == MemoryStatus.HISTORICAL
        assert applied.superseded_memory.valid_until == "2026-06-01"
        assert applied.stored_memories[0].status == MemoryStatus.CURRENT
        assert applied.stored_memories[0].value == "Node 22"
        assert (applied.stored_memories[0].memory_id, base_id) in stack["state"].supersedes
    finally:
        stack["cleanup"]()
