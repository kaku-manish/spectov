"""Business logic service for structured Memory CRUD, superseding, and auditing."""

import json
from typing import Any
from uuid import uuid4

from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.models.context import build_context_identity, normalize_context_dict
from backend.models.memory import (
    AuditAction,
    MemoryCreateRequest,
    MemoryEventResponse,
    MemoryHistoryResponse,
    MemoryListResponse,
    MemoryRecordResponse,
    MemoryStatus,
    MemorySupersedeRequest,
    MemorySupersedeResponse,
    MemoryUpdateRequest,
    parse_temporal_instant,
)
from backend.repositories.memory_repository import MemoryRepository
from backend.services.audit_service import AuditService
from backend.services.entity_service import EntityService
from backend.services.source_service import SourceService
from backend.services.vector_index_service import VectorIndexService
from backend.utils.exceptions import (
    DuplicateResourceError,
    NotFoundError,
    ValidationDomainError,
)
from backend.utils.status_helpers import utc_now_iso


class MemoryService:
    """Orchestrates validated memory persistence with Neo4j as primary source of truth."""

    def __init__(
        self,
        *,
        memory_repo: MemoryRepository,
        entity_service: EntityService,
        source_service: SourceService,
        audit_service: AuditService,
        vector_service: VectorIndexService | None = None,
        property_engine: PropertyNormalizationEngine | None = None,
    ) -> None:
        self._repo = memory_repo
        self._entities = entity_service
        self._sources = source_service
        self._audit = audit_service
        self._vectors = vector_service
        self._property_engine = property_engine or PropertyNormalizationEngine()

    @staticmethod
    def _new_memory_id() -> str:
        return f"MEM-{uuid4().hex[:12].upper()}"

    def create_memory(self, payload: MemoryCreateRequest) -> MemoryRecordResponse:
        """Validate and persist a structured memory with entity, source, context, and audit event."""
        source = self._sources.get_source(payload.source_id)

        memory_id = payload.memory_id or self._new_memory_id()
        if self._repo.get_by_id(memory_id) is not None:
            raise DuplicateResourceError(
                f"Memory with memory_id '{memory_id}' already exists."
            )

        entity = self._entities.resolve_or_create_entity(
            entity_name=payload.entity,
            entity_id=payload.entity_id,
            entity_type=payload.entity_type,
        )

        normalized_prop, normalized_val, _ = self._property_engine.normalize_fact(
            payload.property,
            value=payload.value,
            raw_text=payload.raw_text,
        )
        canonical_prop = normalized_prop or payload.property
        canonical_val = normalized_val if normalized_val is not None else payload.value
        canonical_prev_val = (
            self._property_engine.normalize_value(canonical_prop, payload.previous_value)
            if payload.previous_value is not None
            else None
        )

        record_metadata = dict(payload.metadata)
        if canonical_prop != payload.property and "original_property" not in record_metadata:
            record_metadata["original_property"] = payload.property
        if canonical_val != payload.value and "original_value" not in record_metadata:
            record_metadata["original_value"] = payload.value

        normalized_context = normalize_context_dict(payload.context)
        context_id, context_name, context_type, normalized_key = build_context_identity(
            normalized_context
        )
        now_ts = utc_now_iso()
        event_id = self._audit.new_event_id()

        state_snapshot = {
            "entity_id": entity.entity_id,
            "property": canonical_prop,
            "value": canonical_val,
            "status": payload.status.value,
            "valid_from": payload.valid_from,
            "valid_until": payload.valid_until,
            "source_id": source.source_id,
            "context_id": context_id,
        }

        params: dict[str, Any] = {
            "memory_id": memory_id,
            "entity_id": entity.entity_id,
            "source_id": source.source_id,
            "context_id": context_id,
            "context_name": context_name,
            "context_type": context_type,
            "normalized_key": normalized_key,
            "context_json": json.dumps(normalized_context, sort_keys=True),
            "context_description": f"Structured context ({context_name})",
            "property": canonical_prop,
            "value": canonical_val,
            "data_type": payload.data_type,
            "raw_text": payload.raw_text,
            "confidence": payload.confidence,
            "status": payload.status.value,
            "valid_from": payload.valid_from,
            "valid_until": payload.valid_until,
            "event_time": payload.event_time,
            "temporal_expression": payload.temporal_expression,
            "temporal_precision": payload.temporal_precision,
            "assertion_type": payload.assertion_type,
            "previous_value": canonical_prev_val,
            "analysis_id": payload.analysis_id,
            "recorded_at": now_ts,
            "updated_at": None,
            "version": 1,
            "tags": payload.tags,
            "metadata_json": json.dumps(record_metadata, sort_keys=True),
            "vector_status": "pending_index",
            "embedding_model": None,
            "event_id": event_id,
            "event_action": AuditAction.CREATED.value,
            "event_reason": "Structured memory stored via API",
            "new_state_json": self._audit.serialize_state(state_snapshot),
        }

        created = self._repo.create(params)
        if self._vectors is not None and self._vectors.has_loaded_embeddings():
            idx_res = self._vectors.index_memory_record(created, memory_repo=self._repo)
            if idx_res.get("indexed"):
                created = created.model_copy(update={"vector_status": "indexed"})
            elif idx_res.get("vector_status"):
                created = created.model_copy(
                    update={"vector_status": str(idx_res["vector_status"])}
                )
        return created

    def get_memory(self, memory_id: str) -> MemoryRecordResponse:
        """Retrieve a single memory by ID or raise NotFoundError."""
        memory = self._repo.get_by_id(memory_id)
        if memory is None:
            raise NotFoundError(f"Memory '{memory_id}' not found.")
        return memory

    def list_memories(
        self,
        *,
        search: str | None = None,
        status: MemoryStatus | None = None,
        context: str | None = None,
        source_id: str | None = None,
        entity_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> MemoryListResponse:
        """Return filtered, paginated memories from Neo4j."""
        items, total = self._repo.list_memories(
            search=search.strip() if search and search.strip() else None,
            status=status.value if status else None,
            context_filter=context.strip() if context and context.strip() else None,
            source_id=source_id.strip() if source_id and source_id.strip() else None,
            entity_id=entity_id.strip() if entity_id and entity_id.strip() else None,
            date_from=date_from.strip() if date_from and date_from.strip() else None,
            date_to=date_to.strip() if date_to and date_to.strip() else None,
            limit=limit,
            offset=offset,
        )
        return MemoryListResponse(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + len(items)) < total,
        )

    def update_memory_metadata(
        self, memory_id: str, payload: MemoryUpdateRequest
    ) -> MemoryRecordResponse:
        """Update permitted metadata/tags without mutating factual values or validity."""
        existing = self.get_memory(memory_id)
        if existing.status == MemoryStatus.ARCHIVED:
            raise ValidationDomainError(
                f"Archived memory '{memory_id}' cannot be modified."
            )

        new_tags = payload.tags if payload.tags is not None else existing.tags
        new_metadata = (
            payload.metadata if payload.metadata is not None else existing.metadata
        )
        now_ts = utc_now_iso()

        prev_state = {"tags": existing.tags, "metadata": existing.metadata}
        new_state = {"tags": new_tags, "metadata": new_metadata}

        updated = self._repo.update_metadata(
            {
                "memory_id": memory_id,
                "tags": new_tags,
                "metadata_json": json.dumps(new_metadata, sort_keys=True),
                "updated_at": now_ts,
                "event_id": self._audit.new_event_id(),
                "reason": payload.reason,
                "previous_state_json": self._audit.serialize_state(prev_state),
                "new_state_json": self._audit.serialize_state(new_state),
            }
        )
        if updated is None:
            raise NotFoundError(f"Memory '{memory_id}' not found.")
        if self._vectors is not None:
            self._vectors.sync_updated_memory(updated, memory_repo=self._repo)
        return updated

    def archive_memory(
        self, memory_id: str, reason: str = "Archived via API"
    ) -> MemoryRecordResponse:
        """Archive a memory non-destructively while preserving history and audit events."""
        existing = self.get_memory(memory_id)
        if existing.status == MemoryStatus.ARCHIVED:
            raise ValidationDomainError(f"Memory '{memory_id}' is already archived.")

        now_ts = utc_now_iso()
        archived = self._repo.archive(
            {
                "memory_id": memory_id,
                "updated_at": now_ts,
                "event_id": self._audit.new_event_id(),
                "reason": reason.strip() or "Archived via API",
                "previous_state_json": self._audit.serialize_state(
                    {"status": existing.status.value}
                ),
                "new_state_json": self._audit.serialize_state({"status": "archived"}),
            }
        )
        if archived is None:
            raise NotFoundError(f"Memory '{memory_id}' not found.")

        if self._vectors is not None:
            self._vectors.sync_archived_memory(memory_id)
        return archived

    def supersede_memory(
        self, old_memory_id: str, payload: MemorySupersedeRequest
    ) -> MemorySupersedeResponse:
        """Atomically close an older memory version and create a superseding version."""
        old_memory = self.get_memory(old_memory_id)
        if old_memory.status in {MemoryStatus.ARCHIVED, MemoryStatus.HISTORICAL, MemoryStatus.REJECTED}:
            raise ValidationDomainError(
                f"Memory '{old_memory_id}' with status '{old_memory.status.value}' cannot be superseded."
            )

        self._sources.get_source(payload.source_id)

        new_memory_id = payload.new_memory_id or self._new_memory_id()
        if new_memory_id == old_memory_id:
            raise ValidationDomainError("A memory cannot supersede itself.")
        if self._repo.get_by_id(new_memory_id) is not None:
            raise DuplicateResourceError(
                f"Memory with memory_id '{new_memory_id}' already exists."
            )

        if payload.context is not None:
            old_ctx_key = build_context_identity(old_memory.context)[3]
            new_ctx_key = build_context_identity(payload.context)[3]
            if old_ctx_key != new_ctx_key:
                raise ValidationDomainError(
                    "Superseding memory context must match the superseded memory's context."
                )

        new_start_dt = parse_temporal_instant(payload.valid_from)
        if old_memory.valid_from is not None:
            old_start_dt = parse_temporal_instant(old_memory.valid_from)
            if old_start_dt is not None and new_start_dt is not None and new_start_dt <= old_start_dt:
                raise ValidationDomainError(
                    "New memory valid_from must occur strictly after the old memory's valid_from "
                    "to prevent invalid or overlapping validity periods."
                )
        if old_memory.valid_until is not None:
            old_end_dt = parse_temporal_instant(old_memory.valid_until)
            if old_end_dt is not None and new_start_dt is not None and new_start_dt > old_end_dt:
                raise ValidationDomainError(
                    "New memory valid_from cannot leave an inconsistent prior valid_until boundary."
                )

        if self._repo.creates_supersedes_cycle(old_memory_id, new_memory_id):
            raise ValidationDomainError("Operation would introduce a SUPERSEDES cycle.")

        now_ts = utc_now_iso()
        new_status = MemoryStatus.CURRENT.value
        if new_start_dt is not None and new_start_dt > parse_temporal_instant(now_ts):  # type: ignore[operator]
            new_status = MemoryStatus.SCHEDULED.value

        normalized_new_value = (
            self._property_engine.normalize_value(old_memory.property, payload.value)
            or payload.value
        )
        tags = payload.tags if payload.tags is not None else old_memory.tags
        params: dict[str, Any] = {
            "old_memory_id": old_memory_id,
            "new_memory_id": new_memory_id,
            "source_id": payload.source_id,
            "value": normalized_new_value,
            "data_type": payload.data_type or old_memory.data_type,
            "raw_text": payload.raw_text,
            "confidence": payload.confidence,
            "new_status": new_status,
            "new_valid_from": payload.valid_from,
            "new_valid_until": payload.valid_until,
            "now_ts": now_ts,
            "tags": tags,
            "metadata_json": json.dumps(payload.metadata, sort_keys=True),
            "reason": payload.reason,
            "old_event_id": self._audit.new_event_id(),
            "new_event_id": self._audit.new_event_id(),
            "new_reason": f"Supersedes {old_memory_id}: {payload.reason}",
            "old_prev_state_json": self._audit.serialize_state(
                {
                    "status": old_memory.status.value,
                    "valid_until": old_memory.valid_until,
                }
            ),
            "old_new_state_json": self._audit.serialize_state(
                {
                    "status": "historical",
                    "valid_until": payload.valid_from,
                    "superseded_by": new_memory_id,
                }
            ),
            "new_state_json": self._audit.serialize_state(
                {
                    "value": normalized_new_value,
                    "status": new_status,
                    "valid_from": payload.valid_from,
                    "supersedes": old_memory_id,
                }
            ),
        }

        result = self._repo.supersede(params)
        if result is None:
            raise NotFoundError(f"Memory '{old_memory_id}' not found.")
        superseded_mem, new_mem, event = result
        if self._vectors is not None:
            self._vectors.sync_updated_memory(superseded_mem, memory_repo=self._repo)
            if self._vectors.has_loaded_embeddings():
                idx_res = self._vectors.index_memory_record(new_mem, memory_repo=self._repo)
                if idx_res.get("indexed"):
                    new_mem = new_mem.model_copy(update={"vector_status": "indexed"})
        return MemorySupersedeResponse(
            superseded_memory=superseded_mem,
            new_memory=new_mem,
            event=event,
        )

    def get_memory_history(self, memory_id: str) -> MemoryHistoryResponse:
        """Retrieve version chain and audit events for a memory."""
        target = self.get_memory(memory_id)
        versions = self._repo.get_version_chain(memory_id)
        events = self._repo.get_events(memory_id)
        return MemoryHistoryResponse(
            memory_id=target.memory_id,
            entity_id=target.entity_id,
            entity=target.entity,
            property=target.property,
            versions=versions or [target],
            events=events,
        )

    def get_memory_events(self, memory_id: str) -> list[MemoryEventResponse]:
        """Return audit events for a memory after verifying it exists."""
        self.get_memory(memory_id)
        return self._repo.get_events(memory_id)
