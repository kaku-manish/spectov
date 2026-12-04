"""Database integrity audit, safe snapshot backup, and isolated restore verification.

Usage:
    python -m backend.scripts.backup_restore verify --offline-sample data/sample_memories.json
    python -m backend.scripts.backup_restore backup --output backups/memorymesh_backup.json --fallback-sample data/sample_memories.json
    python -m backend.scripts.backup_restore restore-isolated --input data/local_demo_backup.json --target-chroma-dir backups/isolated_restore_check
"""

from __future__ import annotations

import argparse
from contextlib import suppress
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
from backend.models.conflict import ConflictCreateRequest, ConflictStatus  # noqa: E402
from backend.models.context import build_context_identity, normalize_context_dict  # noqa: E402
from backend.models.entity import DependencyCreateRequest, EntityCreateRequest  # noqa: E402
from backend.models.memory import AuditAction, MemoryCreateRequest, MemoryStatus  # noqa: E402
from backend.models.source import SourceCategory, SourceCreateRequest  # noqa: E402
from backend.repositories.conflict_repository import ConflictRepository  # noqa: E402
from backend.repositories.decision_repository import DecisionRepository  # noqa: E402
from backend.repositories.entity_repository import EntityRepository  # noqa: E402
from backend.repositories.memory_repository import MemoryRepository  # noqa: E402
from backend.repositories.source_repository import SourceRepository  # noqa: E402
from backend.scripts.phase7_common import build_isolated_stack, get_shared_embeddings  # noqa: E402
from backend.services.audit_service import AuditService  # noqa: E402
from backend.services.vector_index_service import VectorIndexService  # noqa: E402
from backend.tests.in_memory_store import FakeAuditService, InMemoryGraphState  # noqa: E402
from backend.utils.exceptions import ValidationDomainError  # noqa: E402
from backend.utils.status_helpers import utc_now_iso  # noqa: E402

DEFAULT_SAMPLE_PATH = PROJECT_ROOT / "data" / "sample_memories.json"
DEFAULT_LOCAL_BACKUP_PATH = PROJECT_ROOT / "data" / "local_demo_backup.json"


