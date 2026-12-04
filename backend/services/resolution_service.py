"""Phase 4 transactional decision execution and conflict resolution service."""

from datetime import datetime, timezone
import json
import threading
from typing import Any
from uuid import uuid4

from backend.models.conflict import (
    ConflictCreateRequest,
    ConflictResolveAction,
    ConflictResolveRequest,
    ConflictResponse,
    ConflictStatus,
)
from backend.models.decision import (
    DecisionApplyRequest,
    DecisionApplyResponse,
    DecisionOperation,
    MemoryDecisionResponse,
)
from backend.models.memory import (
    AuditAction,
    MemoryCreateRequest,
    MemoryRecordResponse,
    MemoryStatus,
    MemorySupersedeRequest,
)
from backend.repositories.conflict_repository import ConflictRepository
from backend.repositories.decision_repository import DecisionRepository
from backend.repositories.memory_repository import MemoryRepository
from backend.services.audit_service import AuditService
from backend.services.decision_audit_service import DecisionAuditService
from backend.services.entity_service import EntityService
from backend.services.graph_service import GraphService
from backend.services.memory_service import MemoryService
from backend.services.reasoning_service import ReasoningService
from backend.services.source_service import SourceService
from backend.services.vector_index_service import VectorIndexService
from backend.utils.exceptions import (
    DuplicateResourceError,
    NotFoundError,
    ValidationDomainError,
)
from backend.utils.status_helpers import utc_now_iso


