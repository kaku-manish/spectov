"""Neo4j repository for Memory nodes, temporal superseding, and audit events."""

from typing import Any

from backend.database import graph_queries, phase4_queries
from backend.database.neo4j_db import Neo4jDatabase
from backend.models.memory import MemoryEventResponse, MemoryRecordResponse
from backend.repositories._decoders import decode_event_node, decode_memory_record


class MemoryRepository:
    """Data access layer for Memory records, history, and events in Neo4j."""

    def __init__(self, db: Neo4jDatabase) -> None:
        self._db = db

    def get_by_id(self, memory_id: str) -> MemoryRecordResponse | None:
        def _work(tx):
            rec = tx.run(graph_queries.GET_MEMORY_BY_ID, memory_id=memory_id).single()
            if not rec:
                return None
            return decode_memory_record(rec["m"], rec["e"], rec["s"], rec["c"])

        return self._db.execute_read(_work)

    def create(self, params: dict[str, Any]) -> MemoryRecordResponse:
        def _work(tx):
            rec = tx.run(graph_queries.CREATE_MEMORY_WITH_RELATIONS, **params).single()
            return decode_memory_record(rec["m"], rec["e"], rec["s"], rec["c"])

        return self._db.execute_write(_work)

    def list_memories(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        context_filter: str | None = None,
        source_id: str | None = None,
        entity_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[MemoryRecordResponse], int]:
        def _work(tx):
            filter_params = {
                "search": search,
                "status": status,
                "context_filter": context_filter,
                "source_id": source_id,
                "entity_id": entity_id,
                "date_from": date_from,
                "date_to": date_to,
            }
            count_rec = tx.run(graph_queries.COUNT_MEMORIES, **filter_params).single()
            total = int(count_rec["total"]) if count_rec else 0
            rows = tx.run(
                graph_queries.LIST_MEMORIES,
                **filter_params,
                limit=limit,
                offset=offset,
            )
            items = [
                decode_memory_record(r["m"], r["e"], r["s"], r["c"]) for r in rows
            ]
            return items, total

        return self._db.execute_read(_work)

    def update_metadata(self, params: dict[str, Any]) -> MemoryRecordResponse | None:
        def _work(tx):
            rec = tx.run(graph_queries.UPDATE_MEMORY_METADATA, **params).single()
            if not rec:
                return None
            return decode_memory_record(rec["m"], rec["e"], rec["s"], rec["c"])

        return self._db.execute_write(_work)

    def archive(self, params: dict[str, Any]) -> MemoryRecordResponse | None:
        def _work(tx):
            rec = tx.run(graph_queries.ARCHIVE_MEMORY, **params).single()
            if not rec:
                return None
            return decode_memory_record(rec["m"], rec["e"], rec["s"], rec["c"])

        return self._db.execute_write(_work)

    def creates_supersedes_cycle(self, target_id: str, candidate_id: str) -> bool:
        def _work(tx):
            rec = tx.run(
                graph_queries.CHECK_SUPERSEDES_CYCLE,
                target_id=target_id,
                candidate_id=candidate_id,
            ).single()
            return bool(rec["creates_cycle"]) if rec else False

        return self._db.execute_read(_work)

    def supersede(
        self, params: dict[str, Any]
    ) -> tuple[MemoryRecordResponse, MemoryRecordResponse, MemoryEventResponse] | None:
        def _work(tx):
            rec = tx.run(graph_queries.SUPERSEDE_MEMORY_TRANSACTION, **params).single()
            if not rec:
                return None
            old_mem = decode_memory_record(rec["old"], rec["e"], rec["old_s"], rec["c"])
            new_mem = decode_memory_record(rec["new"], rec["e"], rec["new_s"], rec["c"])
            ev = decode_event_node(rec["ev_old"])
            return old_mem, new_mem, ev

        return self._db.execute_write(_work)

    def get_events(self, memory_id: str) -> list[MemoryEventResponse]:
        def _work(tx):
            rows = tx.run(graph_queries.GET_MEMORY_EVENTS, memory_id=memory_id)
            return [decode_event_node(r["ev"]) for r in rows]

        return self._db.execute_read(_work)

    def get_version_chain(self, memory_id: str) -> list[MemoryRecordResponse]:
        def _work(tx):
            rows = tx.run(graph_queries.GET_MEMORY_VERSION_CHAIN, memory_id=memory_id)
            return [
                decode_memory_record(r["m"], r["e"], r["s"], r["c"]) for r in rows
            ]

        return self._db.execute_read(_work)

    def list_for_reconciliation(self) -> list[dict[str, Any]]:
        def _work(tx):
            rows = tx.run(graph_queries.GET_MEMORIES_FOR_RECONCILIATION)
            return [dict(r) for r in rows]

        return self._db.execute_read(_work)

    def update_vector_status(
        self,
        *,
        memory_id: str,
        vector_status: str,
        embedding_model: str | None = None,
    ) -> bool:
        def _work(tx):
            rec = tx.run(
                graph_queries.UPDATE_MEMORY_VECTOR_STATUS,
                memory_id=memory_id,
                vector_status=vector_status,
                embedding_model=embedding_model,
            ).single()
            return rec is not None

        return self._db.execute_write(_work)

    def find_candidates_by_entity_and_properties(
        self,
        *,
        entity_id: str | None,
        normalized_name: str,
        properties: list[str],
        limit: int = 50,
    ) -> list[MemoryRecordResponse]:
        def _work(tx):
            rows = tx.run(
                phase4_queries.FIND_CANDIDATE_MEMORIES_BY_ENTITY_AND_PROPERTY,
                entity_id=entity_id,
                normalized_name=normalized_name,
                properties=properties,
                limit=limit,
            )
            return [decode_memory_record(r["m"], r["e"], r["s"], r["c"]) for r in rows]

        return self._db.execute_read(_work)

    def add_supporting_evidence(
        self, params: dict[str, Any]
    ) -> MemoryRecordResponse | None:
        def _work(tx):
            rec = tx.run(phase4_queries.RECORD_MERGE_SUPPORT, **params).single()
            if not rec:
                return None
            return decode_memory_record(rec["m"], rec["e"], rec["s"], rec["c"])

        return self._db.execute_write(_work)

    def correct_memory(
        self, params: dict[str, Any]
    ) -> tuple[MemoryRecordResponse, MemoryRecordResponse, MemoryEventResponse] | None:
        def _work(tx):
            rec = tx.run(phase4_queries.CORRECT_MEMORY_TRANSACTION, **params).single()
            if not rec:
                return None
            old_mem = decode_memory_record(rec["old"], rec["e"], rec["old_s"], rec["c"])
            new_mem = decode_memory_record(rec["new"], rec["e"], rec["new_s"], rec["c"])
            ev = decode_event_node(rec["ev_old"])
            return old_mem, new_mem, ev

        return self._db.execute_write(_work)
