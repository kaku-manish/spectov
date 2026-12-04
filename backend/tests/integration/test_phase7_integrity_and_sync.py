"""Phase 7 Graph Integrity, ChromaDB Sync, Concurrency & Transaction Safety Integration Tests."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.database.chroma_db import ChromaDatabase
from backend.models.decision import DecisionApplyRequest, DecisionOperation
from backend.models.entity import DependencyCreateRequest
from backend.models.memory import MemoryCreateRequest, MemoryStatus
from backend.models.reasoning import ReasoningEvaluateRequest
from backend.models.source import SourceCreateRequest
from backend.scripts.phase7_common import build_isolated_stack, get_shared_embeddings
from backend.services.vector_index_service import VectorIndexService
from backend.utils.exceptions import DuplicateResourceError


def _graph_integrity_audit(stack: dict) -> dict[str, list[str]]:
    """Run read-only structural integrity checks across InMemoryGraphState and ChromaDB."""
    state = stack["state"]
    entity_ids = set(state.entities.keys())
    mem_ids = set(state.memories.keys())

    orphaned_memories = [
        mid for mid, m in state.memories.items() if m.get("entity_id") not in entity_ids
    ]
    self_loops = [
        f"{src}->{tgt}" for src, tgt in state.dependencies if src == tgt
    ]

    # Cycle check in SUPERSEDES edges
    adj: dict[str, list[str]] = {}
    for src, tgt in state.supersedes:
        adj.setdefault(src, []).append(tgt)
    supersede_cycles: list[str] = []
    for start in list(adj.keys()):
        visited: set[str] = set()
        stack_dfs = [start]
        while stack_dfs:
            cur = stack_dfs.pop()
            for nxt in adj.get(cur, []):
                if nxt == start:
                    supersede_cycles.append(f"{start}->...->{nxt}")
                elif nxt not in visited:
                    visited.add(nxt)
                    stack_dfs.append(nxt)

    # Active overlapping duplicate single-valued check: entity_id + property + context_json + overlapping validity
    seen_active: dict[tuple[str, str, str], list[str]] = {}
    overlapping_actives: list[str] = []
    for mid, m in state.memories.items():
        if m.get("status") == "current" and m.get("property") not in {"preferred_language", "known_skill"}:
            key = (str(m.get("entity_id")), str(m.get("property")), str(m.get("context_json") or "{}"))
            seen_active.setdefault(key, []).append(mid)
    for key, mids in seen_active.items():
        if len(mids) > 1:
            overlapping_actives.append(f"{key}:{mids}")

    # Check Chroma excludes archived completely and tags any rejected record cleanly without active status
    chroma_recs = stack["chroma"].list_all_records()
    forbidden_in_chroma = [
        mid for mid, meta in chroma_recs.items()
        if mid in mem_ids and (
            state.memories[mid].get("status") == "archived"
            or (state.memories[mid].get("status") == "rejected" and meta.get("status") != "rejected")
        )
    ]
    return {
        "orphaned_memories": orphaned_memories,
        "self_loops": self_loops,
        "supersede_cycles": supersede_cycles,
        "overlapping_actives": overlapping_actives,
        "forbidden_in_chroma": forbidden_in_chroma,
    }


def test_graph_and_chroma_lifecycle_sync_and_integrity() -> None:
    emb = get_shared_embeddings()
    stack = build_isolated_stack(embedding_service=emb)
    try:
        stack["source_service"].create_source(
            SourceCreateRequest(
                source_id="SRC-VER",
                source_name="CMDB",
                source_type="Official database",
                reliability_score=0.95,
                verified=True,
            )
        )
        stack["source_service"].create_source(
            SourceCreateRequest(
                source_id="SRC-WEAK",
                source_name="Slack Rumor",
                source_type="Unverified source",
                reliability_score=0.25,
                verified=False,
            )
        )

        # 1. ADD
        d_add = stack["reasoning_service"].evaluate_claim(
            ReasoningEvaluateRequest(
                entity="Billing API",
                entity_type="infrastructure",
                property="python_version",
                value="3.11",
                context={"environment": "production"},
                source_id="SRC-VER",
                valid_from="2026-01-01",
                raw_text="Billing API runs Python 3.11 in production.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert d_add.recommended_action == DecisionOperation.ADD
        stack["resolution_service"].apply_decision_object(
            d_add, DecisionApplyRequest(selected_action=DecisionOperation.ADD, reason="Initial seed")
        )

        # 2. MERGE (duplicate)
        d_merge = stack["reasoning_service"].evaluate_claim(
            ReasoningEvaluateRequest(
                entity="Billing API",
                entity_type="infrastructure",
                property="python_version",
                value="3.11",
                context={"environment": "production"},
                source_id="SRC-VER",
                raw_text="Verified Billing API runs Python 3.11 in prod.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert d_merge.recommended_action == DecisionOperation.MERGE
        stack["resolution_service"].apply_decision_object(
            d_merge, DecisionApplyRequest(selected_action=DecisionOperation.MERGE, reason="Corroborate")
        )

        # 3. REJECT (weak contradicting source)
        d_rej = stack["reasoning_service"].evaluate_claim(
            ReasoningEvaluateRequest(
                entity="Billing API",
                entity_type="infrastructure",
                property="python_version",
                value="2.7",
                context={"environment": "production"},
                source_id="SRC-WEAK",
                raw_text="Billing API still runs Python 2.7.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert d_rej.recommended_action == DecisionOperation.REJECT
        stack["resolution_service"].apply_decision_object(
            d_rej, DecisionApplyRequest(selected_action=DecisionOperation.REJECT, reason="Low trust reject")
        )

        # 4. UPDATE (temporal migration -> prior memory becomes historical & vector metadata updated)
        d_upd = stack["reasoning_service"].evaluate_claim(
            ReasoningEvaluateRequest(
                entity="Billing API",
                entity_type="infrastructure",
                property="python_version",
                value="3.12",
                context={"environment": "production"},
                source_id="SRC-VER",
                valid_from="2026-08-01",
                temporal_precision="day",
                event_type="migration",
                raw_text="On 2026-08-01 Billing API upgraded from 3.11 to Python 3.12 in production.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert d_upd.recommended_action == DecisionOperation.UPDATE
        stack["resolution_service"].apply_decision_object(
            d_upd, DecisionApplyRequest(selected_action=DecisionOperation.UPDATE, reason="Migration")
        )

        # 5. REPLACE (correction -> erroneous 3.12 typo corrected to 3.13 -> prior archived & removed from Chroma)
        d_rep = stack["reasoning_service"].evaluate_claim(
            ReasoningEvaluateRequest(
                entity="Billing API",
                entity_type="infrastructure",
                property="python_version",
                value="3.13",
                context={"environment": "production"},
                source_id="SRC-VER",
                valid_from="2026-08-01",
                event_type="correction",
                raw_text="Correction: previous entry 3.12 was a typo; Billing API runs Python 3.13.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        assert d_rep.recommended_action == DecisionOperation.REPLACE
        stack["resolution_service"].apply_decision_object(
            d_rep, DecisionApplyRequest(selected_action=DecisionOperation.REPLACE, confirm_replace=True, reason="Correction")
        )

        audit = _graph_integrity_audit(stack)
        assert audit == {
            "orphaned_memories": [],
            "self_loops": [],
            "supersede_cycles": [],
            "overlapping_actives": [],
            "forbidden_in_chroma": [],
        }

        rec_report = stack["vector_service"].reconcile(stack["memory_repo"])
        assert rec_report["orphaned_in_chroma_count"] == 0
    finally:
        stack["cleanup"]()


def test_chroma_sync_failure_and_backfill_reconciliation() -> None:
    emb = get_shared_embeddings()
    stack = build_isolated_stack(embedding_service=emb)
    try:
        stack["source_service"].create_source(
            SourceCreateRequest(source_id="SRC-R", source_name="CMDB", source_type="Official database", reliability_score=0.9, verified=True)
        )
        m = stack["memory_service"].create_memory(
            MemoryCreateRequest(
                entity="Cache Cluster",
                entity_type="infrastructure",
                property="eviction_policy",
                value="LRU",
                raw_text="Cache Cluster uses LRU eviction policy.",
                source_id="SRC-R",
                status=MemoryStatus.CURRENT,
            )
        )
        # Simulate vector store failure during indexing -> authoritative graph write stays valid, vector_status becomes index_failed
        with patch.object(stack["chroma"], "upsert_record", side_effect=RuntimeError("Chroma disk write error")):
            idx_res = stack["vector_service"].index_memory_record(m, memory_repo=stack["memory_repo"])
        assert idx_res["indexed"] is False
        assert stack["memory_repo"].get_by_id(m.memory_id).vector_status == "index_failed"

        rec_before = stack["vector_service"].reconcile(stack["memory_repo"])
        assert m.memory_id in rec_before["failed_index_ids"]

        # Recover via backfill_pending_memories
        backfill = stack["vector_service"].backfill_pending_memories(stack["memory_repo"])
        assert backfill["success"] is True
        assert backfill["indexed"] >= 1
        assert stack["memory_repo"].get_by_id(m.memory_id).vector_status == "indexed"
    finally:
        stack["cleanup"]()


def test_concurrency_double_confirmation_and_rollback_safety() -> None:
    emb = get_shared_embeddings()
    stack = build_isolated_stack(embedding_service=emb)
    try:
        stack["source_service"].create_source(
            SourceCreateRequest(source_id="SRC-C", source_name="CMDB", source_type="Official database", reliability_score=0.95, verified=True)
        )
        base = stack["memory_service"].create_memory(
            MemoryCreateRequest(
                entity="Edge Router",
                entity_type="infrastructure",
                property="python_version",
                value="3.11",
                context={"environment": "production"},
                raw_text="Edge Router runs Python 3.11 in production.",
                source_id="SRC-C",
                valid_from="2026-01-01",
                status=MemoryStatus.CURRENT,
            )
        )
        dec = stack["reasoning_service"].evaluate_claim(
            ReasoningEvaluateRequest(
                entity="Edge Router",
                entity_type="infrastructure",
                property="python_version",
                value="3.12",
                context={"environment": "production"},
                source_id="SRC-C",
                valid_from="2026-06-01",
                event_type="migration",
                raw_text="Edge Router migrated to Python 3.12 on 2026-06-01.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )

        # Simultaneous double confirmation: exactly one succeeds, the second raises ConflictError idempotently
        def _apply_once() -> str:
            stack["resolution_service"].apply_decision_object(
                dec, DecisionApplyRequest(selected_action=dec.recommended_action, reason="Concurrent apply")
            )
            return "applied"

        with ThreadPoolExecutor(max_workers=2) as pool:
            futs = [pool.submit(_apply_once) for _ in range(2)]
            outcomes = []
            for f in futs:
                try:
                    outcomes.append(f.result())
                except DuplicateResourceError:
                    outcomes.append("conflict")

        assert outcomes.count("applied") == 1
        assert outcomes.count("conflict") == 1

        # Rollback safety: if repository correct_memory fails mid-REPLACE, original memory stays valid & unchanged
        d_rep = stack["reasoning_service"].evaluate_claim(
            ReasoningEvaluateRequest(
                entity="Edge Router",
                entity_type="infrastructure",
                property="python_version",
                value="3.13",
                context={"environment": "production"},
                source_id="SRC-C",
                valid_from="2026-06-01",
                event_type="correction",
                raw_text="Correction: Edge Router runs Python 3.13 instead of 3.12.",
                reference_now="2026-12-01T10:00:00Z",
            )
        )
        with patch.object(stack["memory_repo"], "correct_memory", side_effect=RuntimeError("Simulated DB crash")):
            with pytest.raises(RuntimeError):
                stack["resolution_service"].apply_decision_object(
                    d_rep, DecisionApplyRequest(selected_action=DecisionOperation.REPLACE, confirm_replace=True, reason="Test failure")
                )
        # Current 3.12 record must remain intact as CURRENT!
        all_er, _ = stack["memory_repo"].list_memories(search="Edge Router", limit=50)
        curr_mems = [m for m in all_er if m.status == MemoryStatus.CURRENT]
        assert len(curr_mems) == 1
        assert curr_mems[0].value == "3.12"
    finally:
        stack["cleanup"]()
