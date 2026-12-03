"""Idempotent synthetic seed loader for MemoryMesh Phase 2 demonstration data.

Usage:
    python -m backend.scripts.seed_database
"""

import argparse
import json
from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.config import load_settings  # noqa: E402
from backend.database.chroma_db import ChromaDatabase  # noqa: E402
from backend.database.neo4j_db import Neo4jDatabase  # noqa: E402
from backend.database.schema_init import initialize_neo4j_schema  # noqa: E402
from backend.models.conflict import ConflictCreateRequest, ConflictStatus  # noqa: E402
from backend.models.context import build_context_identity, normalize_context_dict  # noqa: E402
from backend.models.entity import DependencyCreateRequest, EntityCreateRequest  # noqa: E402
from backend.models.memory import AuditAction, MemoryCreateRequest, MemoryStatus  # noqa: E402
from backend.models.source import SourceCategory, SourceCreateRequest  # noqa: E402
from backend.repositories.conflict_repository import ConflictRepository  # noqa: E402
from backend.repositories.entity_repository import EntityRepository  # noqa: E402
from backend.repositories.graph_repository import GraphRepository  # noqa: E402
from backend.repositories.memory_repository import MemoryRepository  # noqa: E402
from backend.repositories.source_repository import SourceRepository  # noqa: E402
from backend.services.audit_service import AuditService  # noqa: E402
from backend.services.entity_service import EntityService  # noqa: E402
from backend.services.graph_service import GraphService  # noqa: E402
from backend.services.source_service import SourceService  # noqa: E402
from backend.services.vector_index_service import VectorIndexService  # noqa: E402
from backend.utils.status_helpers import utc_now_iso  # noqa: E402

DEFAULT_DATASET_PATH = PROJECT_ROOT / "data" / "sample_memories.json"


def _create_supersedes_edge_if_missing(
    db: Neo4jDatabase,
    *,
    new_memory_id: str,
    old_memory_id: str,
    reason: str,
    audit: AuditService,
) -> bool:
    """Idempotently attach (new)-[:SUPERSEDES]->(old) without mutating existing records."""
    check_cypher = """
    MATCH (new:Memory {memory_id: $new_id})-[r:SUPERSEDES]->(old:Memory {memory_id: $old_id})
    RETURN count(r) > 0 AS exists
    """

    def _exists(tx):
        rec = tx.run(check_cypher, new_id=new_memory_id, old_id=old_memory_id).single()
        return bool(rec["exists"]) if rec else False

    if db.execute_read(_exists):
        return False

    now_ts = utc_now_iso()
    create_cypher = """
    MATCH (new:Memory {memory_id: $new_id})
    MATCH (old:Memory {memory_id: $old_id})
    CREATE (new)-[:SUPERSEDES {created_at: $now_ts, reason: $reason}]->(old)
    CREATE (ev:MemoryEvent {
        event_id: $event_id,
        action: 'SUPERSEDED',
        memory_id: old.memory_id,
        timestamp: $now_ts,
        reason: $reason,
        previous_status: old.status,
        new_status: old.status,
        previous_state_json: null,
        new_state_json: $new_state_json
    })
    CREATE (old)-[:HAS_EVENT]->(ev)
    RETURN new.memory_id AS new_id
    """

    def _create(tx):
        tx.run(
            create_cypher,
            new_id=new_memory_id,
            old_id=old_memory_id,
            now_ts=now_ts,
            reason=reason,
            event_id=audit.new_event_id(),
            new_state_json=audit.serialize_state({"superseded_by": new_memory_id}),
        ).consume()

    db.execute_write(_create)
    return True


