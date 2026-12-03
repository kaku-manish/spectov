"""Deterministic in-memory fake repositories for isolated Phase 2 unit and API tests."""

from dataclasses import dataclass, field
import json
from typing import Any

from backend.models.conflict import ConflictResponse, ConflictStatus
from backend.models.context import build_context_identity, normalize_context_dict
from backend.models.decision import DecisionOperation, MemoryDecisionResponse
from backend.models.entity import (
    DependencyItemResponse,
    EntityDependenciesResponse,
    EntityResponse,
    normalize_entity_name,
)
from backend.models.memory import (
    MemoryEventResponse,
    MemoryRecordResponse,
    MemoryStatus,
)
from backend.models.relationship import (
    DashboardCounts,
    GraphEdgeResponse,
    GraphNodeResponse,
    GraphResponse,
)
from backend.models.source import SourceResponse
from backend.services.audit_service import AuditService
from backend.utils.status_helpers import utc_now_iso


@dataclass
class InMemoryGraphState:
    """Shared state across fake repositories to test persistence across app restarts."""

    entities: dict[str, dict[str, Any]] = field(default_factory=dict)
    sources: dict[str, dict[str, Any]] = field(default_factory=dict)
    contexts: dict[str, dict[str, Any]] = field(default_factory=dict)
    memories: dict[str, dict[str, Any]] = field(default_factory=dict)
    conflicts: dict[str, dict[str, Any]] = field(default_factory=dict)
    decisions: dict[str, dict[str, Any]] = field(default_factory=dict)
    dependencies: list[dict[str, Any]] = field(default_factory=list)
    supersedes: list[tuple[str, str]] = field(default_factory=list)
    contradicts: list[tuple[str, str]] = field(default_factory=list)
    decision_edges: list[tuple[str, str, str]] = field(default_factory=list)
    events: list[MemoryEventResponse] = field(default_factory=list)


