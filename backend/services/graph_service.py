"""Service layer for manual conflicts, knowledge graph, timeline, and dashboard data."""

from typing import Any
from uuid import uuid4

from backend.models.conflict import (
    ConflictCreateRequest,
    ConflictListResponse,
    ConflictResponse,
)
from backend.models.context import build_context_identity
from backend.models.relationship import (
    DashboardCounts,
    DashboardResponse,
    GraphResponse,
    TimelineEntryResponse,
    TimelineResponse,
)
from backend.repositories.conflict_repository import ConflictRepository
from backend.repositories.entity_repository import EntityRepository
from backend.repositories.graph_repository import GraphRepository
from backend.repositories.memory_repository import MemoryRepository
from backend.services.audit_service import AuditService
from backend.services.vector_index_service import VectorIndexService
from backend.utils.exceptions import (
    DuplicateResourceError,
    NotFoundError,
    ServiceUnavailableError,
    ValidationDomainError,
)
from backend.utils.status_helpers import utc_now_iso


class GraphService:
    """Coordinates graph visualization, timelines, conflicts, and dashboard summaries."""

    def __init__(
        self,
        *,
        graph_repo: GraphRepository,
        conflict_repo: ConflictRepository,
        memory_repo: MemoryRepository,
        entity_repo: EntityRepository,
        audit_service: AuditService,
        vector_service: VectorIndexService,
        reasoning_service: Any = None,
    ) -> None:
        self._graph_repo = graph_repo
        self._conflict_repo = conflict_repo
        self._memory_repo = memory_repo
        self._entity_repo = entity_repo
        self._audit = audit_service
        self._vectors = vector_service
        self._reasoning = reasoning_service

    def set_reasoning_service(self, reasoning_service: Any) -> None:
        """Attach ReasoningService after initialization cleanly without circular dependencies."""
        self._reasoning = reasoning_service

    @staticmethod
    def _new_conflict_id() -> str:
        return f"CNF-{uuid4().hex[:10].upper()}"

    def _hydrate_conflict(self, conflict: ConflictResponse) -> ConflictResponse:
        existing_mem = self._memory_repo.get_by_id(conflict.existing_memory_id)
        incoming_mem = self._memory_repo.get_by_id(conflict.incoming_memory_id)
        updates: dict[str, Any] = {
            "existing_memory": existing_mem,
            "incoming_memory": incoming_mem,
        }
        if (
            self._reasoning is not None
            and existing_mem is not None
            and incoming_mem is not None
            and conflict.status.value in {"open", "under_review"}
        ):
            try:
                eval_dec = self._reasoning.evaluate_conflict(conflict.conflict_id)
                updates["evaluation"] = eval_dec.model_dump()
                if not conflict.recommended_action:
                    updates["recommended_action"] = eval_dec.recommended_action.value
                if not conflict.recommended_resolution:
                    updates["recommended_resolution"] = eval_dec.explanation
            except Exception:
                pass
        return conflict.model_copy(update=updates)

    def register_conflict(self, payload: ConflictCreateRequest) -> ConflictResponse:
        """Manually register a contradiction between two existing memories."""
        if payload.existing_memory_id == payload.incoming_memory_id:
            raise ValidationDomainError("A memory cannot contradict itself.")

        existing_mem = self._memory_repo.get_by_id(payload.existing_memory_id)
        if existing_mem is None:
            raise NotFoundError(
                f"Existing memory '{payload.existing_memory_id}' not found."
            )

        incoming_mem = self._memory_repo.get_by_id(payload.incoming_memory_id)
        if incoming_mem is None:
            raise NotFoundError(
                f"Incoming memory '{payload.incoming_memory_id}' not found."
            )

        conflict_id = payload.conflict_id or self._new_conflict_id()
        if self._conflict_repo.get_by_id(conflict_id) is not None:
            raise DuplicateResourceError(
                f"Conflict with conflict_id '{conflict_id}' already exists."
            )

        if self._conflict_repo.contradiction_exists(
            payload.incoming_memory_id, payload.existing_memory_id
        ):
            raise DuplicateResourceError(
                f"Contradiction between '{payload.incoming_memory_id}' and "
                f"'{payload.existing_memory_id}' is already registered."
            )

        now_ts = utc_now_iso()
        resolved_at = (
            now_ts if payload.status.value in {"resolved", "dismissed"} else None
        )

        prev_state = {"status": incoming_mem.status.value}
        new_status = "disputed" if payload.mark_incoming_disputed else incoming_mem.status.value
        new_state = {
            "status": new_status,
            "conflict_id": conflict_id,
            "contradicts": payload.existing_memory_id,
        }

        created = self._conflict_repo.create(
            {
                "conflict_id": conflict_id,
                "existing_memory_id": payload.existing_memory_id,
                "incoming_memory_id": payload.incoming_memory_id,
                "conflict_type": payload.conflict_type,
                "status": payload.status.value,
                "description": payload.description,
                "detected_at": now_ts,
                "resolved_at": resolved_at,
                "resolution": payload.resolution,
                "mark_incoming_disputed": payload.mark_incoming_disputed,
                "registration_mode": payload.registration_mode,
                "decision_id": payload.decision_id,
                "recommended_action": payload.recommended_action,
                "recommended_resolution": payload.recommended_resolution,
                "event_id": self._audit.new_event_id(),
                "incoming_prev_status": incoming_mem.status.value,
                "prev_state_json": self._audit.serialize_state(prev_state),
                "new_state_json": self._audit.serialize_state(new_state),
            }
        )
        if payload.mark_incoming_disputed:
            refreshed_incoming = self._memory_repo.get_by_id(payload.incoming_memory_id)
            if refreshed_incoming is not None:
                self._vectors.sync_updated_memory(
                    refreshed_incoming, memory_repo=self._memory_repo
                )
        return self._hydrate_conflict(created)

    def get_conflict(self, conflict_id: str) -> ConflictResponse:
        """Retrieve a conflict record with linked memory summaries."""
        conflict = self._conflict_repo.get_by_id(conflict_id)
        if conflict is None:
            raise NotFoundError(f"Conflict '{conflict_id}' not found.")
        return self._hydrate_conflict(conflict)

    def list_conflicts(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> ConflictListResponse:
        """List manually registered conflicts with hydrated memory details."""
        items, total = self._conflict_repo.list_conflicts(
            status=status, limit=limit, offset=offset
        )
        hydrated = [self._hydrate_conflict(item) for item in items]
        return ConflictListResponse(
            items=hydrated,
            total=total,
            limit=limit,
            offset=offset,
        )

    def get_graph(self, entity_id: str | None = None) -> GraphResponse:
        """Return full knowledge graph or entity-centered subgraph for React Flow."""
        if entity_id is not None:
            entity = self._entity_repo.get_by_id(entity_id)
            if entity is None:
                raise NotFoundError(f"Entity '{entity_id}' not found.")
        graph = self._graph_repo.get_graph(entity_id=entity_id)
        if graph is None:
            raise NotFoundError(f"Entity '{entity_id}' not found.")
        return graph

    def get_entity_timeline(
        self, entity_id: str, context_filter: str | None = None
    ) -> TimelineResponse:
        """Return chronological version timeline for an entity, optionally filtered by context."""
        entity = self._entity_repo.get_by_id(entity_id)
        if entity is None:
            raise NotFoundError(f"Entity '{entity_id}' not found.")

        raw_entries = self._graph_repo.get_entity_timeline(entity_id)
        available_contexts: list[str] = []
        filtered_entries: list[TimelineEntryResponse] = []

        normalized_filter = context_filter.strip().lower() if context_filter and context_filter.strip() else None

        for item in raw_entries:
            mem = item["memory"]
            _, ctx_name, _, ctx_key = build_context_identity(mem.context)
            if ctx_name not in available_contexts:
                available_contexts.append(ctx_name)

            if normalized_filter and (
                normalized_filter != ctx_name.lower()
                and normalized_filter != (mem.context_id or "").lower()
                and normalized_filter != ctx_key.lower()
            ):
                continue

            events = self._memory_repo.get_events(mem.memory_id)
            filtered_entries.append(
                TimelineEntryResponse(
                    memory=mem,
                    supersedes_memory_id=item.get("supersedes_memory_id"),
                    superseded_by_memory_id=item.get("superseded_by_memory_id"),
                    events=events,
                )
            )

        return TimelineResponse(
            entity_id=entity.entity_id,
            canonical_name=entity.canonical_name,
            context_filter=context_filter,
            available_contexts=sorted(available_contexts),
            entries=filtered_entries,
            total=len(filtered_entries),
        )

    def get_dashboard(
        self,
        analysis_metrics: dict[str, Any] | None = None,
        query_metrics: dict[str, Any] | None = None,
    ) -> DashboardResponse:
        """Return real database-driven dashboard counts, indexing summary, and analysis/query metrics."""
        vector_stats = self._vectors.get_collection_stats()
        metrics = analysis_metrics or {
            "total_analysis_requests": 0,
            "successful_analyses": 0,
            "total_extracted_facts": 0,
            "average_extraction_latency_ms": 0.0,
            "recent_analyses": [],
        }
        q_metrics = query_metrics or {
            "total_questions_asked": 0,
            "successfully_answered": 0,
            "insufficient_evidence_responses": 0,
            "conflict_aware_responses": 0,
            "historical_retrieval_requests": 0,
            "context_specific_requests": 0,
            "avg_retrieval_latency_ms": 0.0,
            "avg_generation_latency_ms": 0.0,
            "recent_questions": [],
        }
        try:
            counts = self._graph_repo.get_dashboard_counts()
            recent_events = self._graph_repo.get_recent_events(limit=15)
            reconcile = self._vectors.reconcile(self._memory_repo)
            decision_metrics = (
                self._graph_repo.get_decision_metrics()
                if hasattr(self._graph_repo, "get_decision_metrics")
                else {"decisions_by_operation": {}, "avg_reasoning_latency_ms": 0.0}
            )
            indexing_summary = {
                "indexed_count": reconcile["indexed_count"],
                "pending_index_count": reconcile["pending_index_count"],
                "failed_index_count": reconcile["failed_index_count"],
                "stale_in_chroma_count": reconcile["stale_in_chroma_count"],
                "orphaned_in_chroma_count": reconcile["orphaned_in_chroma_count"],
            }
            return DashboardResponse(
                counts=counts,
                recent_activity=recent_events,
                database_available=True,
                database_message="Connected to Neo4j memory graph.",
                vector_collection=vector_stats,
                indexing_summary=indexing_summary,
                analysis_metrics=metrics,
                decision_metrics=decision_metrics,
                query_metrics=q_metrics,
            )
        except ServiceUnavailableError as exc:
            return DashboardResponse(
                counts=DashboardCounts(),
                recent_activity=[],
                database_available=False,
                database_message=exc.message,
                vector_collection=vector_stats,
                indexing_summary={
                    "indexed_count": 0,
                    "pending_index_count": 0,
                    "failed_index_count": 0,
                    "stale_in_chroma_count": 0,
                    "orphaned_in_chroma_count": 0,
                },
                analysis_metrics=metrics,
                query_metrics=q_metrics,
            )
