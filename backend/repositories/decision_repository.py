"""Neo4j repository for persistent Phase 4 MemoryDecision nodes and graph provenance edges."""

from typing import Any

from backend.database import phase4_queries
from backend.database.neo4j_db import Neo4jDatabase
from backend.models.decision import DecisionOperation, MemoryDecisionResponse
from backend.repositories._decoders import decode_decision_node


class DecisionRepository:
    """Data access layer for persisted Phase 4 MemoryDecision nodes in Neo4j."""

    def __init__(self, db: Neo4jDatabase) -> None:
        self._db = db

    def save(self, decision: MemoryDecisionResponse) -> MemoryDecisionResponse:
        params = {
            "decision_id": decision.decision_id,
            "recommended_action": decision.recommended_action.value,
            "selected_action": decision.selected_action.value if decision.selected_action else None,
            "conflict_type": decision.conflict_type.value,
            "confidence_score": float(decision.confidence.confidence_score),
            "strength_band": decision.confidence.strength_band,
            "policy_version": decision.policy_version,
            "execution_status": decision.execution_status,
            "requires_review": bool(decision.requires_review),
            "created_at": decision.created_at or "",
            "executed_at": decision.executed_at,
            "actor": decision.actor,
            "matched_memory_ids": list(decision.matched_memory_ids),
            "resulting_memory_ids": list(decision.resulting_memory_ids),
            "created_conflict_ids": list(decision.created_conflict_ids),
            "reason_codes": list(decision.reason_codes),
            "reasoning_latency_ms": float(decision.reasoning_latency_ms),
            "explanation": decision.explanation,
            "decision_payload_json": decision.model_dump_json(),
        }

        def _work(tx: Any) -> MemoryDecisionResponse:
            rec = tx.run(phase4_queries.CREATE_MEMORY_DECISION, **params).single()
            return decode_decision_node(rec["d"])

        return self._db.execute_write(_work)

    def get_by_id(self, decision_id: str) -> MemoryDecisionResponse | None:
        def _work(tx: Any) -> MemoryDecisionResponse | None:
            rec = tx.run(phase4_queries.GET_DECISION_BY_ID, decision_id=decision_id).single()
            if not rec:
                return None
            return decode_decision_node(rec["d"])

        return self._db.execute_read(_work)

    def list_decisions(
        self,
        *,
        action: str | None = None,
        execution_status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MemoryDecisionResponse], int]:
        def _work(tx: Any) -> tuple[list[MemoryDecisionResponse], int]:
            count_rec = tx.run(
                phase4_queries.COUNT_DECISIONS,
                action=action,
                execution_status=execution_status,
            ).single()
            total = int(count_rec["total"]) if count_rec else 0
            rows = tx.run(
                phase4_queries.LIST_DECISIONS,
                action=action,
                execution_status=execution_status,
                limit=limit,
                offset=offset,
            )
            items = [decode_decision_node(r["d"]) for r in rows]
            return items, total

        return self._db.execute_read(_work)

    def mark_executed(
        self,
        decision: MemoryDecisionResponse,
        *,
        selected_action: str,
        execution_status: str,
        executed_at: str,
        actor: str,
        resulting_memory_ids: list[str],
        created_conflict_ids: list[str],
        conflict_id_resolved: str | None = None,
    ) -> MemoryDecisionResponse | None:
        updated = decision.model_copy(
            update={
                "selected_action": DecisionOperation(selected_action),
                "execution_status": execution_status,
                "executed_at": executed_at,
                "actor": actor,
                "resulting_memory_ids": list(resulting_memory_ids),
                "created_conflict_ids": list(created_conflict_ids),
            }
        )
        params = {
            "decision_id": updated.decision_id,
            "selected_action": selected_action,
            "execution_status": execution_status,
            "executed_at": executed_at,
            "actor": actor,
            "resulting_memory_ids": list(resulting_memory_ids),
            "created_conflict_ids": list(created_conflict_ids),
            "conflict_id_resolved": conflict_id_resolved,
            "decision_payload_json": updated.model_dump_json(),
        }

        def _work(tx: Any) -> MemoryDecisionResponse | None:
            rec = tx.run(phase4_queries.UPDATE_DECISION_EXECUTION, **params).single()
            if not rec:
                return None
            return decode_decision_node(rec["d"])

        return self._db.execute_write(_work)
