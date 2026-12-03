"""Non-destructive canonical property/value migration utility with dry-run & audit events."""

import json
from typing import Any

from backend.database import graph_queries
from backend.database.neo4j_db import Neo4jDatabase
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.repositories._decoders import decode_memory_record
from backend.repositories.memory_repository import MemoryRepository
from backend.services.audit_service import AuditService
from backend.services.vector_index_service import VectorIndexService
from backend.utils.status_helpers import utc_now_iso


def migrate_canonical_properties(
    *,
    neo4j_db: Neo4jDatabase,
    memory_repo: MemoryRepository,
    audit_service: AuditService,
    vector_service: VectorIndexService | None = None,
    property_engine: PropertyNormalizationEngine | None = None,
    dry_run: bool = True,
) -> dict[str, Any]:
    """Inspect and optionally normalize non-canonical memory properties/values non-destructively."""
    engine = property_engine or PropertyNormalizationEngine()
    records, total = memory_repo.list_memories(limit=100, offset=0)
    all_records = list(records)
    offset = len(records)
    while len(all_records) < total:
        batch, _ = memory_repo.list_memories(limit=100, offset=offset)
        if not batch:
            break
        all_records.extend(batch)
        offset += len(batch)

    candidates: list[dict[str, Any]] = []
    migrated: list[dict[str, Any]] = []
    reindexed = 0

    for mem in all_records:
        if mem.status.value == "archived":
            continue
        norm_prop, norm_val, _ = engine.normalize_fact(
            mem.property,
            value=mem.value,
            raw_text=mem.raw_text,
        )
        target_prop = norm_prop or mem.property
        target_val = norm_val if norm_val is not None else mem.value
        if target_prop == mem.property and target_val == mem.value:
            continue

        diff = {
            "memory_id": mem.memory_id,
            "entity": mem.entity,
            "old_property": mem.property,
            "new_property": target_prop,
            "old_value": mem.value,
            "new_value": target_val,
        }
        candidates.append(diff)
        if dry_run:
            continue

        now_ts = utc_now_iso()
        next_meta = dict(mem.metadata)
        next_meta.setdefault("original_property", mem.property)
        next_meta.setdefault("original_value", mem.value)
        next_meta["canonical_migrated_at"] = now_ts

        params = {
            "memory_id": mem.memory_id,
            "property": target_prop,
            "value": target_val,
            "metadata_json": json.dumps(next_meta, sort_keys=True),
            "updated_at": now_ts,
            "event_id": audit_service.new_event_id(),
            "reason": "Non-destructive canonical property and value normalization",
            "previous_state_json": audit_service.serialize_state(
                {"property": mem.property, "value": mem.value}
            ),
            "new_state_json": audit_service.serialize_state(
                {"property": target_prop, "value": target_val}
            ),
        }

        def _migrate(tx, work_params=params):
            rec = tx.run(graph_queries.MIGRATE_MEMORY_PROPERTY_VALUE, **work_params).single()
            if not rec:
                return None
            return decode_memory_record(rec["m"], rec["e"], rec["s"], rec["c"])

        updated_mem = neo4j_db.execute_write(_migrate)
        if updated_mem is not None:
            migrated.append(diff)
            if vector_service is not None and vector_service.has_loaded_embeddings():
                idx_res = vector_service.index_memory_record(
                    updated_mem,
                    memory_repo=memory_repo,
                )
                if idx_res.get("indexed"):
                    reindexed += 1

    return {
        "dry_run": dry_run,
        "total_scanned": len(all_records),
        "candidates_count": len(candidates),
        "candidates": candidates,
        "migrated_count": len(migrated),
        "reindexed_count": reindexed,
    }
