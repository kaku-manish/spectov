"""Audit logging helper service for transactional MemoryEvent tracking."""

import json
from typing import Any
from uuid import uuid4

from backend.database import graph_queries
from backend.database.neo4j_db import Neo4jDatabase
from backend.models.memory import AuditAction, MemoryEventResponse
from backend.repositories._decoders import decode_event_node
from backend.repositories.graph_repository import GraphRepository
from backend.repositories.memory_repository import MemoryRepository
from backend.utils.status_helpers import utc_now_iso


class AuditService:
    """Builds and retrieves structured MemoryEvent audit records."""

    def __init__(
        self,
        *,
        db: Neo4jDatabase | None = None,
        memory_repo: MemoryRepository | None = None,
        graph_repo: GraphRepository | None = None,
    ) -> None:
        self._db = db
        self._memory_repo = memory_repo
        self._graph_repo = graph_repo

    @staticmethod
    def new_event_id() -> str:
        """Generate a unique MemoryEvent identifier."""
        return f"EVT-{uuid4().hex[:12].upper()}"

    @staticmethod
    def serialize_state(state: dict[str, Any] | None) -> str | None:
        """Serialize a state snapshot dict deterministically for Neo4j storage."""
        if state is None:
            return None
        return json.dumps(state, sort_keys=True, default=str)

    def record_relationship_event(
        self,
        *,
        target_id: str,
        reason: str,
        new_state: dict[str, Any],
    ) -> MemoryEventResponse | None:
        """Persist a RELATIONSHIP_CREATED event (e.g. for entity dependency links)."""
        if self._db is None:
            return None
        event_id = self.new_event_id()
        timestamp = utc_now_iso()
        new_state_json = self.serialize_state(new_state)

        def _work(tx):
            rec = tx.run(
                graph_queries.CREATE_STANDALONE_EVENT,
                event_id=event_id,
                action=AuditAction.RELATIONSHIP_CREATED.value,
                target_id=target_id,
                timestamp=timestamp,
                reason=reason,
                previous_status=None,
                new_status=None,
                previous_state_json=None,
                new_state_json=new_state_json,
            ).single()
            return decode_event_node(rec["ev"]) if rec else None

        return self._db.execute_write(_work)

    def get_memory_events(self, memory_id: str) -> list[MemoryEventResponse]:
        """Return chronological audit events attached to a specific memory."""
        if self._memory_repo is None:
            return []
        return self._memory_repo.get_events(memory_id)

    def get_recent_events(self, limit: int = 15) -> list[MemoryEventResponse]:
        """Return recent audit events across the memory graph."""
        if self._graph_repo is None:
            return []
        return self._graph_repo.get_recent_events(limit=limit)