def seed_isolated_from_sample(
    stack: dict[str, Any],
    sample_path: Path = DEFAULT_SAMPLE_PATH,
) -> dict[str, int]:
    """Populate an isolated stack cleanly from a synthetic sample JSON file."""
    payload = json.loads(sample_path.read_text(encoding="utf-8"))
    entity_svc = stack["entity_service"]
    source_svc = stack["source_service"]
    memory_repo = stack["memory_repo"]
    graph_svc = stack["graph_service"]
    audit = FakeAuditService(stack["state"])
    vectors = stack["vector_service"]

    counts = {
        "sources": 0,
        "entities": 0,
        "dependencies": 0,
        "memories": 0,
        "supersedes": 0,
        "conflicts": 0,
    }

    for src in payload.get("sources", []):
        if stack["source_repo"].get_by_id(src["source_id"]) is None:
            source_svc.create_source(
                SourceCreateRequest(
                    source_id=src["source_id"],
                    source_name=src["source_name"],
                    source_type=SourceCategory(src["source_type"]),
                    reliability_score=src.get("reliability_score"),
                    verified=bool(src.get("verified", False)),
                    description=src.get("description"),
                )
            )
            counts["sources"] += 1

    for ent in payload.get("entities", []):
        if stack["entity_repo"].get_by_id(ent["entity_id"]) is None:
            entity_svc.create_entity(
                EntityCreateRequest(
                    entity_id=ent["entity_id"],
                    canonical_name=ent["canonical_name"],
                    entity_type=ent.get("entity_type", "concept"),
                    aliases=ent.get("aliases", []),
                    description=ent.get("description"),
                )
            )
            counts["entities"] += 1

    for dep in payload.get("dependencies", []):
        if not stack["entity_repo"].dependency_exists(
            dep["source_entity_id"], dep["target_entity_id"]
        ):
            entity_svc.add_dependency(
                dep["source_entity_id"],
                DependencyCreateRequest(
                    target_entity_id=dep["target_entity_id"],
                    relationship_type=dep.get("relationship_type", "DEPENDS_ON"),
                    description=dep.get("description"),
                ),
            )
            counts["dependencies"] += 1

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
        created = memory_repo.create(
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
                "event_reason": "Seeded into isolated backup verification stack",
                "new_state_json": audit.serialize_state(
                    {
                        "entity_id": validated.entity_id,
                        "property": validated.property,
                        "value": validated.value,
                        "status": validated.status.value,
                    }
                ),
            }
        )
        if created.status != MemoryStatus.ARCHIVED:
            vectors.index_memory_record(created, memory_repo=memory_repo)
        counts["memories"] += 1

    for sup in payload.get("supersedes", []):
        pair = (sup["new_memory_id"], sup["old_memory_id"])
        if pair not in stack["state"].supersedes:
            stack["state"].supersedes.append(pair)
            counts["supersedes"] += 1

    for cnf in payload.get("conflicts", []):
        if stack["conflict_repo"].get_by_id(cnf["conflict_id"]) is None:
            graph_svc.register_conflict(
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
            counts["conflicts"] += 1

    return counts


def verify_graph_and_vector_integrity(
    *,
    memory_repo: MemoryRepository,
    entity_repo: EntityRepository,
    source_repo: SourceRepository,
    conflict_repo: ConflictRepository,
    vector_service: VectorIndexService,
    decision_repo: DecisionRepository | None = None,
    state: InMemoryGraphState | None = None,
) -> dict[str, Any]:
    """Run non-destructive graph integrity, provenance, historical, and Chroma index checks."""
    all_memories, total_mem = memory_repo.list_memories(limit=10000, offset=0)
    entities, total_ent = entity_repo.list_entities(limit=10000, offset=0)
    sources = source_repo.list_sources()
    conflicts, _ = conflict_repo.list_conflicts(limit=10000)
    decisions, _ = decision_repo.list_decisions(limit=10000, offset=0) if decision_repo else ([], 0)

    source_ids = {s.source_id for s in sources}
    entity_ids = {e.entity_id for e in entities}

    missing_source_refs = [m.memory_id for m in all_memories if m.source_id not in source_ids]
    missing_entity_refs = [m.memory_id for m in all_memories if m.entity_id not in entity_ids]
    historical_without_end = [
        m.memory_id
        for m in all_memories
        if m.status == MemoryStatus.HISTORICAL and not m.valid_until
    ]
    reconciliation = vector_service.reconcile(memory_repo)
    in_sync = (
        reconciliation.get("pending_index_count", 0) == 0
        and reconciliation.get("failed_index_count", 0) == 0
        and reconciliation.get("missing_in_chroma_count", 0) == 0
        and reconciliation.get("stale_in_chroma_count", 0) == 0
        and reconciliation.get("orphaned_in_chroma_count", 0) == 0
    )

    status_counts: dict[str, int] = {}
    for mem in all_memories:
        status_counts[mem.status.value] = status_counts.get(mem.status.value, 0) + 1

    archived_ids = {m.memory_id for m in all_memories if m.status == MemoryStatus.ARCHIVED}
    vector_stats = vector_service._chroma.get_collection_stats() if vector_service._chroma else {}

    ok = (
        len(missing_source_refs) == 0
        and len(missing_entity_refs) == 0
        and in_sync
    )

    return {
        "integrity_passed": bool(ok),
        "checked_at": utc_now_iso(),
        "counts": {
            "entities": total_ent,
            "sources": len(sources),
            "memories": total_mem,
            "conflicts": len(conflicts),
            "decisions": len(decisions),
            "events": len(state.events) if state is not None else None,
            "supersedes": len(state.supersedes) if state is not None else None,
            "by_status": status_counts,
        },
        "checks": {
            "missing_source_provenance_ids": missing_source_refs,
            "missing_entity_ref_ids": missing_entity_refs,
            "historical_without_valid_until_ids": historical_without_end,
            "archived_memory_count": len(archived_ids),
            "vector_reconciliation": reconciliation,
            "vector_collection_stats": vector_stats,
        },
    }


def export_state_backup(
    *,
    source_mode: str,
    memory_repo: MemoryRepository,
    entity_repo: EntityRepository,
    source_repo: SourceRepository,
    conflict_repo: ConflictRepository,
    vector_service: VectorIndexService,
    decision_repo: DecisionRepository | None = None,
    state: InMemoryGraphState | None = None,
    output_path: Path,
) -> dict[str, Any]:
    """Export authoritative graph and vector index metadata to a non-secret JSON snapshot."""
    entities, _ = entity_repo.list_entities(limit=10000, offset=0)
    sources = source_repo.list_sources()
    memories, _ = memory_repo.list_memories(limit=10000, offset=0)
    conflicts, _ = conflict_repo.list_conflicts(limit=10000)
    decisions, _ = decision_repo.list_decisions(limit=10000, offset=0) if decision_repo else ([], 0)

    dependencies: list[dict[str, Any]] = []
    if state is not None:
        dependencies = list(state.dependencies)
    else:
        seen_dep: set[tuple[str, str]] = set()
        for ent in entities:
            dep_info = entity_repo.get_dependencies(ent.entity_id)
            for target in dep_info.depends_on:
                key = (ent.entity_id, target.entity_id)
                if key not in seen_dep:
                    seen_dep.add(key)
                    dependencies.append(
                        {
                            "source_entity_id": ent.entity_id,
                            "target_entity_id": target.entity_id,
                            "relationship_type": "DEPENDS_ON",
                            "description": target.description,
                        }
                    )

    supersedes_pairs: list[dict[str, str]] = []
    if state is not None:
        for new_id, old_id in state.supersedes:
            supersedes_pairs.append({"new_memory_id": new_id, "old_memory_id": old_id})

    events_dump: list[dict[str, Any]] = []
    if state is not None:
        events_dump = [ev.model_dump() for ev in state.events]

    integrity = verify_graph_and_vector_integrity(
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        source_repo=source_repo,
        conflict_repo=conflict_repo,
        vector_service=vector_service,
        decision_repo=decision_repo,
        state=state,
    )

    backup_payload = {
        "schema_version": "1.0",
        "project": "MemoryMesh",
        "source_mode": source_mode,
        "exported_at": utc_now_iso(),
        "includes_credentials": False,
        "integrity_at_export": integrity,
        "sources": [s.model_dump() for s in sources],
        "entities": [e.model_dump() for e in entities],
        "dependencies": dependencies,
        "memories": [m.model_dump() for m in memories],
        "supersedes": supersedes_pairs,
        "conflicts": [c.model_dump() for c in conflicts],
        "decisions": [d.model_dump() for d in decisions],
        "events": events_dump,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(backup_payload, indent=2, default=str), encoding="utf-8")
    return {
        "output_path": str(output_path),
        "source_mode": source_mode,
        "counts": {
            "sources": len(sources),
            "entities": len(entities),
            "dependencies": len(dependencies),
            "memories": len(memories),
            "supersedes": len(supersedes_pairs),
            "conflicts": len(conflicts),
            "decisions": len(decisions),
            "events": len(events_dump),
        },
        "integrity_passed": integrity["integrity_passed"],
    }


def restore_to_isolated_storage(
    *,
    backup_path: Path,
    target_chroma_dir: Path,
    embedding_service=None,
) -> dict[str, Any]:
    """Restore a JSON backup strictly into isolated storage without touching main DB paths."""
    settings = load_settings()
    resolved_target = target_chroma_dir.resolve()
    resolved_main = settings.chroma_path.resolve()
    if resolved_target == resolved_main or resolved_main in resolved_target.parents:
        raise ValidationDomainError(
            "Refusing isolated restore inside configured primary CHROMA_PATH. Pass a dedicated isolated/temp path."
        )

    payload = json.loads(backup_path.read_text(encoding="utf-8"))
    emb = embedding_service or get_shared_embeddings()
    resolved_target.mkdir(parents=True, exist_ok=True)

    chroma = ChromaDatabase(persist_directory=resolved_target)
    chroma.initialize()
    state = InMemoryGraphState()

    from backend.tests.in_memory_store import (
        FakeAuditService,
        FakeConflictRepository,
        FakeDecisionRepository,
        FakeEntityRepository,
        FakeGraphRepository,
        FakeMemoryRepository,
        FakeSourceRepository,
    )
    from backend.services.entity_service import EntityService
    from backend.services.graph_service import GraphService
    from backend.services.source_service import SourceService

    entity_repo = FakeEntityRepository(state)
    source_repo = FakeSourceRepository(state)
    memory_repo = FakeMemoryRepository(state)
    conflict_repo = FakeConflictRepository(state)
    decision_repo = FakeDecisionRepository(state)
    graph_repo = FakeGraphRepository(state, memory_repo)
    audit = FakeAuditService(state)
    vectors = VectorIndexService(chroma, embedding_service=emb)
    entity_svc = EntityService(entity_repo, audit_service=audit)
    source_svc = SourceService(source_repo, memory_repo=memory_repo)
    graph_svc = GraphService(
        graph_repo=graph_repo,
        conflict_repo=conflict_repo,
        memory_repo=memory_repo,
        entity_repo=entity_repo,
        audit_service=audit,
        vector_service=vectors,
    )

    try:
        for src in payload.get("sources", []):
            source_svc.create_source(
                SourceCreateRequest(
                    source_id=src["source_id"],
                    source_name=src["source_name"],
                    source_type=SourceCategory(src["source_type"]),
                    reliability_score=src.get("reliability_score"),
                    verified=bool(src.get("verified", False)),
                    description=src.get("description"),
                )
            )
        for ent in payload.get("entities", []):
            entity_svc.create_entity(
                EntityCreateRequest(
                    entity_id=ent["entity_id"],
                    canonical_name=ent["canonical_name"],
                    entity_type=ent.get("entity_type", "concept"),
                    aliases=ent.get("aliases", []),
                    description=ent.get("description"),
                )
            )
        for dep in payload.get("dependencies", []):
            entity_svc.add_dependency(
                dep["source_entity_id"],
                DependencyCreateRequest(
                    target_entity_id=dep["target_entity_id"],
                    relationship_type=dep.get("relationship_type", "DEPENDS_ON"),
                    description=dep.get("description"),
                ),
            )
        for mem in payload.get("memories", []):
            ctx_dict = normalize_context_dict(mem.get("context") or {})
            ctx_id, ctx_name, ctx_type, norm_key = build_context_identity(ctx_dict)
            created = memory_repo.create(
                {
                    "memory_id": mem["memory_id"],
                    "entity_id": mem["entity_id"],
                    "source_id": mem["source_id"],
                    "context_id": ctx_id,
                    "context_name": ctx_name,
                    "context_type": ctx_type,
                    "normalized_key": norm_key,
                    "context_json": json.dumps(ctx_dict, sort_keys=True),
                    "context_description": f"Restored context ({ctx_name})",
                    "property": mem["property"],
                    "value": mem["value"],
                    "data_type": mem.get("data_type", "string"),
                    "raw_text": mem["raw_text"],
                    "confidence": mem.get("confidence", 0.75),
                    "status": mem.get("status", "current"),
                    "valid_from": mem.get("valid_from"),
                    "valid_until": mem.get("valid_until"),
                    "event_time": mem.get("event_time"),
                    "temporal_expression": mem.get("temporal_expression"),
                    "temporal_precision": mem.get("temporal_precision"),
                    "assertion_type": mem.get("assertion_type", "affirmed"),
                    "previous_value": mem.get("previous_value"),
                    "analysis_id": mem.get("analysis_id"),
                    "recorded_at": mem.get("recorded_at") or utc_now_iso(),
                    "updated_at": mem.get("updated_at"),
                    "version": int(mem.get("version", 1)),
                    "tags": mem.get("tags", []),
                    "metadata_json": json.dumps(mem.get("metadata") or {}, sort_keys=True),
                    "vector_status": "pending_index",
                    "embedding_model": None,
                    "event_id": audit.new_event_id(),
                    "event_action": AuditAction.CREATED.value,
                    "event_reason": "Restored from isolated backup archive",
                    "new_state_json": audit.serialize_state({"restored_from": backup_path.name}),
                }
            )
            if created.status != MemoryStatus.ARCHIVED:
                vectors.index_memory_record(created, memory_repo=memory_repo)

        for sup in payload.get("supersedes", []):
            pair = (sup["new_memory_id"], sup["old_memory_id"])
            if pair not in state.supersedes:
                state.supersedes.append(pair)

        for cnf in payload.get("conflicts", []):
            graph_svc.register_conflict(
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

        integrity = verify_graph_and_vector_integrity(
            memory_repo=memory_repo,
            entity_repo=entity_repo,
            source_repo=source_repo,
            conflict_repo=conflict_repo,
            vector_service=vectors,
            decision_repo=decision_repo,
            state=state,
        )
        matched = (
            integrity["counts"]["sources"] == len(payload.get("sources", []))
            and integrity["counts"]["entities"] == len(payload.get("entities", []))
            and integrity["counts"]["memories"] == len(payload.get("memories", []))
            and integrity["counts"]["conflicts"] == len(payload.get("conflicts", []))
            and integrity["integrity_passed"]
        )
        return {
            "restore_mode": "isolated",
            "target_chroma_dir": str(resolved_target),
            "count_parity_verified": bool(matched),
            "integrity": integrity,
        }
    finally:
        with suppress(Exception):
            chroma.close()


def _try_live_backup_or_fallback(
    *,
    output_path: Path,
    fallback_sample: Path | None,
) -> dict[str, Any]:
    settings = load_settings()
    neo4j_db = Neo4jDatabase(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        database=settings.neo4j_database,
    )
    neo4j_db.initialize()
    emb = get_shared_embeddings()
    try:
        status = neo4j_db.check_connection()
        if status.available:
            chroma = ChromaDatabase(persist_directory=settings.chroma_path)
            chroma.initialize()
            try:
                return export_state_backup(
                    source_mode="live_neo4j",
                    memory_repo=MemoryRepository(neo4j_db),
                    entity_repo=EntityRepository(neo4j_db),
                    source_repo=SourceRepository(neo4j_db),
                    conflict_repo=ConflictRepository(neo4j_db),
                    decision_repo=DecisionRepository(neo4j_db),
                    vector_service=VectorIndexService(chroma, embedding_service=emb),
                    state=None,
                    output_path=output_path,
                )
            finally:
                chroma.close()
    finally:
        neo4j_db.close()

    if fallback_sample is None or not fallback_sample.exists():
        raise RuntimeError(
            "Neo4j is unreachable and no --fallback-sample dataset was supplied."
        )

    stack = build_isolated_stack(embedding_service=emb)
    try:
        seed_isolated_from_sample(stack, sample_path=fallback_sample)
        return export_state_backup(
            source_mode=f"offline_sample_fallback:{fallback_sample.name}",
            memory_repo=stack["memory_repo"],
            entity_repo=stack["entity_repo"],
            source_repo=stack["source_repo"],
            conflict_repo=stack["conflict_repo"],
            decision_repo=stack["decision_repo"],
            vector_service=stack["vector_service"],
            state=stack["state"],
            output_path=output_path,
        )
    finally:
        stack["cleanup"]()


def main() -> int:
    parser = argparse.ArgumentParser(description="MemoryMesh safe backup, restore & integrity verification.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_verify = sub.add_parser("verify", help="Verify live or sample database & vector index integrity.")
    p_verify.add_argument("--offline-sample", type=Path, default=None)

    p_backup = sub.add_parser("backup", help="Export authoritative graph snapshot to JSON.")
    p_backup.add_argument("--output", type=Path, required=True)
    p_backup.add_argument("--fallback-sample", type=Path, default=DEFAULT_SAMPLE_PATH)

    p_restore = sub.add_parser("restore-isolated", help="Verify restore into isolated storage without touching main DB.")
    p_restore.add_argument("--input", type=Path, required=True)
    p_restore.add_argument("--target-chroma-dir", type=Path, required=True)

    args = parser.parse_args()

    if args.command == "verify":
        if args.offline_sample is not None:
            stack = build_isolated_stack(embedding_service=get_shared_embeddings())
            try:
                seed_isolated_from_sample(stack, sample_path=args.offline_sample)
                rep = verify_graph_and_vector_integrity(
                    memory_repo=stack["memory_repo"],
                    entity_repo=stack["entity_repo"],
                    source_repo=stack["source_repo"],
                    conflict_repo=stack["conflict_repo"],
                    decision_repo=stack["decision_repo"],
                    vector_service=stack["vector_service"],
                    state=stack["state"],
                )
                rep["source_mode"] = f"offline_sample:{args.offline_sample.name}"
                print(json.dumps(rep, indent=2))
                return 0 if rep["integrity_passed"] else 1
            finally:
                stack["cleanup"]()
        settings = load_settings()
        neo4j_db = Neo4jDatabase(
            uri=settings.neo4j_uri,
            username=settings.neo4j_username,
            password=settings.neo4j_password,
            database=settings.neo4j_database,
        )
        chroma = ChromaDatabase(persist_directory=settings.chroma_path)
        neo4j_db.initialize()
        chroma.initialize()
        try:
            st = neo4j_db.check_connection()
            if not st.available:
                print(json.dumps({"integrity_passed": False, "neo4j_status": st.model_dump()}, indent=2))
                return 2
            rep = verify_graph_and_vector_integrity(
                memory_repo=MemoryRepository(neo4j_db),
                entity_repo=EntityRepository(neo4j_db),
                source_repo=SourceRepository(neo4j_db),
                conflict_repo=ConflictRepository(neo4j_db),
                decision_repo=DecisionRepository(neo4j_db),
                vector_service=VectorIndexService(chroma, embedding_service=get_shared_embeddings()),
            )
            rep["source_mode"] = "live_neo4j"
            print(json.dumps(rep, indent=2))
            return 0 if rep["integrity_passed"] else 1
        finally:
            neo4j_db.close()
            chroma.close()

    if args.command == "backup":
        res = _try_live_backup_or_fallback(
            output_path=args.output,
            fallback_sample=args.fallback_sample,
        )
        print(json.dumps(res, indent=2))
        return 0 if res.get("integrity_passed") else 1

    if args.command == "restore-isolated":
        res = restore_to_isolated_storage(
            backup_path=args.input,
            target_chroma_dir=args.target_chroma_dir,
        )
        print(json.dumps(res, indent=2))
        return 0 if res.get("count_parity_verified") else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
