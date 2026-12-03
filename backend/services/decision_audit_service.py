"""Audit logging helper for Phase 4 reasoning decisions, dependency impacts, and conflict resolutions."""

from typing import Any

from backend.database import graph_queries
from backend.database.neo4j_db import Neo4jDatabase
from backend.models.memory import AuditAction, MemoryEventResponse
from backend.repositories._decoders import decode_event_node
from backend.services.audit_service import AuditService
from backend.utils.status_helpers import utc_now_iso


class DecisionAuditService:
    """Persists Phase 4 MemoryEvent audit logs across Neo4j and in-memory test stores."""

    def __init__(
        self,
        *,
        audit_service: AuditService,
        neo4j_db: Neo4jDatabase | None = None,
    ) -> None:
        self._audit = audit_service
        self._db = neo4j_db

    def record_event(
        self,
        *,
        action: AuditAction,
        target_id: str,
        reason: str,
        previous_status: str | None = None,
        new_status: str | None = None,
        previous_state: dict[str, Any] | None = None,
        new_state: dict[str, Any] | None = None,
    ) -> MemoryEventResponse | None:
        """Persist a structured standalone MemoryEvent cleanly in Neo4j or FakeAuditService."""
        event_id = self._audit.new_event_id()
        timestamp = utc_now_iso()

        # In-memory test harness compatibility when Neo4j driver is absent
        fake_state = getattr(self._audit, "state", None)
        if fake_state is not None and hasattr(fake_state, "events"):
            ev = MemoryEventResponse(
                event_id=event_id,
                action=action.value,
                memory_id=target_id,
                timestamp=timestamp,
                reason=reason,
                previous_status=previous_status,
                new_status=new_status,
                previous_state=previous_state,
                new_state=new_state,
            )
            fake_state.events.append(ev)
            return ev

        if self._db is None:
            return None

        prev_json = self._audit.serialize_state(previous_state)
        new_json = self._audit.serialize_state(new_state)

        def _work(tx: Any) -> MemoryEventResponse | None:
            rec = tx.run(
                graph_queries.CREATE_STANDALONE_EVENT,
                event_id=event_id,
                action=action.value,
                target_id=target_id,
                timestamp=timestamp,
                reason=reason,
                previous_status=previous_status,
                new_status=new_status,
                previous_state_json=prev_json,
                new_state_json=new_json,
            ).single()
            return decode_event_node(rec["ev"]) if rec else None

        try:
            return self._db.execute_write(_work)
        except Exception:
            # Never fail a read-only reasoning evaluation if Neo4j audit logging encounters a transient error
            return None