class FakeEntityRepository:
    def __init__(self, state: InMemoryGraphState) -> None:
        self.state = state

    def _to_response(self, row: dict[str, Any]) -> EntityResponse:
        mem_count = sum(
            1 for m in self.state.memories.values() if m["entity_id"] == row["entity_id"]
        )
        return EntityResponse(
            entity_id=row["entity_id"],
            canonical_name=row["canonical_name"],
            normalized_name=row["normalized_name"],
            entity_type=row["entity_type"],
            aliases=list(row["aliases"]),
            description=row.get("description"),
            created_at=row["created_at"],
            memory_count=mem_count,
        )

    def get_by_id(self, entity_id: str) -> EntityResponse | None:
        row = self.state.entities.get(entity_id)
        return self._to_response(row) if row else None

    def find_by_normalized_or_alias(self, normalized_name: str) -> EntityResponse | None:
        for row in self.state.entities.values():
            if row["normalized_name"] == normalized_name or normalized_name in row["normalized_aliases"]:
                return self._to_response(row)
        return None

    def create(
        self,
        *,
        entity_id: str,
        canonical_name: str,
        normalized_name: str,
        entity_type: str,
        aliases: list[str],
        normalized_aliases: list[str],
        description: str | None,
        created_at: str,
    ) -> EntityResponse:
        row = {
            "entity_id": entity_id,
            "canonical_name": canonical_name,
            "normalized_name": normalized_name,
            "entity_type": entity_type,
            "aliases": list(aliases),
            "normalized_aliases": list(normalized_aliases),
            "description": description,
            "created_at": created_at,
        }
        self.state.entities[entity_id] = row
        return self._to_response(row)

    def list_entities(
        self, *, search: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[list[EntityResponse], int]:
        rows = list(self.state.entities.values())
        if search:
            q = search.lower()
            rows = [
                r
                for r in rows
                if q in r["canonical_name"].lower() or q in r["normalized_name"].lower()
            ]
        rows.sort(key=lambda r: r["canonical_name"])
        total = len(rows)
        sliced = rows[offset : offset + limit]
        return [self._to_response(r) for r in sliced], total

    def dependency_exists(self, source_entity_id: str, target_entity_id: str) -> bool:
        return any(
            d["source_entity_id"] == source_entity_id
            and d["target_entity_id"] == target_entity_id
            for d in self.state.dependencies
        )

    def add_alias(
        self, entity_id: str, alias: str, normalized_alias: str
    ) -> EntityResponse | None:
        row = self.state.entities.get(entity_id)
        if not row:
            return None
        if alias not in row["aliases"]:
            row["aliases"].append(alias)
        if normalized_alias not in row["normalized_aliases"]:
            row["normalized_aliases"].append(normalized_alias)
        return self._to_response(row)

    def create_dependency(
        self,
        *,
        source_entity_id: str,
        target_entity_id: str,
        relationship_type: str,
        description: str | None,
        created_at: str,
    ) -> DependencyItemResponse | None:
        if self.dependency_exists(source_entity_id, target_entity_id):
            return None
        src = self.state.entities[source_entity_id]
        dst = self.state.entities[target_entity_id]
        self.state.dependencies.append(
            {
                "source_entity_id": source_entity_id,
                "target_entity_id": target_entity_id,
                "relationship_type": relationship_type,
                "description": description,
                "created_at": created_at,
            }
        )
        return DependencyItemResponse(
            source_entity_id=source_entity_id,
            source_name=src["canonical_name"],
            target_entity_id=target_entity_id,
            target_name=dst["canonical_name"],
            relationship_type=relationship_type,
            depth=1,
            description=description,
        )

    def get_dependencies(self, entity_id: str) -> EntityDependenciesResponse | None:
        entity = self.state.entities.get(entity_id)
        if not entity:
            return None

        # BFS bounded at depth 5
        depends_on: list[DependencyItemResponse] = []
        visited_out: dict[str, int] = {}
        queue: list[tuple[str, int, str | None]] = [(entity_id, 0, None)]
        while queue:
            curr, depth, desc = queue.pop(0)
            if depth >= 5:
                continue
            for dep in self.state.dependencies:
                if dep["source_entity_id"] == curr:
                    nxt = dep["target_entity_id"]
                    if nxt == entity_id:
                        continue
                    next_depth = depth + 1
                    if nxt not in visited_out or next_depth < visited_out[nxt]:
                        visited_out[nxt] = next_depth
                        queue.append((nxt, next_depth, dep.get("description")))
                        dst = self.state.entities[nxt]
                        depends_on.append(
                            DependencyItemResponse(
                                source_entity_id=entity_id,
                                source_name=entity["canonical_name"],
                                target_entity_id=nxt,
                                target_name=dst["canonical_name"],
                                relationship_type="DEPENDS_ON",
                                depth=next_depth,
                                description=dep.get("description") if next_depth == 1 else desc,
                            )
                        )

        depended_by: list[DependencyItemResponse] = []
        visited_in: dict[str, int] = {}
        queue_in: list[tuple[str, int, str | None]] = [(entity_id, 0, None)]
        while queue_in:
            curr, depth, desc = queue_in.pop(0)
            if depth >= 5:
                continue
            for dep in self.state.dependencies:
                if dep["target_entity_id"] == curr:
                    prev = dep["source_entity_id"]
                    if prev == entity_id:
                        continue
                    next_depth = depth + 1
                    if prev not in visited_in or next_depth < visited_in[prev]:
                        visited_in[prev] = next_depth
                        queue_in.append((prev, next_depth, dep.get("description")))
                        src = self.state.entities[prev]
                        depended_by.append(
                            DependencyItemResponse(
                                source_entity_id=prev,
                                source_name=src["canonical_name"],
                                target_entity_id=entity_id,
                                target_name=entity["canonical_name"],
                                relationship_type="DEPENDS_ON",
                                depth=next_depth,
                                description=dep.get("description") if next_depth == 1 else desc,
                            )
                        )

        return EntityDependenciesResponse(
            entity_id=entity_id,
            canonical_name=entity["canonical_name"],
            depends_on=depends_on,
            depended_by=depended_by,
        )


class FakeSourceRepository:
    def __init__(self, state: InMemoryGraphState) -> None:
        self.state = state

    def _to_response(self, row: dict[str, Any]) -> SourceResponse:
        mem_count = sum(
            1 for m in self.state.memories.values() if m["source_id"] == row["source_id"]
        )
        return SourceResponse(
            source_id=row["source_id"],
            source_name=row["source_name"],
            source_type=row["source_type"],
            reliability_score=row.get("reliability_score"),
            verified=bool(row.get("verified", False)),
            description=row.get("description"),
            created_at=row["created_at"],
            memory_count=mem_count,
        )

    def get_by_id(self, source_id: str) -> SourceResponse | None:
        row = self.state.sources.get(source_id)
        return self._to_response(row) if row else None

    def create(
        self,
        *,
        source_id: str,
        source_name: str,
        source_type: str,
        reliability_score: float | None,
        verified: bool,
        description: str | None,
        created_at: str,
    ) -> SourceResponse:
        row = {
            "source_id": source_id,
            "source_name": source_name,
            "source_type": source_type,
            "reliability_score": reliability_score,
            "verified": verified,
            "description": description,
            "created_at": created_at,
        }
        self.state.sources[source_id] = row
        return self._to_response(row)

    def list_sources(self) -> list[SourceResponse]:
        rows = sorted(self.state.sources.values(), key=lambda r: r["source_name"])
        return [self._to_response(r) for r in rows]


class FakeMemoryRepository:
    def __init__(self, state: InMemoryGraphState) -> None:
        self.state = state

    def _to_response(self, row: dict[str, Any]) -> MemoryRecordResponse:
        ent = self.state.entities[row["entity_id"]]
        src = self.state.sources[row["source_id"]]
        ctx = self.state.contexts[row["context_id"]]
        return MemoryRecordResponse(
            memory_id=row["memory_id"],
            entity_id=ent["entity_id"],
            entity=ent["canonical_name"],
            property=row["property"],
            value=row["value"],
            data_type=row["data_type"],
            context=json.loads(ctx["context_json"]),
            context_id=ctx["context_id"],
            raw_text=row["raw_text"],
            source_id=src["source_id"],
            source_name=src["source_name"],
            source_type=src["source_type"],
            source_verified=src["verified"],
            source_reliability=src.get("reliability_score"),
            confidence=row.get("confidence"),
            valid_from=row.get("valid_from"),
            valid_until=row.get("valid_until"),
            event_time=row.get("event_time"),
            temporal_expression=row.get("temporal_expression"),
            temporal_precision=row.get("temporal_precision"),
            assertion_type=row.get("assertion_type"),
            previous_value=row.get("previous_value"),
            recorded_at=row["recorded_at"],
            updated_at=row.get("updated_at"),
            status=MemoryStatus(row["status"]),
            version=int(row["version"]),
            tags=list(row["tags"]),
            metadata=json.loads(row["metadata_json"]),
            vector_status=row.get("vector_status", "pending_index"),
            embedding_model=row.get("embedding_model"),
            analysis_id=row.get("analysis_id"),
        )

    def get_by_id(self, memory_id: str) -> MemoryRecordResponse | None:
        row = self.state.memories.get(memory_id)
        return self._to_response(row) if row else None

    def create(self, params: dict[str, Any]) -> MemoryRecordResponse:
        ctx_id = params["context_id"]
        if ctx_id not in self.state.contexts:
            self.state.contexts[ctx_id] = {
                "context_id": ctx_id,
                "context_name": params["context_name"],
                "context_type": params["context_type"],
                "normalized_key": params["normalized_key"],
                "context_json": params["context_json"],
                "description": params["context_description"],
            }

        row = {
            "memory_id": params["memory_id"],
            "entity_id": params["entity_id"],
            "source_id": params["source_id"],
            "context_id": ctx_id,
            "property": params["property"],
            "value": params["value"],
            "data_type": params["data_type"],
            "raw_text": params["raw_text"],
            "confidence": params["confidence"],
            "status": params["status"],
            "valid_from": params["valid_from"],
            "valid_until": params["valid_until"],
            "event_time": params.get("event_time"),
            "temporal_expression": params.get("temporal_expression"),
            "temporal_precision": params.get("temporal_precision"),
            "assertion_type": params.get("assertion_type"),
            "previous_value": params.get("previous_value"),
            "analysis_id": params.get("analysis_id"),
            "recorded_at": params["recorded_at"],
            "updated_at": params["updated_at"],
            "version": params["version"],
            "tags": list(params["tags"]),
            "metadata_json": params["metadata_json"],
            "vector_status": params["vector_status"],
            "embedding_model": params.get("embedding_model"),
        }
        self.state.memories[params["memory_id"]] = row
        self.state.events.append(
            MemoryEventResponse(
                event_id=params["event_id"],
                action=params["event_action"],
                memory_id=params["memory_id"],
                timestamp=params["recorded_at"],
                reason=params["event_reason"],
                previous_status=None,
                new_status=params["status"],
                previous_state=None,
                new_state=json.loads(params["new_state_json"]),
            )
        )
        return self._to_response(row)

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
        results: list[MemoryRecordResponse] = []
        for row in self.state.memories.values():
            rec = self._to_response(row)
            ctx = self.state.contexts[row["context_id"]]
            if search:
                q = search.lower()
                if not (
                    q in rec.entity.lower()
                    or q in rec.property.lower()
                    or q in rec.value.lower()
                    or q in rec.raw_text.lower()
                ):
                    continue
            if status and rec.status.value != status:
                continue
            if context_filter:
                cf = context_filter.lower()
                if not (
                    cf in ctx["context_name"].lower()
                    or cf in ctx["normalized_key"].lower()
                    or ctx["context_id"] == context_filter
                ):
                    continue
            if source_id and rec.source_id != source_id:
                continue
            if entity_id and rec.entity_id != entity_id:
                continue
            if date_from and (not rec.valid_from or rec.valid_from < date_from):
                continue
            if date_to and (not rec.valid_from or rec.valid_from > date_to):
                continue
            results.append(rec)

        results.sort(key=lambda r: (r.recorded_at, r.memory_id), reverse=True)
        total = len(results)
        return results[offset : offset + limit], total

    def update_metadata(self, params: dict[str, Any]) -> MemoryRecordResponse | None:
        row = self.state.memories.get(params["memory_id"])
        if not row:
            return None
        row["tags"] = list(params["tags"])
        row["metadata_json"] = params["metadata_json"]
        row["updated_at"] = params["updated_at"]
        self.state.events.append(
            MemoryEventResponse(
                event_id=params["event_id"],
                action="METADATA_UPDATED",
                memory_id=params["memory_id"],
                timestamp=params["updated_at"],
                reason=params["reason"],
                previous_status=row["status"],
                new_status=row["status"],
                previous_state=json.loads(params["previous_state_json"]),
                new_state=json.loads(params["new_state_json"]),
            )
        )
        return self._to_response(row)

    def archive(self, params: dict[str, Any]) -> MemoryRecordResponse | None:
        row = self.state.memories.get(params["memory_id"])
        if not row:
            return None
        prev_status = row["status"]
        row["status"] = "archived"
        row["updated_at"] = params["updated_at"]
        row["vector_status"] = "archived"
        self.state.events.append(
            MemoryEventResponse(
                event_id=params["event_id"],
                action="ARCHIVED",
                memory_id=params["memory_id"],
                timestamp=params["updated_at"],
                reason=params["reason"],
                previous_status=prev_status,
                new_status="archived",
                previous_state=json.loads(params["previous_state_json"]),
                new_state=json.loads(params["new_state_json"]),
            )
        )
        return self._to_response(row)

    def creates_supersedes_cycle(self, target_id: str, candidate_id: str) -> bool:
        visited: set[str] = set()
        stack = [target_id]
        while stack:
            curr = stack.pop()
            if curr == candidate_id:
                return True
            if curr in visited:
                continue
            visited.add(curr)
            for src, dst in self.state.supersedes:
                if src == curr:
                    stack.append(dst)
        return False

    def supersede(
        self, params: dict[str, Any]
    ) -> tuple[MemoryRecordResponse, MemoryRecordResponse, MemoryEventResponse] | None:
        old_row = self.state.memories.get(params["old_memory_id"])
        if not old_row:
            return None
        prev_status = old_row["status"]
        old_row["status"] = "historical"
        old_row["valid_until"] = params["new_valid_from"]
        old_row["updated_at"] = params["now_ts"]

        new_row = {
            "memory_id": params["new_memory_id"],
            "entity_id": old_row["entity_id"],
            "source_id": params["source_id"],
            "context_id": old_row["context_id"],
            "property": old_row["property"],
            "value": params["value"],
            "data_type": params["data_type"],
            "raw_text": params["raw_text"],
            "confidence": params["confidence"],
            "status": params["new_status"],
            "valid_from": params["new_valid_from"],
            "valid_until": params["new_valid_until"],
            "recorded_at": params["now_ts"],
            "updated_at": None,
            "version": int(old_row["version"]) + 1,
            "tags": list(params["tags"]),
            "metadata_json": params["metadata_json"],
            "vector_status": "pending_index",
        }
        self.state.memories[params["new_memory_id"]] = new_row
        self.state.supersedes.append((params["new_memory_id"], params["old_memory_id"]))

        ev_old = MemoryEventResponse(
            event_id=params["old_event_id"],
            action="SUPERSEDED",
            memory_id=old_row["memory_id"],
            timestamp=params["now_ts"],
            reason=params["reason"],
            previous_status=prev_status,
            new_status="historical",
            previous_state=json.loads(params["old_prev_state_json"]),
            new_state=json.loads(params["old_new_state_json"]),
        )
        ev_new = MemoryEventResponse(
            event_id=params["new_event_id"],
            action="CREATED",
            memory_id=new_row["memory_id"],
            timestamp=params["now_ts"],
            reason=params["new_reason"],
            previous_status=None,
            new_status=params["new_status"],
            previous_state=None,
            new_state=json.loads(params["new_state_json"]),
        )
        self.state.events.extend([ev_old, ev_new])
        return self._to_response(old_row), self._to_response(new_row), ev_old

    def get_events(self, memory_id: str) -> list[MemoryEventResponse]:
        return [
            ev
            for ev in sorted(self.state.events, key=lambda e: e.timestamp, reverse=True)
            if ev.memory_id == memory_id
        ]

    def get_version_chain(self, memory_id: str) -> list[MemoryRecordResponse]:
        if memory_id not in self.state.memories:
            return []
        connected = {memory_id}
        changed = True
        while changed:
            changed = False
            for newer, older in self.state.supersedes:
                if newer in connected and older not in connected:
                    connected.add(older)
                    changed = True
                if older in connected and newer not in connected:
                    connected.add(newer)
                    changed = True
        versions = [self._to_response(self.state.memories[mid]) for mid in connected]
        versions.sort(key=lambda m: (m.version, m.recorded_at))
        return versions

    def list_for_reconciliation(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for m in self.state.memories.values():
            ent_id = m.get("entity_id", "")
            ctx_id = m.get("context_id", "")
            ent = self.state.entities.get(ent_id, {})
            ctx = self.state.contexts.get(ctx_id, {})
            rows.append(
                {
                    "memory_id": m["memory_id"],
                    "entity_id": ent_id,
                    "entity": ent.get("canonical_name", ""),
                    "property": m.get("property", ""),
                    "value": m.get("value", ""),
                    "raw_text": m.get("raw_text", ""),
                    "status": m["status"],
                    "version": m["version"],
                    "recorded_at": m["recorded_at"],
                    "updated_at": m.get("updated_at"),
                    "source_id": m.get("source_id", ""),
                    "context_id": ctx_id,
                    "context_key": ctx.get("normalized_key", "global"),
                    "context_json": ctx.get("context_json", "{}"),
                    "vector_status": m.get("vector_status", "pending_index"),
                    "embedding_model": m.get("embedding_model"),
                }
            )
        return rows

    def update_vector_status(
        self,
        *,
        memory_id: str,
        vector_status: str,
        embedding_model: str | None = None,
    ) -> bool:
        row = self.state.memories.get(memory_id)
        if not row:
            return False
        row["vector_status"] = vector_status
        row["embedding_model"] = embedding_model
        return True

    def find_candidates_by_entity_and_properties(
        self,
        *,
        entity_id: str | None,
        normalized_name: str,
        properties: list[str],
        limit: int = 50,
    ) -> list[MemoryRecordResponse]:
        results: list[MemoryRecordResponse] = []
        prop_set = set(properties or [])
        for row in self.state.memories.values():
            if row["status"] == "archived":
                continue
            ent = self.state.entities.get(row["entity_id"], {})
            matches_entity = (
                (entity_id is not None and row["entity_id"] == entity_id)
                or ent.get("normalized_name") == normalized_name
                or normalized_name in (ent.get("normalized_aliases") or [])
            )
            if not matches_entity:
                continue
            if prop_set and row.get("property") not in prop_set:
                continue
            results.append(self._to_response(row))
        results.sort(key=lambda r: (r.recorded_at, r.memory_id), reverse=True)
        return results[:limit]

    def add_supporting_evidence(
        self, params: dict[str, Any]
    ) -> MemoryRecordResponse | None:
        row = self.state.memories.get(params["target_memory_id"])
        if not row:
            return None
        prev_status = row["status"]
        row["confidence"] = params["confidence"]
        row["metadata_json"] = params["metadata_json"]
        row["updated_at"] = params["updated_at"]
        self.state.events.append(
            MemoryEventResponse(
                event_id=params["event_id"],
                action="DUPLICATE_MERGED",
                memory_id=row["memory_id"],
                timestamp=params["updated_at"],
                reason=params["reason"],
                previous_status=prev_status,
                new_status=prev_status,
                previous_state=json.loads(params["previous_state_json"]),
                new_state=json.loads(params["new_state_json"]),
            )
        )
        return self._to_response(row)

    def correct_memory(
        self, params: dict[str, Any]
    ) -> tuple[MemoryRecordResponse, MemoryRecordResponse, MemoryEventResponse] | None:
        old_row = self.state.memories.get(params["old_memory_id"])
        if not old_row:
            return None
        old_row["status"] = "archived"
        old_row["updated_at"] = params["now_ts"]
        old_row["vector_status"] = "archived"
        new_row = {
            "memory_id": params["new_memory_id"],
            "entity_id": old_row["entity_id"],
            "source_id": params["source_id"],
            "context_id": old_row["context_id"],
            "property": old_row["property"],
            "value": params["value"],
            "data_type": params["data_type"],
            "raw_text": params["raw_text"],
            "confidence": params["confidence"],
            "status": "current",
            "valid_from": params["valid_from"],
            "valid_until": params["valid_until"],
            "event_time": params["valid_from"],
            "temporal_expression": params.get("temporal_expression"),
            "temporal_precision": params.get("temporal_precision"),
            "assertion_type": params.get("assertion_type"),
            "previous_value": old_row["value"],
            "recorded_at": params["now_ts"],
            "updated_at": None,
            "version": int(old_row["version"]) + 1,
            "tags": list(params["tags"]),
            "metadata_json": params["metadata_json"],
            "vector_status": "pending_index",
        }
        self.state.memories[params["new_memory_id"]] = new_row
        self.state.supersedes.append((params["new_memory_id"], params["old_memory_id"]))
        ev_old = MemoryEventResponse(
            event_id=params["old_event_id"],
            action="FACT_CORRECTED",
            memory_id=old_row["memory_id"],
            timestamp=params["now_ts"],
            reason=params["reason"],
            previous_status=params["old_prev_status"],
            new_status="archived",
            previous_state=json.loads(params["old_prev_state_json"]),
            new_state=json.loads(params["old_new_state_json"]),
        )
        ev_new = MemoryEventResponse(
            event_id=params["new_event_id"],
            action="CREATED",
            memory_id=new_row["memory_id"],
            timestamp=params["now_ts"],
            reason=params["new_reason"],
            previous_status=None,
            new_status="current",
            previous_state=None,
            new_state=json.loads(params["new_state_json"]),
        )
        self.state.events.extend([ev_old, ev_new])
        return self._to_response(old_row), self._to_response(new_row), ev_old


class FakeConflictRepository:
    def __init__(self, state: InMemoryGraphState) -> None:
        self.state = state

    def _to_response(self, row: dict[str, Any]) -> ConflictResponse:
        return ConflictResponse(
            conflict_id=row["conflict_id"],
            existing_memory_id=row["existing_memory_id"],
            incoming_memory_id=row["incoming_memory_id"],
            conflict_type=row["conflict_type"],
            status=ConflictStatus(row["status"]),
            description=row["description"],
            detected_at=row["detected_at"],
            resolved_at=row.get("resolved_at"),
            resolution=row.get("resolution"),
            registration_mode=row.get("registration_mode", "manual"),
            decision_id=row.get("decision_id"),
            recommended_action=row.get("recommended_action"),
            recommended_resolution=row.get("recommended_resolution"),
            resolution_action=row.get("resolution_action"),
            actor=row.get("actor"),
        )

    def get_by_id(self, conflict_id: str) -> ConflictResponse | None:
        row = self.state.conflicts.get(conflict_id)
        return self._to_response(row) if row else None

    def contradiction_exists(
        self, incoming_memory_id: str, existing_memory_id: str
    ) -> bool:
        return (incoming_memory_id, existing_memory_id) in self.state.contradicts or (
            existing_memory_id,
            incoming_memory_id,
        ) in self.state.contradicts

    def create(self, params: dict[str, Any]) -> ConflictResponse:
        row = {
            "conflict_id": params["conflict_id"],
            "existing_memory_id": params["existing_memory_id"],
            "incoming_memory_id": params["incoming_memory_id"],
            "conflict_type": params["conflict_type"],
            "status": params["status"],
            "description": params["description"],
            "detected_at": params["detected_at"],
            "resolved_at": params["resolved_at"],
            "resolution": params["resolution"],
            "registration_mode": params.get("registration_mode", "manual"),
            "decision_id": params.get("decision_id"),
            "recommended_action": params.get("recommended_action"),
            "recommended_resolution": params.get("recommended_resolution"),
        }
        self.state.conflicts[params["conflict_id"]] = row
        self.state.contradicts.append(
            (params["incoming_memory_id"], params["existing_memory_id"])
        )
        if params["mark_incoming_disputed"]:
            inc = self.state.memories[params["incoming_memory_id"]]
            inc["status"] = "disputed"
            inc["updated_at"] = params["detected_at"]

        self.state.events.append(
            MemoryEventResponse(
                event_id=params["event_id"],
                action="CONFLICT_REGISTERED",
                memory_id=params["incoming_memory_id"],
                timestamp=params["detected_at"],
                reason=params["description"],
                previous_status=params["incoming_prev_status"],
                new_status="disputed"
                if params["mark_incoming_disputed"]
                else params["incoming_prev_status"],
                previous_state=json.loads(params["prev_state_json"]),
                new_state=json.loads(params["new_state_json"]),
            )
        )
        return self._to_response(row)

    def resolve_conflict(self, params: dict[str, Any]) -> ConflictResponse | None:
        row = self.state.conflicts.get(params["conflict_id"])
        if not row:
            return None
        row["status"] = params["conflict_status"]
        row["resolved_at"] = params["resolved_at"]
        row["resolution"] = params["resolution"]
        row["resolution_action"] = params["resolution_action"]
        row["actor"] = params["actor"]
        if params.get("decision_id"):
            row["decision_id"] = params["decision_id"]
            self.state.decision_edges.append(
                (f"decision:{params['decision_id']}", "RESOLVED", f"conflict:{row['conflict_id']}")
            )
        ex = self.state.memories.get(row["existing_memory_id"])
        inc = self.state.memories.get(row["incoming_memory_id"])
        if ex and params.get("existing_new_status"):
            ex["status"] = params["existing_new_status"]
            if params.get("existing_valid_until") is not None:
                ex["valid_until"] = params["existing_valid_until"]
            ex["updated_at"] = params["resolved_at"]
        if inc and params.get("incoming_new_status"):
            inc["status"] = params["incoming_new_status"]
            inc["updated_at"] = params["resolved_at"]
        if params.get("create_supersedes"):
            self.state.supersedes.append((row["incoming_memory_id"], row["existing_memory_id"]))
        self.state.events.append(
            MemoryEventResponse(
                event_id=params["event_id"],
                action="CONFLICT_RESOLVED",
                memory_id=row["incoming_memory_id"],
                timestamp=params["resolved_at"],
                reason=params["resolution"],
                previous_status=params["incoming_prev_status"],
                new_status=params.get("incoming_new_status") or (inc["status"] if inc else None),
                previous_state=json.loads(params["prev_state_json"]),
                new_state=json.loads(params["new_state_json"]),
            )
        )
        return self._to_response(row)

    def list_conflicts(
        self, *, status: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[list[ConflictResponse], int]:
        rows = list(self.state.conflicts.values())
        if status:
            rows = [r for r in rows if r["status"] == status]
        rows.sort(key=lambda r: r["detected_at"], reverse=True)
        total = len(rows)
        return [self._to_response(r) for r in rows[offset : offset + limit]], total


class FakeGraphRepository:
    def __init__(
        self, state: InMemoryGraphState, memory_repo: FakeMemoryRepository
    ) -> None:
        self.state = state
        self.memory_repo = memory_repo

    def get_graph(self, entity_id: str | None = None) -> GraphResponse | None:
        if entity_id and entity_id not in self.state.entities:
            return None

        nodes: dict[str, GraphNodeResponse] = {}
        edges: list[GraphEdgeResponse] = []

        if entity_id:
            mem_rows = [
                m for m in self.state.memories.values() if m["entity_id"] == entity_id
            ]
            entity_ids = {entity_id}
            for d in self.state.dependencies:
                if d["source_entity_id"] == entity_id:
                    entity_ids.add(d["target_entity_id"])
                if d["target_entity_id"] == entity_id:
                    entity_ids.add(d["source_entity_id"])
        else:
            mem_rows = list(self.state.memories.values())
            entity_ids = set(self.state.entities.keys())

        for eid in entity_ids:
            e = self.state.entities[eid]
            nodes[f"entity:{eid}"] = GraphNodeResponse(
                id=f"entity:{eid}",
                label=e["canonical_name"],
                node_type="Entity",
                properties=dict(e),
            )

        mem_ids = set()
        for m in mem_rows:
            mid = m["memory_id"]
            mem_ids.add(mid)
            nodes[f"memory:{mid}"] = GraphNodeResponse(
                id=f"memory:{mid}",
                label=f"{m['property']}: {m['value']}",
                node_type="Memory",
                status=m["status"],
                properties=self.memory_repo._to_response(m).model_dump(),
            )
            src = self.state.sources[m["source_id"]]
            nodes[f"source:{src['source_id']}"] = GraphNodeResponse(
                id=f"source:{src['source_id']}",
                label=src["source_name"],
                node_type="Source",
                status="verified" if src["verified"] else "unverified",
                properties=dict(src),
            )
            ctx = self.state.contexts[m["context_id"]]
            nodes[f"context:{ctx['context_id']}"] = GraphNodeResponse(
                id=f"context:{ctx['context_id']}",
                label=ctx["context_name"],
                node_type="Context",
                properties=dict(ctx),
            )
            edges.append(
                GraphEdgeResponse(
                    id=f"entity:{m['entity_id']}-[HAS_MEMORY]->memory:{mid}",
                    source=f"entity:{m['entity_id']}",
                    target=f"memory:{mid}",
                    label="HAS_MEMORY",
                    relationship_type="HAS_MEMORY",
                )
            )
            edges.append(
                GraphEdgeResponse(
                    id=f"memory:{mid}-[DERIVED_FROM]->source:{m['source_id']}",
                    source=f"memory:{mid}",
                    target=f"source:{m['source_id']}",
                    label="DERIVED_FROM",
                    relationship_type="DERIVED_FROM",
                )
            )
            edges.append(
                GraphEdgeResponse(
                    id=f"memory:{mid}-[VALID_IN]->context:{m['context_id']}",
                    source=f"memory:{mid}",
                    target=f"context:{m['context_id']}",
                    label="VALID_IN",
                    relationship_type="VALID_IN",
                )
            )

        for dep in self.state.dependencies:
            if (
                f"entity:{dep['source_entity_id']}" in nodes
                and f"entity:{dep['target_entity_id']}" in nodes
            ):
                edges.append(
                    GraphEdgeResponse(
                        id=f"entity:{dep['source_entity_id']}-[DEPENDS_ON]->entity:{dep['target_entity_id']}",
                        source=f"entity:{dep['source_entity_id']}",
                        target=f"entity:{dep['target_entity_id']}",
                        label="DEPENDS_ON",
                        relationship_type="DEPENDS_ON",
                    )
                )

        for new_id, old_id in self.state.supersedes:
            if new_id in mem_ids and old_id in mem_ids:
                edges.append(
                    GraphEdgeResponse(
                        id=f"memory:{new_id}-[SUPERSEDES]->memory:{old_id}",
                        source=f"memory:{new_id}",
                        target=f"memory:{old_id}",
                        label="SUPERSEDES",
                        relationship_type="SUPERSEDES",
                    )
                )

        for c in self.state.conflicts.values():
            if (
                not entity_id
                or c["existing_memory_id"] in mem_ids
                or c["incoming_memory_id"] in mem_ids
            ):
                cid = c["conflict_id"]
                for involved_id in (c["existing_memory_id"], c["incoming_memory_id"]):
                    if involved_id not in mem_ids and involved_id in self.state.memories:
                        im = self.state.memories[involved_id]
                        mem_ids.add(involved_id)
                        nodes[f"memory:{involved_id}"] = GraphNodeResponse(
                            id=f"memory:{involved_id}",
                            label=f"{im['property']}: {im['value']}",
                            node_type="Memory",
                            status=im["status"],
                            properties=self.memory_repo._to_response(im).model_dump(),
                        )
                nodes[f"conflict:{cid}"] = GraphNodeResponse(
                    id=f"conflict:{cid}",
                    label=f"Conflict: {c['conflict_type']}",
                    node_type="Conflict",
                    status=c["status"],
                    properties=dict(c),
                )
                edges.append(
                    GraphEdgeResponse(
                        id=f"conflict:{cid}-[INVOLVES]->memory:{c['existing_memory_id']}",
                        source=f"conflict:{cid}",
                        target=f"memory:{c['existing_memory_id']}",
                        label="INVOLVES",
                        relationship_type="INVOLVES",
                    )
                )
                edges.append(
                    GraphEdgeResponse(
                        id=f"conflict:{cid}-[INVOLVES]->memory:{c['incoming_memory_id']}",
                        source=f"conflict:{cid}",
                        target=f"memory:{c['incoming_memory_id']}",
                        label="INVOLVES",
                        relationship_type="INVOLVES",
                    )
                )
                edges.append(
                    GraphEdgeResponse(
                        id=f"memory:{c['incoming_memory_id']}-[CONTRADICTS]->memory:{c['existing_memory_id']}",
                        source=f"memory:{c['incoming_memory_id']}",
                        target=f"memory:{c['existing_memory_id']}",
                        label="CONTRADICTS",
                        relationship_type="CONTRADICTS",
                    )
                )

        for cid_tuple in []:
            pass
        for did, dec in self.state.decisions.items():
            matched = dec.get("matched_memory_ids") or []
            resulted = dec.get("resulting_memory_ids") or []
            if not entity_id or any(m in mem_ids for m in matched + resulted):
                nodes[f"decision:{did}"] = GraphNodeResponse(
                    id=f"decision:{did}",
                    label=f"Decision: {dec.get('recommended_action', 'FLAG')}",
                    node_type="MemoryDecision",
                    status=dec.get("execution_status", "pending_review"),
                    properties={
                        "decision_id": did,
                        "recommended_action": dec.get("recommended_action"),
                        "selected_action": dec.get("selected_action"),
                        "conflict_type": dec.get("conflict_type"),
                        "confidence_score": dec.get("confidence", {}).get("confidence_score"),
                        "strength_band": dec.get("confidence", {}).get("strength_band"),
                        "execution_status": dec.get("execution_status"),
                        "explanation": dec.get("explanation"),
                    },
                )
        for src_id, rel_type, dst_id in self.state.decision_edges:
            if src_id in nodes and dst_id in nodes:
                edges.append(
                    GraphEdgeResponse(
                        id=f"{src_id}-[{rel_type}]->{dst_id}",
                        source=src_id,
                        target=dst_id,
                        label=rel_type,
                        relationship_type=rel_type,
                    )
                )

        return GraphResponse(
            nodes=list(nodes.values()),
            edges=edges,
            total_nodes=len(nodes),
            total_edges=len(edges),
            entity_filter=entity_id,
        )

    def get_entity_timeline(self, entity_id: str) -> list[dict[str, Any]]:
        rows = [
            m for m in self.state.memories.values() if m["entity_id"] == entity_id
        ]
        rows.sort(key=lambda m: (m.get("valid_from") or m["recorded_at"], m["version"]))
        entries: list[dict[str, Any]] = []
        for row in rows:
            mid = row["memory_id"]
            supersedes_id = next(
                (old for new, old in self.state.supersedes if new == mid), None
            )
            superseded_by = next(
                (new for new, old in self.state.supersedes if old == mid), None
            )
            entries.append(
                {
                    "memory": self.memory_repo._to_response(row),
                    "supersedes_memory_id": supersedes_id,
                    "superseded_by_memory_id": superseded_by,
                }
            )
        return entries

    def get_dashboard_counts(self) -> DashboardCounts:
        mems = list(self.state.memories.values())
        confs = list(self.state.conflicts.values())
        rel_count = (
            len(mems) * 3  # HAS_MEMORY, DERIVED_FROM, VALID_IN
            + len(self.state.dependencies)
            + len(self.state.supersedes)
            + len(self.state.contradicts)
            + len(confs) * 2
            + len(self.state.events)
        )
        return DashboardCounts(
            total_memories=len(mems),
            current_memories=sum(1 for m in mems if m["status"] == "current"),
            historical_memories=sum(1 for m in mems if m["status"] == "historical"),
            disputed_memories=sum(1 for m in mems if m["status"] == "disputed"),
            pending_review_memories=sum(
                1 for m in mems if m["status"] == "pending_review"
            ),
            scheduled_memories=sum(1 for m in mems if m["status"] == "scheduled"),
            rejected_memories=sum(1 for m in mems if m["status"] == "rejected"),
            archived_memories=sum(1 for m in mems if m["status"] == "archived"),
            total_entities=len(self.state.entities),
            total_sources=len(self.state.sources),
            open_conflicts=sum(
                1 for c in confs if c["status"] in {"open", "under_review"}
            ),
            resolved_conflicts=sum(1 for c in confs if c["status"] == "resolved"),
            total_conflicts=len(confs),
            total_decisions=len(self.state.decisions),
            pending_vector_sync=sum(
                1
                for m in mems
                if m.get("vector_status", "pending_index") != "indexed"
                and m.get("status") != "archived"
            ),
            total_graph_relationships=rel_count + len(self.state.decision_edges),
        )

    def get_decision_metrics(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        latencies: list[float] = []
        for dec in self.state.decisions.values():
            act = dec.get("recommended_action")
            if act:
                counts[act] = counts.get(act, 0) + 1
            if dec.get("reasoning_latency_ms") is not None:
                latencies.append(float(dec["reasoning_latency_ms"]))
        avg_lat = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
        return {
            "decisions_by_operation": counts,
            "avg_reasoning_latency_ms": avg_lat,
        }

    def get_recent_events(self, limit: int = 15) -> list[MemoryEventResponse]:
        return sorted(self.state.events, key=lambda e: e.timestamp, reverse=True)[:limit]


class FakeDecisionRepository:
    def __init__(self, state: InMemoryGraphState) -> None:
        self.state = state

    def save(self, decision: MemoryDecisionResponse) -> MemoryDecisionResponse:
        payload = decision.model_dump()
        self.state.decisions[decision.decision_id] = payload
        for mid in decision.matched_memory_ids:
            edge = (f"decision:{decision.decision_id}", "BASED_ON", f"memory:{mid}")
            if edge not in self.state.decision_edges:
                self.state.decision_edges.append(edge)
        return MemoryDecisionResponse(**payload)

    def get_by_id(self, decision_id: str) -> MemoryDecisionResponse | None:
        payload = self.state.decisions.get(decision_id)
        return MemoryDecisionResponse(**payload) if payload else None

    def list_decisions(
        self,
        *,
        action: str | None = None,
        execution_status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MemoryDecisionResponse], int]:
        items = [MemoryDecisionResponse(**p) for p in self.state.decisions.values()]
        if action:
            items = [
                d
                for d in items
                if d.recommended_action.value == action
                or (d.selected_action and d.selected_action.value == action)
            ]
        if execution_status:
            items = [d for d in items if d.execution_status == execution_status]
        items.sort(key=lambda d: (d.created_at or "", d.decision_id), reverse=True)
        total = len(items)
        return items[offset : offset + limit], total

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
        existing = self.state.decisions.get(decision.decision_id)
        if not existing:
            return None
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
        self.state.decisions[decision.decision_id] = updated.model_dump()
        for mid in resulting_memory_ids:
            edge = (f"decision:{decision.decision_id}", "RESULTED_IN", f"memory:{mid}")
            if edge not in self.state.decision_edges:
                self.state.decision_edges.append(edge)
        if conflict_id_resolved:
            edge = (
                f"decision:{decision.decision_id}",
                "RESOLVED",
                f"conflict:{conflict_id_resolved}",
            )
            if edge not in self.state.decision_edges:
                self.state.decision_edges.append(edge)
        return updated


class FakeAuditService(AuditService):
    def __init__(self, state: InMemoryGraphState) -> None:
        super().__init__()
        self.state = state

    def record_relationship_event(
        self,
        *,
        target_id: str,
        reason: str,
        new_state: dict[str, Any],
    ) -> MemoryEventResponse:
        ev = MemoryEventResponse(
            event_id=self.new_event_id(),
            action="RELATIONSHIP_CREATED",
            memory_id=target_id,
            timestamp=utc_now_iso(),
            reason=reason,
            previous_status=None,
            new_status=None,
            previous_state=None,
            new_state=new_state,
        )
        self.state.events.append(ev)
        return ev
