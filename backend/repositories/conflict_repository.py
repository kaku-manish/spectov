"""Neo4j repository for manual Conflict nodes and CONTRADICTS relationships."""

from typing import Any

from backend.database import graph_queries, phase4_queries
from backend.database.neo4j_db import Neo4jDatabase
from backend.models.conflict import ConflictResponse
from backend.repositories._decoders import decode_conflict_node


class ConflictRepository:
    """Data access layer for Conflict records in Neo4j."""

    def __init__(self, db: Neo4jDatabase) -> None:
        self._db = db

    def get_by_id(self, conflict_id: str) -> ConflictResponse | None:
        def _work(tx):
            rec = tx.run(graph_queries.GET_CONFLICT_BY_ID, conflict_id=conflict_id).single()
            if not rec:
                return None
            return decode_conflict_node(rec["cf"])

        return self._db.execute_read(_work)

    def contradiction_exists(
        self, incoming_memory_id: str, existing_memory_id: str
    ) -> bool:
        def _work(tx):
            rec = tx.run(
                graph_queries.CHECK_CONTRADICTION_EXISTS,
                incoming_memory_id=incoming_memory_id,
                existing_memory_id=existing_memory_id,
            ).single()
            return bool(rec["exists"]) if rec else False

        return self._db.execute_read(_work)

    def create(self, params: dict[str, Any]) -> ConflictResponse:
        def _work(tx):
            rec = tx.run(graph_queries.CREATE_CONFLICT_TRANSACTION, **params).single()
            return decode_conflict_node(rec["cf"])

        return self._db.execute_write(_work)

    def list_conflicts(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ConflictResponse], int]:
        def _work(tx):
            count_rec = tx.run(graph_queries.COUNT_CONFLICTS, status=status).single()
            total = int(count_rec["total"]) if count_rec else 0
            rows = tx.run(
                graph_queries.LIST_CONFLICTS,
                status=status,
                limit=limit,
                offset=offset,
            )
            items = [decode_conflict_node(r["cf"]) for r in rows]
            return items, total

        return self._db.execute_read(_work)

    def resolve_conflict(self, params: dict[str, Any]) -> ConflictResponse | None:
        def _work(tx):
            rec = tx.run(phase4_queries.RESOLVE_CONFLICT_TRANSACTION, **params).single()
            if not rec:
                return None
            return decode_conflict_node(rec["cf"])

        return self._db.execute_write(_work)