def seed_dataset(
    *,
    neo4j_db: Neo4jDatabase,
    chroma_db: ChromaDatabase,
    dataset_path: Path = DEFAULT_DATASET_PATH,
) -> dict[str, Any]:
    """Load synthetic dataset idempotently into Neo4j without duplicating existing data."""
    payload = json.loads(dataset_path.read_text(encoding="utf-8"))

    initialize_neo4j_schema(neo4j_db, raise_on_unavailable=True)

    entity_repo = EntityRepository(neo4j_db)
    source_repo = SourceRepository(neo4j_db)
    memory_repo = MemoryRepository(neo4j_db)
    conflict_repo = ConflictRepository(neo4j_db)
    graph_repo = GraphRepository(neo4j_db)

    audit = AuditService(db=neo4j_db, memory_repo=memory_repo, graph_repo=graph_repo)
    vectors = VectorIndexService(chroma_db)
    entity_service = EntityService(entity_repo, audit_service=audit)
    source_service = SourceService(source_repo, memory_repo=memory_repo)
    graph_service = GraphService(
        graph_repo=graph_repo,
        conflict_repo=conflict_repo,
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        audit_service=audit,
        vector_service=vectors,
    )

    stats = {
        "sources_created": 0,
        "entities_created": 0,
        "dependencies_created": 0,
        "memories_created": 0,
        "supersedes_created": 0,
        "conflicts_created": 0,
    }

    for src in payload.get("sources", []):
        if source_repo.get_by_id(src["source_id"]) is None:
            source_service.create_source(
                SourceCreateRequest(
                    source_id=src["source_id"],
                    source_name=src["source_name"],
                    source_type=SourceCategory(src["source_type"]),
                    reliability_score=src.get("reliability_score"),
                    verified=bool(src.get("verified", False)),
                    description=src.get("description"),
                )
            )
            stats["sources_created"] += 1

    for ent in payload.get("entities", []):
        if entity_repo.get_by_id(ent["entity_id"]) is None:
            entity_service.create_entity(
                EntityCreateRequest(
                    entity_id=ent["entity_id"],
                    canonical_name=ent["canonical_name"],
                    entity_type=ent.get("entity_type", "concept"),
                    aliases=ent.get("aliases", []),
                    description=ent.get("description"),
                )
            )
            stats["entities_created"] += 1

    for dep in payload.get("dependencies", []):
        if not entity_repo.dependency_exists(
            dep["source_entity_id"], dep["target_entity_id"]
        ):
            entity_service.add_dependency(
                dep["source_entity_id"],
                DependencyCreateRequest(
                    target_entity_id=dep["target_entity_id"],
                    relationship_type=dep.get("relationship_type", "DEPENDS_ON"),
                    description=dep.get("description"),
                ),
            )
            stats["dependencies_created"] += 1

    for mem in payload.get("memories", []):
        if memory_repo.get_by_id(mem["memory_id"]) is not None:
            continue
        validated = MemoryCreateRequest(
            memory_id=mem["memory_id"],
            entity_id=mem.get("entity_id"),
            entity=mem["entity"],
            entity_type=mem.get("entity_type", "concept"),
            property=mem["property"],
            value=mem["value"],
            data_type=mem.get("data_type", "string"),
            context=mem.get("context", {}),
            raw_text=mem["raw_text"],
            source_id=mem["source_id"],
            confidence=mem.get("confidence"),
            valid_from=mem.get("valid_from"),
            valid_until=mem.get("valid_until"),
            status=MemoryStatus(mem.get("status", "current")),
            tags=mem.get("tags", []),
            metadata=mem.get("metadata", {}),
        )
        normalized_ctx = normalize_context_dict(validated.context)
        ctx_id, ctx_name, ctx_type, norm_key = build_context_identity(normalized_ctx)
        now_ts = utc_now_iso()
        memory_repo.create(
            {
                "memory_id": validated.memory_id,
                "entity_id": validated.entity_id,
                "source_id": validated.source_id,
                "context_id": ctx_id,
                "context_name": ctx_name,
                "context_type": ctx_type,
                "normalized_key": norm_key,
                "context_json": json.dumps(normalized_ctx, sort_keys=True),
                "context_description": f"Structured context ({ctx_name})",
                "property": validated.property,
                "value": validated.value,
                "data_type": validated.data_type,
                "raw_text": validated.raw_text,
                "confidence": validated.confidence,
                "status": validated.status.value,
                "valid_from": validated.valid_from,
                "valid_until": validated.valid_until,
                "event_time": validated.event_time,
                "temporal_expression": validated.temporal_expression,
                "temporal_precision": validated.temporal_precision,
                "assertion_type": validated.assertion_type,
                "previous_value": validated.previous_value,
                "analysis_id": validated.analysis_id,
                "recorded_at": now_ts,
                "updated_at": None,
                "version": int(mem.get("version", 1)),
                "tags": validated.tags,
                "metadata_json": json.dumps(validated.metadata, sort_keys=True),
                "vector_status": "pending_index",
                "embedding_model": None,
                "event_id": audit.new_event_id(),
                "event_action": AuditAction.CREATED.value,
                "event_reason": "Seeded from synthetic demonstration dataset",
                "new_state_json": audit.serialize_state(
                    {
                        "entity_id": validated.entity_id,
                        "property": validated.property,
                        "value": validated.value,
                        "status": validated.status.value,
                        "synthetic": True,
                    }
                ),
            }
        )
        stats["memories_created"] += 1

    for sup in payload.get("supersedes", []):
        if _create_supersedes_edge_if_missing(
            neo4j_db,
            new_memory_id=sup["new_memory_id"],
            old_memory_id=sup["old_memory_id"],
            reason=sup.get("reason", "Synthetic version transition"),
            audit=audit,
        ):
            stats["supersedes_created"] += 1

    for cnf in payload.get("conflicts", []):
        if conflict_repo.get_by_id(cnf["conflict_id"]) is None:
            graph_service.register_conflict(
                ConflictCreateRequest(
                    conflict_id=cnf["conflict_id"],
                    existing_memory_id=cnf["existing_memory_id"],
                    incoming_memory_id=cnf["incoming_memory_id"],
                    conflict_type=cnf.get("conflict_type", "contradiction"),
                    description=cnf["description"],
                    status=ConflictStatus(cnf.get("status", "open")),
                    resolution=cnf.get("resolution"),
                    mark_incoming_disputed=False,
                )
            )
            stats["conflicts_created"] += 1

    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed MemoryMesh with synthetic sample data.")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET_PATH,
        help="Path to JSON dataset file.",
    )
    parser.add_argument(
        "--allow-production",
        action="store_true",
        help="Allow running seed script even when APP_ENV=production.",
    )
    args = parser.parse_args()

    settings = load_settings()
    if settings.app_env == "production" and not args.allow_production:
        print(
            "Refusing to seed synthetic data into APP_ENV=production without --allow-production.",
            file=sys.stderr,
        )
        return 1

    neo4j_db = Neo4jDatabase(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        database=settings.neo4j_database,
    )
    chroma_db = ChromaDatabase(persist_directory=settings.chroma_path)
    neo4j_db.initialize()
    chroma_db.initialize()

    try:
        result = seed_dataset(
            neo4j_db=neo4j_db,
            chroma_db=chroma_db,
            dataset_path=args.dataset,
        )
        print("Seed completed:", json.dumps(result, indent=2))
        return 0
    finally:
        neo4j_db.close()
        chroma_db.close()


if __name__ == "__main__":
    raise SystemExit(main())
