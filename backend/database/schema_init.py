"""Idempotent Neo4j constraint and index initialization for MemoryMesh Phase 2."""

from typing import Any

from backend.database.neo4j_db import Neo4jDatabase
from backend.utils.exceptions import ServiceUnavailableError
from backend.utils.logger import get_logger

logger = get_logger("schema_init")

UNIQUENESS_CONSTRAINTS: tuple[str, ...] = (
    "CREATE CONSTRAINT entity_id_unique IF NOT EXISTS FOR (e:Entity) REQUIRE e.entity_id IS UNIQUE",
    "CREATE CONSTRAINT memory_id_unique IF NOT EXISTS FOR (m:Memory) REQUIRE m.memory_id IS UNIQUE",
    "CREATE CONSTRAINT source_id_unique IF NOT EXISTS FOR (s:Source) REQUIRE s.source_id IS UNIQUE",
    "CREATE CONSTRAINT context_id_unique IF NOT EXISTS FOR (c:Context) REQUIRE c.context_id IS UNIQUE",
    "CREATE CONSTRAINT conflict_id_unique IF NOT EXISTS FOR (cf:Conflict) REQUIRE cf.conflict_id IS UNIQUE",
    "CREATE CONSTRAINT event_id_unique IF NOT EXISTS FOR (ev:MemoryEvent) REQUIRE ev.event_id IS UNIQUE",
    "CREATE CONSTRAINT decision_id_unique IF NOT EXISTS FOR (d:MemoryDecision) REQUIRE d.decision_id IS UNIQUE",
)

PROPERTY_INDEXES: tuple[str, ...] = (
    "CREATE INDEX entity_canonical_name_idx IF NOT EXISTS FOR (e:Entity) ON (e.canonical_name)",
    "CREATE INDEX entity_normalized_name_idx IF NOT EXISTS FOR (e:Entity) ON (e.normalized_name)",
    "CREATE INDEX memory_status_idx IF NOT EXISTS FOR (m:Memory) ON (m.status)",
    "CREATE INDEX memory_property_idx IF NOT EXISTS FOR (m:Memory) ON (m.property)",
    "CREATE INDEX memory_valid_from_idx IF NOT EXISTS FOR (m:Memory) ON (m.valid_from)",
    "CREATE INDEX memory_valid_until_idx IF NOT EXISTS FOR (m:Memory) ON (m.valid_until)",
    "CREATE INDEX memory_recorded_at_idx IF NOT EXISTS FOR (m:Memory) ON (m.recorded_at)",
    "CREATE INDEX context_normalized_key_idx IF NOT EXISTS FOR (c:Context) ON (c.normalized_key)",
    "CREATE INDEX source_type_idx IF NOT EXISTS FOR (s:Source) ON (s.source_type)",
    "CREATE INDEX conflict_status_idx IF NOT EXISTS FOR (cf:Conflict) ON (cf.status)",
    "CREATE INDEX event_memory_id_idx IF NOT EXISTS FOR (ev:MemoryEvent) ON (ev.memory_id)",
    "CREATE INDEX event_timestamp_idx IF NOT EXISTS FOR (ev:MemoryEvent) ON (ev.timestamp)",
    "CREATE INDEX decision_action_idx IF NOT EXISTS FOR (d:MemoryDecision) ON (d.recommended_action)",
    "CREATE INDEX decision_created_at_idx IF NOT EXISTS FOR (d:MemoryDecision) ON (d.created_at)",
    "CREATE INDEX decision_status_idx IF NOT EXISTS FOR (d:MemoryDecision) ON (d.execution_status)",
)


def initialize_neo4j_schema(
    neo4j_db: Neo4jDatabase,
    *,
    raise_on_unavailable: bool = False,
) -> dict[str, Any]:
    """Create Neo4j uniqueness constraints and indexes idempotently without deleting data."""
    if not neo4j_db.is_configured:
        msg = "Neo4j is not configured; schema initialization skipped."
        logger.info(msg)
        if raise_on_unavailable:
            raise ServiceUnavailableError(msg)
        return {
            "initialized": False,
            "constraints_applied": 0,
            "indexes_applied": 0,
            "message": msg,
        }

    try:
        for stmt in UNIQUENESS_CONSTRAINTS:
            neo4j_db.run_schema_statement(stmt)
        for stmt in PROPERTY_INDEXES:
            neo4j_db.run_schema_statement(stmt)
        logger.info(
            "Neo4j Phase 2 schema initialized",
            extra={
                "constraints": len(UNIQUENESS_CONSTRAINTS),
                "indexes": len(PROPERTY_INDEXES),
            },
        )
        return {
            "initialized": True,
            "constraints_applied": len(UNIQUENESS_CONSTRAINTS),
            "indexes_applied": len(PROPERTY_INDEXES),
            "message": "Neo4j constraints and indexes ensured idempotently.",
        }
    except ServiceUnavailableError:
        if raise_on_unavailable:
            raise
        logger.warning("Neo4j unavailable during startup schema initialization")
        return {
            "initialized": False,
            "constraints_applied": 0,
            "indexes_applied": 0,
            "message": "Neo4j unavailable; schema initialization skipped.",
        }
    except Exception as exc:
        logger.warning(
            "Neo4j schema initialization deferred",
            extra={"error": str(exc)},
        )
        if raise_on_unavailable:
            raise
        return {
            "initialized": False,
            "constraints_applied": 0,
            "indexes_applied": 0,
            "message": f"Neo4j schema initialization deferred: {exc}",
        }
