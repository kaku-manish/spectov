"""Parameterized Cypher queries for Phase 4 reasoning, decisions, corrections, and conflict resolution."""

FIND_CANDIDATE_MEMORIES_BY_ENTITY_AND_PROPERTY = """
MATCH (e:Entity)-[:HAS_MEMORY]->(m:Memory)-[:DERIVED_FROM]->(s:Source)
MATCH (m)-[:VALID_IN]->(c:Context)
WHERE (
        ($entity_id IS NOT NULL AND e.entity_id = $entity_id)
        OR e.normalized_name = $normalized_name
        OR $normalized_name IN coalesce(e.normalized_aliases, [])
      )
  AND ($properties IS NULL OR size($properties) = 0 OR m.property IN $properties)
  AND m.status <> 'archived'
RETURN m, e, s, c
ORDER BY m.recorded_at DESC
LIMIT $limit
"""

RECORD_MERGE_SUPPORT = """
MATCH (target:Memory {memory_id: $target_memory_id})
MATCH (e:Entity)-[:HAS_MEMORY]->(target)
MATCH (target)-[:DERIVED_FROM]->(s:Source)
MATCH (target)-[:VALID_IN]->(c:Context)
SET target.confidence = $confidence,
    target.metadata_json = $metadata_json,
    target.updated_at = $updated_at
CREATE (ev:MemoryEvent {
    event_id: $event_id,
    action: 'DUPLICATE_MERGED',
    memory_id: target.memory_id,
    timestamp: $updated_at,
    reason: $reason,
    previous_status: target.status,
    new_status: target.status,
    previous_state_json: $previous_state_json,
    new_state_json: $new_state_json
})
CREATE (target)-[:HAS_EVENT]->(ev)
RETURN target AS m, e, s, c
"""

CORRECT_MEMORY_TRANSACTION = """
MATCH (old:Memory {memory_id: $old_memory_id})
MATCH (e:Entity)-[:HAS_MEMORY]->(old)
MATCH (old)-[:DERIVED_FROM]->(old_s:Source)
MATCH (old)-[:VALID_IN]->(c:Context)
MATCH (new_s:Source {source_id: $source_id})
SET old.status = 'archived',
    old.updated_at = $now_ts,
    old.vector_status = 'archived'
CREATE (new:Memory {
    memory_id: $new_memory_id,
    property: old.property,
    value: $value,
    data_type: $data_type,
    raw_text: $raw_text,
    confidence: $confidence,
    status: 'current',
    valid_from: $valid_from,
    valid_until: $valid_until,
    event_time: $valid_from,
    temporal_expression: $temporal_expression,
    temporal_precision: $temporal_precision,
    assertion_type: $assertion_type,
    previous_value: old.value,
    recorded_at: $now_ts,
    updated_at: null,
    version: coalesce(old.version, 1) + 1,
    tags: $tags,
    metadata_json: $metadata_json,
    vector_status: 'pending_index'
})
CREATE (e)-[:HAS_MEMORY]->(new)
CREATE (new)-[:DERIVED_FROM]->(new_s)
CREATE (new)-[:VALID_IN]->(c)
CREATE (new)-[:SUPERSEDES {created_at: $now_ts, reason: $reason, event_type: 'factual_correction'}]->(old)
CREATE (ev_old:MemoryEvent {
    event_id: $old_event_id,
    action: 'FACT_CORRECTED',
    memory_id: old.memory_id,
    timestamp: $now_ts,
    reason: $reason,
    previous_status: $old_prev_status,
    new_status: 'archived',
    previous_state_json: $old_prev_state_json,
    new_state_json: $old_new_state_json
})
CREATE (old)-[:HAS_EVENT]->(ev_old)
CREATE (ev_new:MemoryEvent {
    event_id: $new_event_id,
    action: 'CREATED',
    memory_id: new.memory_id,
    timestamp: $now_ts,
    reason: $new_reason,
    previous_status: null,
    new_status: 'current',
    previous_state_json: null,
    new_state_json: $new_state_json
})
CREATE (new)-[:HAS_EVENT]->(ev_new)
RETURN old, new, e, old_s, new_s, c, ev_old
"""

CREATE_MEMORY_DECISION = """
MERGE (d:MemoryDecision {decision_id: $decision_id})
SET d.recommended_action = $recommended_action,
    d.selected_action = $selected_action,
    d.conflict_type = $conflict_type,
    d.confidence_score = $confidence_score,
    d.strength_band = $strength_band,
    d.policy_version = $policy_version,
    d.execution_status = $execution_status,
    d.requires_review = $requires_review,
    d.created_at = coalesce(d.created_at, $created_at),
    d.executed_at = $executed_at,
    d.actor = $actor,
    d.matched_memory_ids = $matched_memory_ids,
    d.resulting_memory_ids = $resulting_memory_ids,
    d.created_conflict_ids = $created_conflict_ids,
    d.reason_codes = $reason_codes,
    d.reasoning_latency_ms = $reasoning_latency_ms,
    d.explanation = $explanation,
    d.decision_payload_json = $decision_payload_json
WITH d
UNWIND CASE WHEN size($matched_memory_ids) = 0 THEN [null] ELSE $matched_memory_ids END AS mid
OPTIONAL MATCH (m:Memory {memory_id: mid})
FOREACH (_ IN CASE WHEN m IS NOT NULL THEN [1] ELSE [] END |
    MERGE (d)-[:BASED_ON]->(m)
)
RETURN DISTINCT d
"""