class ResolutionService:
    """Executes confirmed Phase 4 decisions and resolves conflicts atomically across Neo4j and ChromaDB."""

    def __init__(
        self,
        *,
        memory_service: MemoryService,
        entity_service: EntityService,
        source_service: SourceService,
        graph_service: GraphService,
        memory_repo: MemoryRepository,
        conflict_repo: ConflictRepository,
        decision_repo: DecisionRepository | None,
        reasoning_service: ReasoningService,
        vector_service: VectorIndexService,
        audit_service: AuditService,
        decision_audit_service: DecisionAuditService | None = None,
    ) -> None:
        self._memories = memory_service
        self._entities = entity_service
        self._sources = source_service
        self._graph = graph_service
        self._memory_repo = memory_repo
        self._conflict_repo = conflict_repo
        self._decision_repo = decision_repo
        self._reasoning = reasoning_service
        self._vectors = vector_service
        self._audit = audit_service
        self._decision_audit = decision_audit_service
        self._lock = threading.Lock()
        self._used_idempotency_keys: set[str] = set()
        self._in_flight_decisions: set[str] = set()
        self._applied_decisions: set[str] = set()

    @staticmethod
    def _new_memory_id() -> str:
        return f"MEM-{uuid4().hex[:12].upper()}"

    def _create_and_index(
        self,
        *,
        entity: str,
        entity_id: str | None,
        entity_type: str,
        property_name: str,
        value: str,
        data_type: str,
        previous_value: str | None,
        context: dict[str, Any],
        raw_text: str,
        source_id: str,
        confidence: float | None,
        valid_from: str | None,
        valid_until: str | None,
        temporal_expression: str | None,
        temporal_precision: str | None,
        assertion_type: str | None,
        status: MemoryStatus,
        metadata: dict[str, Any],
        index_in_vector: bool = True,
    ) -> tuple[MemoryRecordResponse, list[str]]:
        warnings: list[str] = []
        if valid_from and valid_until and valid_until <= valid_from:
            if status in {
                MemoryStatus.HISTORICAL,
                MemoryStatus.REJECTED,
                MemoryStatus.PENDING_REVIEW,
            }:
                valid_from = None
            else:
                raise ValidationDomainError(
                    f"valid_until ({valid_until}) must occur strictly after valid_from ({valid_from})."
                )
        created = self._memories.create_memory(
            MemoryCreateRequest(
                entity_id=entity_id,
                entity=entity,
                entity_type=entity_type,
                property=property_name,
                value=value,
                data_type=data_type,
                previous_value=previous_value,
                context=context,
                raw_text=raw_text,
                source_id=source_id,
                confidence=confidence,
                valid_from=valid_from,
                valid_until=valid_until,
                event_time=valid_from,
                temporal_expression=temporal_expression,
                temporal_precision=temporal_precision,
                assertion_type=assertion_type,
                status=status,
                tags=[],
                metadata=metadata,
            )
        )
        if index_in_vector:
            idx = self._vectors.index_memory_record(
                created, memory_repo=self._memory_repo
            )
            if idx.get("indexed"):
                created = created.model_copy(update={"vector_status": "indexed"})
            elif idx.get("error"):
                warnings.append(
                    f"Vector index sync warning for {created.memory_id}: {idx['error']}"
                )
        return created, warnings

    def apply_decision(
        self,
        decision_id: str,
        request: DecisionApplyRequest,
        *,
        mark_applied_record: bool = True,
    ) -> DecisionApplyResponse:
        """Apply a persisted Phase 4 MemoryDecision transactionally."""
        decision = self._reasoning.get_decision(decision_id)
        return self.apply_decision_object(
            decision,
            request,
            mark_applied_record=mark_applied_record,
        )

    def apply_decision_object(
        self,
        decision: MemoryDecisionResponse,
        request: DecisionApplyRequest,
        *,
        mark_applied_record: bool = True,
    ) -> DecisionApplyResponse:
        """Execute a Phase 4 decision object across ADD/UPDATE/MERGE/COEXIST/REPLACE/REJECT/DISPUTE/FLAG."""
        with self._lock:
            if (
                decision.execution_status == "applied"
                or decision.decision_id in self._applied_decisions
                or decision.decision_id in self._in_flight_decisions
            ):
                raise DuplicateResourceError(
                    f"Decision '{decision.decision_id}' has already been executed."
                )
            if self._decision_repo is not None:
                existing_record = self._decision_repo.get_by_id(decision.decision_id)
                if existing_record is not None and existing_record.execution_status == "applied":
                    self._applied_decisions.add(decision.decision_id)
                    raise DuplicateResourceError(
                        f"Decision '{decision.decision_id}' has already been executed."
                    )
            if request.idempotency_key:
                if request.idempotency_key in self._used_idempotency_keys:
                    raise DuplicateResourceError(
                        f"Duplicate execution blocked for idempotency_key '{request.idempotency_key}'."
                    )
                self._used_idempotency_keys.add(request.idempotency_key)
            self._in_flight_decisions.add(decision.decision_id)

        try:
            result = self._execute_decision_object(
                decision,
                request,
                mark_applied_record=mark_applied_record,
            )
            if result.applied_action != DecisionOperation.FLAG:
                with self._lock:
                    self._applied_decisions.add(decision.decision_id)
            return result
        finally:
            with self._lock:
                self._in_flight_decisions.discard(decision.decision_id)

    def _execute_decision_object(
        self,
        decision: MemoryDecisionResponse,
        request: DecisionApplyRequest,
        *,
        mark_applied_record: bool = True,
    ) -> DecisionApplyResponse:
        action = request.selected_action or decision.recommended_action
        inc = dict(decision.incoming_memory or {})
        source_id = request.source_id or str(inc.get("source_id") or "")
        if not source_id:
            raise ValidationDomainError("Decision lacks a valid source_id.")
        incoming_source = self._sources.get_source(source_id)

        entity = str(inc.get("entity") or "")
        entity_id = inc.get("entity_id")
        entity_type = str(inc.get("entity_type") or "concept")
        prop = str(inc.get("property") or "")
        val = str(inc.get("value") or "")
        data_type = str(inc.get("data_type") or "string")
        previous_value = inc.get("previous_value")
        context = dict(inc.get("context") or {})
        raw_text = str(inc.get("raw_text") or f"{entity} {prop} {val}")
        valid_from = inc.get("valid_from")
        valid_until = inc.get("valid_until")
        temporal_expression = inc.get("temporal_expression")
        temporal_precision = inc.get("temporal_precision")
        assertion_type = inc.get("assertion_type") or "affirmed"
        actor = (request.actor or "user").strip() or "user"
        reason = (request.reason or decision.explanation)[:500]
        target_id = request.target_memory_id or (
            decision.matched_memory_ids[0] if decision.matched_memory_ids else None
        )

        stored_memories: list[MemoryRecordResponse] = []
        superseded_mem: MemoryRecordResponse | None = None
        corrected_mem: MemoryRecordResponse | None = None
        conflict_id: str | None = None
        warnings = list(decision.warnings)
        conf_score = float(decision.confidence.confidence_score)
        now_ts = utc_now_iso()

        base_meta = {
            "decision_id": decision.decision_id,
            "decision_action": action.value,
            "conflict_type": decision.conflict_type.value,
            "confidence_score": conf_score,
            "strength_band": decision.confidence.strength_band,
            "policy_version": decision.policy_version,
            "actor": actor,
        }

        if action in {DecisionOperation.ADD, DecisionOperation.COEXIST}:
            proposed = str(inc.get("proposed_status") or "current")
            if action == DecisionOperation.COEXIST:
                status_enum = MemoryStatus.CURRENT
            elif proposed == "scheduled":
                status_enum = MemoryStatus.SCHEDULED
            elif proposed == "historical":
                status_enum = MemoryStatus.HISTORICAL
            elif proposed == "pending_review":
                status_enum = MemoryStatus.PENDING_REVIEW
            else:
                status_enum = MemoryStatus.CURRENT

            created, idx_warn = self._create_and_index(
                entity=entity,
                entity_id=entity_id,
                entity_type=entity_type,
                property_name=prop,
                value=val,
                data_type=data_type,
                previous_value=previous_value,
                context=context,
                raw_text=raw_text,
                source_id=source_id,
                confidence=conf_score,
                valid_from=valid_from,
                valid_until=valid_until,
                temporal_expression=temporal_expression,
                temporal_precision=temporal_precision,
                assertion_type=assertion_type,
                status=status_enum,
                metadata=base_meta,
                index_in_vector=True,
            )
            warnings.extend(idx_warn)
            stored_memories.append(created)

        elif action == DecisionOperation.MERGE:
            if not target_id:
                raise ValidationDomainError("MERGE requires a target_memory_id.")
            target_mem = self._memories.get_memory(target_id)
            existing_sup = list(
                (target_mem.metadata or {}).get("supporting_source_ids") or []
            )
            if target_mem.source_id not in existing_sup:
                existing_sup.insert(0, target_mem.source_id)
            same_source = source_id in existing_sup
            if not same_source:
                existing_sup.append(source_id)
                new_confidence = round(
                    max(float(target_mem.confidence or 0.0), conf_score), 4
                )
            else:
                # Same-source repeats must NOT artificially inflate confidence.
                new_confidence = (
                    float(target_mem.confidence)
                    if target_mem.confidence is not None
                    else conf_score
                )
                warnings.append(
                    "Same source_id merged cleanly without increasing confidence score."
                )

            merged_meta = {
                **(target_mem.metadata or {}),
                "supporting_source_ids": existing_sup,
                "corroboration_count": len(existing_sup),
                "last_merged_decision_id": decision.decision_id,
            }
            updated_mem = self._memory_repo.add_supporting_evidence(
                {
                    "target_memory_id": target_mem.memory_id,
                    "confidence": new_confidence,
                    "metadata_json": json.dumps(merged_meta, sort_keys=True),
                    "updated_at": now_ts,
                    "event_id": self._audit.new_event_id(),
                    "reason": reason,
                    "previous_state_json": self._audit.serialize_state(
                        {
                            "confidence": target_mem.confidence,
                            "supporting_source_ids": (target_mem.metadata or {}).get(
                                "supporting_source_ids", [target_mem.source_id]
                            ),
                        }
                    ),
                    "new_state_json": self._audit.serialize_state(
                        {
                            "confidence": new_confidence,
                            "supporting_source_ids": existing_sup,
                        }
                    ),
                }
            )
            if updated_mem is None:
                raise NotFoundError(f"Target memory '{target_id}' not found.")
            self._vectors.sync_updated_memory(updated_mem, memory_repo=self._memory_repo)
            stored_memories.append(updated_mem)

        elif action == DecisionOperation.UPDATE:
            if not target_id:
                raise ValidationDomainError("UPDATE requires a target_memory_id.")
            target_mem = self._memories.get_memory(target_id)
            effective_from = valid_from or now_ts
            sup_res = self._memories.supersede_memory(
                target_id,
                MemorySupersedeRequest(
                    value=val,
                    data_type=data_type,
                    raw_text=raw_text,
                    source_id=source_id,
                    context=context,
                    valid_from=effective_from,
                    valid_until=valid_until,
                    confidence=conf_score,
                    tags=target_mem.tags,
                    metadata={**base_meta, "supersedes_memory_id": target_id},
                    reason=reason[:400],
                ),
            )
            superseded_mem = sup_res.superseded_memory
            stored_memories.append(sup_res.new_memory)

        elif action == DecisionOperation.REPLACE:
            if not request.confirm_replace:
                raise ValidationDomainError(
                    "REPLACE requires explicit confirmation (confirm_replace=true)."
                )
            if actor.lower() == "system":
                raise ValidationDomainError(
                    "Automatic system processes cannot execute REPLACE without human confirmation."
                )
            if not target_id:
                raise ValidationDomainError("REPLACE requires a target_memory_id.")
            target_mem = self._memories.get_memory(target_id)
            if target_mem.source_verified and not incoming_source.verified:
                raise ValidationDomainError(
                    "An unverified source cannot replace a verified active memory; register DISPUTE or verify the source first."
                )

            new_mem_id = self._new_memory_id()
            corr_res = self._memory_repo.correct_memory(
                {
                    "old_memory_id": target_mem.memory_id,
                    "new_memory_id": new_mem_id,
                    "source_id": source_id,
                    "value": val,
                    "data_type": data_type,
                    "raw_text": raw_text,
                    "confidence": conf_score,
                    "valid_from": valid_from or target_mem.valid_from,
                    "valid_until": valid_until,
                    "temporal_expression": temporal_expression,
                    "temporal_precision": temporal_precision,
                    "assertion_type": assertion_type,
                    "now_ts": now_ts,
                    "tags": target_mem.tags,
                    "metadata_json": json.dumps(
                        {**base_meta, "corrects_memory_id": target_mem.memory_id},
                        sort_keys=True,
                    ),
                    "reason": reason,
                    "old_event_id": self._audit.new_event_id(),
                    "new_event_id": self._audit.new_event_id(),
                    "old_prev_status": target_mem.status.value,
                    "new_reason": f"Factual correction replacing {target_mem.memory_id}: {reason}",
                    "old_prev_state_json": self._audit.serialize_state(
                        {"status": target_mem.status.value, "value": target_mem.value}
                    ),
                    "old_new_state_json": self._audit.serialize_state(
                        {"status": "archived", "corrected_by": new_mem_id}
                    ),
                    "new_state_json": self._audit.serialize_state(
                        {"status": "current", "value": val, "corrects": target_mem.memory_id}
                    ),
                }
            )
            if corr_res is None:
                raise NotFoundError(f"Target memory '{target_id}' not found.")
            old_archived, new_corrected, _ = corr_res
            corrected_mem = old_archived
            self._vectors.sync_archived_memory(old_archived.memory_id)
            idx = self._vectors.index_memory_record(
                new_corrected, memory_repo=self._memory_repo
            )
            if idx.get("indexed"):
                new_corrected = new_corrected.model_copy(update={"vector_status": "indexed"})
            stored_memories.append(new_corrected)

        elif action == DecisionOperation.DISPUTE:
            created, idx_warn = self._create_and_index(
                entity=entity,
                entity_id=entity_id,
                entity_type=entity_type,
                property_name=prop,
                value=val,
                data_type=data_type,
                previous_value=previous_value,
                context=context,
                raw_text=raw_text,
                source_id=source_id,
                confidence=conf_score,
                valid_from=valid_from,
                valid_until=valid_until,
                temporal_expression=temporal_expression,
                temporal_precision=temporal_precision,
                assertion_type=assertion_type,
                status=MemoryStatus.PENDING_REVIEW,
                metadata=base_meta,
                index_in_vector=True,
            )
            warnings.extend(idx_warn)
            stored_memories.append(created)
            if target_id and not self._conflict_repo.contradiction_exists(
                created.memory_id, target_id
            ):
                cf = self._graph.register_conflict(
                    ConflictCreateRequest(
                        existing_memory_id=target_id,
                        incoming_memory_id=created.memory_id,
                        conflict_type=decision.conflict_type.value,
                        description=reason,
                        status=ConflictStatus.OPEN,
                        mark_incoming_disputed=False,
                        registration_mode="auto",
                        decision_id=decision.decision_id,
                        recommended_action=decision.recommended_action.value,
                        recommended_resolution=decision.explanation,
                    )
                )
                conflict_id = cf.conflict_id

        elif action == DecisionOperation.REJECT:
            created, idx_warn = self._create_and_index(
                entity=entity,
                entity_id=entity_id,
                entity_type=entity_type,
                property_name=prop,
                value=val,
                data_type=data_type,
                previous_value=previous_value,
                context=context,
                raw_text=raw_text,
                source_id=source_id,
                confidence=conf_score,
                valid_from=valid_from,
                valid_until=valid_until,
                temporal_expression=temporal_expression,
                temporal_precision=temporal_precision,
                assertion_type=assertion_type,
                status=MemoryStatus.REJECTED,
                metadata=base_meta,
                index_in_vector=False,
            )
            warnings.extend(idx_warn)
            stored_memories.append(created)

        else:  # FLAG
            created, idx_warn = self._create_and_index(
                entity=entity,
                entity_id=entity_id,
                entity_type=entity_type,
                property_name=prop,
                value=val,
                data_type=data_type,
                previous_value=previous_value,
                context=context,
                raw_text=raw_text,
                source_id=source_id,
                confidence=conf_score,
                valid_from=valid_from,
                valid_until=valid_until,
                temporal_expression=temporal_expression,
                temporal_precision=temporal_precision,
                assertion_type=assertion_type,
                status=MemoryStatus.PENDING_REVIEW,
                metadata=base_meta,
                index_in_vector=True,
            )
            warnings.extend(idx_warn)
            stored_memories.append(created)

        exec_status = (
            "rejected"
            if action == DecisionOperation.REJECT
            else ("flagged" if action == DecisionOperation.FLAG else "applied")
        )
        resulting_ids = [m.memory_id for m in stored_memories]
        created_conflict_ids = [conflict_id] if conflict_id else []

        updated_decision = decision
        if mark_applied_record and self._decision_repo is not None:
            saved = self._decision_repo.mark_executed(
                decision,
                selected_action=action.value,
                execution_status=exec_status,
                executed_at=now_ts,
                actor=actor,
                resulting_memory_ids=resulting_ids,
                created_conflict_ids=created_conflict_ids,
            )
            if saved is not None:
                updated_decision = saved

        if self._decision_audit is not None:
            action_audit_map = {
                DecisionOperation.ADD: AuditAction.MEMORY_ADDED,
                DecisionOperation.COEXIST: AuditAction.MEMORY_ADDED,
                DecisionOperation.MERGE: AuditAction.DUPLICATE_MERGED,
                DecisionOperation.UPDATE: AuditAction.MEMORY_SUPERSEDED,
                DecisionOperation.REPLACE: AuditAction.FACT_CORRECTED,
                DecisionOperation.DISPUTE: AuditAction.MEMORY_DISPUTED,
                DecisionOperation.REJECT: AuditAction.CLAIM_REJECTED,
                DecisionOperation.FLAG: AuditAction.REVIEW_REQUIRED,
            }
            self._decision_audit.record_event(
                action=action_audit_map.get(action, AuditAction.REASONING_COMPLETED),
                target_id=resulting_ids[0] if resulting_ids else decision.decision_id,
                reason=reason,
                new_status=exec_status,
                new_state={
                    "decision_id": decision.decision_id,
                    "applied_action": action.value,
                    "actor": actor,
                    "resulting_memory_ids": resulting_ids,
                    "conflict_id": conflict_id,
                },
            )

        return DecisionApplyResponse(
            decision=updated_decision,
            applied_action=action,
            stored_memories=stored_memories,
            superseded_memory=superseded_mem,
            corrected_memory=corrected_mem,
            conflict_id=conflict_id,
            affected_entities=decision.affected_entities,
            warnings=list(dict.fromkeys(warnings)),
        )

    def resolve_conflict(
        self, conflict_id: str, request: ConflictResolveRequest
    ) -> ConflictResponse:
        """Resolve an active Conflict node transactionally across Neo4j and ChromaDB."""
        conflict = self._conflict_repo.get_by_id(conflict_id)
        if conflict is None:
            raise NotFoundError(f"Conflict '{conflict_id}' not found.")

        existing_mem = self._memories.get_memory(conflict.existing_memory_id)
        incoming_mem = self._memories.get_memory(conflict.incoming_memory_id)
        now_ts = utc_now_iso()
        actor = (request.actor or "user").strip() or "user"

        conflict_status = ConflictStatus.RESOLVED.value
        existing_new_status: str | None = None
        existing_valid_until: str | None = None
        incoming_new_status: str | None = None
        create_supersedes = False

        if request.action == ConflictResolveAction.RETAIN_EXISTING:
            existing_new_status = MemoryStatus.CURRENT.value
            incoming_new_status = MemoryStatus.REJECTED.value
        elif request.action == ConflictResolveAction.ACCEPT_INCOMING_CORRECTION:
            if not request.confirm_replace:
                raise ValidationDomainError(
                    "Accepting incoming replacement over existing active memory requires confirm_replace=true."
                )
            existing_new_status = MemoryStatus.HISTORICAL.value
            existing_valid_until = incoming_mem.valid_from or now_ts
            incoming_new_status = MemoryStatus.CURRENT.value
            create_supersedes = True
        elif request.action == ConflictResolveAction.COEXIST_CONTEXTS:
            existing_new_status = MemoryStatus.CURRENT.value
            incoming_new_status = MemoryStatus.CURRENT.value
        elif request.action == ConflictResolveAction.REQUEST_MORE_EVIDENCE:
            conflict_status = ConflictStatus.UNDER_REVIEW.value
            incoming_new_status = MemoryStatus.PENDING_REVIEW.value
        else:  # DISMISS_CLAIM
            conflict_status = ConflictStatus.DISMISSED.value
            incoming_new_status = MemoryStatus.REJECTED.value

        resolved = self._conflict_repo.resolve_conflict(
            {
                "conflict_id": conflict_id,
                "conflict_status": conflict_status,
                "resolved_at": now_ts if conflict_status in {"resolved", "dismissed"} else None,
                "resolution": request.reason,
                "resolution_action": request.action.value,
                "actor": actor,
                "decision_id": conflict.decision_id,
                "existing_new_status": existing_new_status,
                "existing_valid_until": existing_valid_until,
                "incoming_new_status": incoming_new_status,
                "create_supersedes": create_supersedes,
                "event_id": self._audit.new_event_id(),
                "incoming_prev_status": incoming_mem.status.value,
                "prev_state_json": self._audit.serialize_state(
                    {
                        "conflict_status": conflict.status.value,
                        "existing_status": existing_mem.status.value,
                        "incoming_status": incoming_mem.status.value,
                    }
                ),
                "new_state_json": self._audit.serialize_state(
                    {
                        "conflict_status": conflict_status,
                        "resolution_action": request.action.value,
                        "existing_status": existing_new_status or existing_mem.status.value,
                        "incoming_status": incoming_new_status or incoming_mem.status.value,
                    }
                ),
            }
        )
        if resolved is None:
            raise NotFoundError(f"Conflict '{conflict_id}' not found.")

        updated_existing = self._memory_repo.get_by_id(conflict.existing_memory_id)
        updated_incoming = self._memory_repo.get_by_id(conflict.incoming_memory_id)

        # Keep ChromaDB vector store consistent with resolved Neo4j states
        if updated_existing is not None:
            self._vectors.sync_updated_memory(
                updated_existing, memory_repo=self._memory_repo
            )
        if updated_incoming is not None:
            if updated_incoming.status == MemoryStatus.REJECTED:
                self._vectors.sync_archived_memory(updated_incoming.memory_id)
            else:
                self._vectors.sync_updated_memory(
                    updated_incoming, memory_repo=self._memory_repo
                )

        if self._decision_audit is not None:
            self._decision_audit.record_event(
                action=AuditAction.CONFLICT_RESOLVED,
                target_id=conflict_id,
                reason=request.reason,
                previous_status=conflict.status.value,
                new_status=conflict_status,
                new_state={
                    "conflict_id": conflict_id,
                    "action": request.action.value,
                    "actor": actor,
                },
            )

        return resolved.model_copy(
            update={
                "existing_memory": updated_existing,
                "incoming_memory": updated_incoming,
            }
        )