GET_DECISION_BY_ID = """
MATCH (d:MemoryDecision {decision_id: $decision_id})
RETURN d
"""

COUNT_DECISIONS = """
MATCH (d:MemoryDecision)
WHERE ($action IS NULL OR d.recommended_action = $action OR d.selected_action = $action)
  AND ($execution_status IS NULL OR d.execution_status = $execution_status)
RETURN count(d) AS total
"""

LIST_DECISIONS = """
MATCH (d:MemoryDecision)
WHERE ($action IS NULL OR d.recommended_action = $action OR d.selected_action = $action)
  AND ($execution_status IS NULL OR d.execution_status = $execution_status)
RETURN d
ORDER BY d.created_at DESC, d.decision_id DESC
SKIP $offset
LIMIT $limit
"""

UPDATE_DECISION_EXECUTION = """
MATCH (d:MemoryDecision {decision_id: $decision_id})
SET d.selected_action = $selected_action,
    d.execution_status = $execution_status,
    d.executed_at = $executed_at,
    d.actor = $actor,
    d.resulting_memory_ids = $resulting_memory_ids,
    d.created_conflict_ids = $created_conflict_ids,
    d.decision_payload_json = $decision_payload_json
WITH d
UNWIND CASE WHEN size($resulting_memory_ids) = 0 THEN [null] ELSE $resulting_memory_ids END AS rmid
OPTIONAL MATCH (rm:Memory {memory_id: rmid})
FOREACH (_ IN CASE WHEN rm IS NOT NULL THEN [1] ELSE [] END |
    MERGE (d)-[:RESULTED_IN]->(rm)
)
WITH d
OPTIONAL MATCH (cf:Conflict {conflict_id: $conflict_id_resolved})
FOREACH (_ IN CASE WHEN cf IS NOT NULL THEN [1] ELSE [] END |
    MERGE (d)-[:RESOLVED]->(cf)
)
RETURN DISTINCT d
"""

RESOLVE_CONFLICT_TRANSACTION = """
MATCH (cf:Conflict {conflict_id: $conflict_id})
MATCH (ex:Memory {memory_id: cf.existing_memory_id})
MATCH (inc:Memory {memory_id: cf.incoming_memory_id})
SET cf.status = $conflict_status,
    cf.resolved_at = $resolved_at,
    cf.resolution = $resolution,
    cf.resolution_action = $resolution_action,
    cf.actor = $actor,
    cf.decision_id = coalesce($decision_id, cf.decision_id)
FOREACH (_ IN CASE WHEN $existing_new_status IS NOT NULL THEN [1] ELSE [] END |
    SET ex.status = $existing_new_status,
        ex.valid_until = coalesce($existing_valid_until, ex.valid_until),
        ex.updated_at = $resolved_at
)
FOREACH (_ IN CASE WHEN $incoming_new_status IS NOT NULL THEN [1] ELSE [] END |
    SET inc.status = $incoming_new_status,
        inc.updated_at = $resolved_at
)
FOREACH (_ IN CASE WHEN $create_supersedes THEN [1] ELSE [] END |
    MERGE (inc)-[sup:SUPERSEDES]->(ex)
    ON CREATE SET sup.created_at = $resolved_at, sup.reason = $resolution
)
CREATE (ev:MemoryEvent {
    event_id: $event_id,
    action: 'CONFLICT_RESOLVED',
    memory_id: cf.incoming_memory_id,
    timestamp: $resolved_at,
    reason: $resolution,
    previous_status: $incoming_prev_status,
    new_status: coalesce($incoming_new_status, inc.status),
    previous_state_json: $prev_state_json,
    new_state_json: $new_state_json
})
CREATE (inc)-[:HAS_EVENT]->(ev)
WITH cf
OPTIONAL MATCH (d:MemoryDecision {decision_id: $decision_id})
FOREACH (_ IN CASE WHEN d IS NOT NULL THEN [1] ELSE [] END |
    MERGE (d)-[:RESOLVED]->(cf)
)
RETURN cf
"""

GET_DECISION_DASHBOARD_STATS = """
OPTIONAL MATCH (d:MemoryDecision)
WITH count(d) AS total_decisions,
     avg(coalesce(d.reasoning_latency_ms, 0.0)) AS avg_latency,
     collect(d.recommended_action) AS actions
OPTIONAL MATCH (cf:Conflict)
WHERE cf.status = 'resolved'
WITH total_decisions, avg_latency, actions, count(cf) AS resolved_conflicts
OPTIONAL MATCH (m:Memory)
WHERE coalesce(m.vector_status, 'pending_index') <> 'indexed' AND m.status <> 'archived'
RETURN total_decisions,
       avg_latency,
       actions,
       resolved_conflicts,
       count(m) AS pending_vector_sync
"""
