"""Parameterized Cypher queries for MemoryMesh Neo4j graph operations."""

# ---------------------------------------------------------------------------
# Entity & Dependency Queries
# ---------------------------------------------------------------------------

FIND_ENTITY_BY_ID = """
MATCH (e:Entity {entity_id: $entity_id})
OPTIONAL MATCH (e)-[:HAS_MEMORY]->(m:Memory)
RETURN e, count(m) AS memory_count
"""

FIND_ENTITY_BY_NORMALIZED_OR_ALIAS = """
MATCH (e:Entity)
WHERE e.normalized_name = $normalized_name
   OR $normalized_name IN coalesce(e.normalized_aliases, [])
OPTIONAL MATCH (e)-[:HAS_MEMORY]->(m:Memory)
RETURN e, count(m) AS memory_count
LIMIT 1
"""

CREATE_ENTITY = """
CREATE (e:Entity {
    entity_id: $entity_id,
    canonical_name: $canonical_name,
    normalized_name: $normalized_name,
    entity_type: $entity_type,
    aliases: $aliases,
    normalized_aliases: $normalized_aliases,
    description: $description,
    created_at: $created_at
})
RETURN e, 0 AS memory_count
"""

LIST_ENTITIES = """
MATCH (e:Entity)
WHERE ($search IS NULL OR toLower(e.canonical_name) CONTAINS toLower($search)
       OR toLower(e.normalized_name) CONTAINS toLower($search))
OPTIONAL MATCH (e)-[:HAS_MEMORY]->(m:Memory)
WITH e, count(m) AS memory_count
ORDER BY e.canonical_name ASC
SKIP $offset
LIMIT $limit
RETURN e, memory_count
"""

COUNT_ENTITIES = """
MATCH (e:Entity)
WHERE ($search IS NULL OR toLower(e.canonical_name) CONTAINS toLower($search)
       OR toLower(e.normalized_name) CONTAINS toLower($search))
RETURN count(e) AS total
"""

CREATE_ENTITY_DEPENDENCY = """
MATCH (src:Entity {entity_id: $source_entity_id})
MATCH (dst:Entity {entity_id: $target_entity_id})
OPTIONAL MATCH (src)-[existing:DEPENDS_ON]->(dst)
WITH src, dst, existing
WHERE existing IS NULL
CREATE (src)-[r:DEPENDS_ON {
    relationship_type: $relationship_type,
    description: $description,
    created_at: $created_at
}]->(dst)
RETURN src.entity_id AS source_entity_id,
       src.canonical_name AS source_name,
       dst.entity_id AS target_entity_id,
       dst.canonical_name AS target_name,
       r.relationship_type AS relationship_type,
       r.description AS description
"""

CHECK_DEPENDENCY_EXISTS = """
MATCH (src:Entity {entity_id: $source_entity_id})-[r:DEPENDS_ON]->(dst:Entity {entity_id: $target_entity_id})
RETURN count(r) > 0 AS exists
"""

GET_OUTGOING_DEPENDENCIES = """
MATCH path = (src:Entity {entity_id: $entity_id})-[:DEPENDS_ON*1..5]->(dst:Entity)
WHERE src <> dst
WITH dst, min(length(path)) AS depth,
     [rel IN relationships(path) | rel.description][0] AS description
MATCH (src:Entity {entity_id: $entity_id})
RETURN src.entity_id AS source_entity_id,
       src.canonical_name AS source_name,
       dst.entity_id AS target_entity_id,
       dst.canonical_name AS target_name,
       'DEPENDS_ON' AS relationship_type,
       depth,
       description
ORDER BY depth ASC, dst.canonical_name ASC
"""

GET_INCOMING_DEPENDENCIES = """
MATCH path = (src:Entity)-[:DEPENDS_ON*1..5]->(dst:Entity {entity_id: $entity_id})
WHERE src <> dst
WITH src, min(length(path)) AS depth,
     [rel IN relationships(path) | rel.description][0] AS description
MATCH (dst:Entity {entity_id: $entity_id})
RETURN src.entity_id AS source_entity_id,
       src.canonical_name AS source_name,
       dst.entity_id AS target_entity_id,
       dst.canonical_name AS target_name,
       'DEPENDS_ON' AS relationship_type,
       depth,
       description
ORDER BY depth ASC, src.canonical_name ASC
"""

# ---------------------------------------------------------------------------
# Source Provenance Queries
# ---------------------------------------------------------------------------

FIND_SOURCE_BY_ID = """
MATCH (s:Source {source_id: $source_id})
OPTIONAL MATCH (m:Memory)-[:DERIVED_FROM]->(s)
RETURN s, count(m) AS memory_count
"""

CREATE_SOURCE = """
CREATE (s:Source {
    source_id: $source_id,
    source_name: $source_name,
    source_type: $source_type,
    reliability_score: $reliability_score,
    verified: $verified,
    description: $description,
    created_at: $created_at
})
RETURN s, 0 AS memory_count
"""

LIST_SOURCES = """
MATCH (s:Source)
OPTIONAL MATCH (m:Memory)-[:DERIVED_FROM]->(s)
WITH s, count(m) AS memory_count
ORDER BY s.source_name ASC
RETURN s, memory_count
"""

# ---------------------------------------------------------------------------
# Memory, Context & Audit Event Queries
# ---------------------------------------------------------------------------

CREATE_MEMORY_WITH_RELATIONS = """
MATCH (e:Entity {entity_id: $entity_id})
MATCH (s:Source {source_id: $source_id})
MERGE (c:Context {context_id: $context_id})
ON CREATE SET
    c.context_name = $context_name,
    c.context_type = $context_type,
    c.normalized_key = $normalized_key,
    c.context_json = $context_json,
    c.description = $context_description
CREATE (m:Memory {
    memory_id: $memory_id,
    property: $property,
    value: $value,
    data_type: $data_type,
    raw_text: $raw_text,
    confidence: $confidence,
    status: $status,
    valid_from: $valid_from,
    valid_until: $valid_until,
    event_time: $event_time,
    temporal_expression: $temporal_expression,
    temporal_precision: $temporal_precision,
    assertion_type: $assertion_type,
    previous_value: $previous_value,
    analysis_id: $analysis_id,
    recorded_at: $recorded_at,
    updated_at: $updated_at,
    version: $version,
    tags: $tags,
    metadata_json: $metadata_json,
    vector_status: $vector_status,
    embedding_model: $embedding_model
})
CREATE (e)-[:HAS_MEMORY]->(m)
CREATE (m)-[:DERIVED_FROM]->(s)
CREATE (m)-[:VALID_IN]->(c)
CREATE (ev:MemoryEvent {
    event_id: $event_id,
    action: $event_action,
    memory_id: $memory_id,
    timestamp: $recorded_at,
    reason: $event_reason,
    previous_status: null,
    new_status: $status,
    previous_state_json: null,
    new_state_json: $new_state_json
})
CREATE (m)-[:HAS_EVENT]->(ev)
RETURN m, e, s, c
"""

GET_MEMORY_BY_ID = """
MATCH (m:Memory {memory_id: $memory_id})
MATCH (e:Entity)-[:HAS_MEMORY]->(m)
MATCH (m)-[:DERIVED_FROM]->(s:Source)
MATCH (m)-[:VALID_IN]->(c:Context)
RETURN m, e, s, c
"""

LIST_MEMORIES = """
MATCH (e:Entity)-[:HAS_MEMORY]->(m:Memory)-[:DERIVED_FROM]->(s:Source)
MATCH (m)-[:VALID_IN]->(c:Context)
WHERE ($search IS NULL
       OR toLower(e.canonical_name) CONTAINS toLower($search)
       OR toLower(m.property) CONTAINS toLower($search)
       OR toLower(m.value) CONTAINS toLower($search)
       OR toLower(m.raw_text) CONTAINS toLower($search))
  AND ($status IS NULL OR m.status = $status)
  AND ($context_filter IS NULL
       OR toLower(c.context_name) CONTAINS toLower($context_filter)
       OR toLower(c.normalized_key) CONTAINS toLower($context_filter)
       OR c.context_id = $context_filter)
  AND ($source_id IS NULL OR s.source_id = $source_id)
  AND ($entity_id IS NULL OR e.entity_id = $entity_id)
  AND ($date_from IS NULL OR (m.valid_from IS NOT NULL AND m.valid_from >= $date_from))
  AND ($date_to IS NULL OR (m.valid_from IS NOT NULL AND m.valid_from <= $date_to))
WITH m, e, s, c
ORDER BY m.recorded_at DESC, m.memory_id ASC
SKIP $offset
LIMIT $limit
RETURN m, e, s, c
"""

COUNT_MEMORIES = """
MATCH (e:Entity)-[:HAS_MEMORY]->(m:Memory)-[:DERIVED_FROM]->(s:Source)
MATCH (m)-[:VALID_IN]->(c:Context)
WHERE ($search IS NULL
       OR toLower(e.canonical_name) CONTAINS toLower($search)
       OR toLower(m.property) CONTAINS toLower($search)
       OR toLower(m.value) CONTAINS toLower($search)
       OR toLower(m.raw_text) CONTAINS toLower($search))
  AND ($status IS NULL OR m.status = $status)
  AND ($context_filter IS NULL
       OR toLower(c.context_name) CONTAINS toLower($context_filter)
       OR toLower(c.normalized_key) CONTAINS toLower($context_filter)
       OR c.context_id = $context_filter)
  AND ($source_id IS NULL OR s.source_id = $source_id)
  AND ($entity_id IS NULL OR e.entity_id = $entity_id)
  AND ($date_from IS NULL OR (m.valid_from IS NOT NULL AND m.valid_from >= $date_from))
  AND ($date_to IS NULL OR (m.valid_from IS NOT NULL AND m.valid_from <= $date_to))
RETURN count(m) AS total
"""

UPDATE_MEMORY_METADATA = """
MATCH (m:Memory {memory_id: $memory_id})
MATCH (e:Entity)-[:HAS_MEMORY]->(m)
MATCH (m)-[:DERIVED_FROM]->(s:Source)
MATCH (m)-[:VALID_IN]->(c:Context)
SET m.tags = $tags,
    m.metadata_json = $metadata_json,
    m.updated_at = $updated_at
CREATE (ev:MemoryEvent {
    event_id: $event_id,
    action: 'METADATA_UPDATED',
    memory_id: $memory_id,
    timestamp: $updated_at,
    reason: $reason,
    previous_status: m.status,
    new_status: m.status,
    previous_state_json: $previous_state_json,
    new_state_json: $new_state_json
})
CREATE (m)-[:HAS_EVENT]->(ev)
RETURN m, e, s, c
"""

ARCHIVE_MEMORY = """
MATCH (m:Memory {memory_id: $memory_id})
MATCH (e:Entity)-[:HAS_MEMORY]->(m)
MATCH (m)-[:DERIVED_FROM]->(s:Source)
MATCH (m)-[:VALID_IN]->(c:Context)
WITH m, e, s, c, m.status AS prev_status
SET m.status = 'archived',
    m.updated_at = $updated_at,
    m.vector_status = 'archived'
CREATE (ev:MemoryEvent {
    event_id: $event_id,
    action: 'ARCHIVED',
    memory_id: $memory_id,
    timestamp: $updated_at,
    reason: $reason,
    previous_status: prev_status,
    new_status: 'archived',
    previous_state_json: $previous_state_json,
    new_state_json: $new_state_json
})
CREATE (m)-[:HAS_EVENT]->(ev)
RETURN m, e, s, c
"""

SUPERSEDE_MEMORY_TRANSACTION = """
MATCH (old:Memory {memory_id: $old_memory_id})
MATCH (e:Entity)-[:HAS_MEMORY]->(old)
MATCH (old)-[:VALID_IN]->(c:Context)
MATCH (old)-[:DERIVED_FROM]->(old_s:Source)
MATCH (new_s:Source {source_id: $source_id})
WITH old, e, c, old_s, new_s, old.status AS prev_status, old.valid_until AS prev_valid_until
SET old.status = 'historical',
    old.valid_until = $new_valid_from,
    old.updated_at = $now_ts
CREATE (new:Memory {
    memory_id: $new_memory_id,
    property: old.property,
    value: $value,
    data_type: $data_type,
    raw_text: $raw_text,
    confidence: $confidence,
    status: $new_status,
    valid_from: $new_valid_from,
    valid_until: $new_valid_until,
    recorded_at: $now_ts,
    updated_at: null,
    version: old.version + 1,
    tags: $tags,
    metadata_json: $metadata_json,
    vector_status: 'pending_index',
    embedding_model: null
})
CREATE (e)-[:HAS_MEMORY]->(new)
CREATE (new)-[:DERIVED_FROM]->(new_s)
CREATE (new)-[:VALID_IN]->(c)
CREATE (new)-[:SUPERSEDES {created_at: $now_ts, reason: $reason}]->(old)
CREATE (ev_old:MemoryEvent {
    event_id: $old_event_id,
    action: 'SUPERSEDED',
    memory_id: old.memory_id,
    timestamp: $now_ts,
    reason: $reason,
    previous_status: prev_status,
    new_status: 'historical',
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
    new_status: $new_status,
    previous_state_json: null,
    new_state_json: $new_state_json
})
CREATE (new)-[:HAS_EVENT]->(ev_new)
RETURN old, old_s, new, new_s, e, c, ev_old
"""

CHECK_SUPERSEDES_CYCLE = """
MATCH (target:Memory {memory_id: $target_id})
MATCH (candidate:Memory {memory_id: $candidate_id})
RETURN exists((target)-[:SUPERSEDES*1..20]->(candidate)) AS creates_cycle
"""

GET_MEMORY_EVENTS = """
MATCH (m:Memory {memory_id: $memory_id})-[:HAS_EVENT]->(ev:MemoryEvent)
RETURN ev
ORDER BY ev.timestamp DESC, ev.event_id DESC
"""

GET_MEMORY_VERSION_CHAIN = """
MATCH (target:Memory {memory_id: $memory_id})
OPTIONAL MATCH (newer:Memory)-[:SUPERSEDES*0..20]->(target)
OPTIONAL MATCH (target)-[:SUPERSEDES*0..20]->(older:Memory)
WITH collect(DISTINCT newer) + collect(DISTINCT older) AS all_versions
UNWIND all_versions AS m
WITH DISTINCT m
WHERE m IS NOT NULL
MATCH (e:Entity)-[:HAS_MEMORY]->(m)-[:DERIVED_FROM]->(s:Source)
MATCH (m)-[:VALID_IN]->(c:Context)
RETURN m, e, s, c
ORDER BY m.version ASC, m.recorded_at ASC
"""

# ---------------------------------------------------------------------------
# Conflict Queries
# ---------------------------------------------------------------------------

CHECK_CONTRADICTION_EXISTS = """
MATCH (m1:Memory {memory_id: $incoming_memory_id})-[r:CONTRADICTS]-(m2:Memory {memory_id: $existing_memory_id})
RETURN count(r) > 0 AS exists
"""

CREATE_CONFLICT_TRANSACTION = """
MATCH (existing:Memory {memory_id: $existing_memory_id})
MATCH (incoming:Memory {memory_id: $incoming_memory_id})
CREATE (cf:Conflict {
    conflict_id: $conflict_id,
    existing_memory_id: $existing_memory_id,
    incoming_memory_id: $incoming_memory_id,
    conflict_type: $conflict_type,
    status: $status,
    description: $description,
    detected_at: $detected_at,
    resolved_at: $resolved_at,
    resolution: $resolution,
    registration_mode: coalesce($registration_mode, 'manual'),
    decision_id: $decision_id,
    recommended_action: $recommended_action,
    recommended_resolution: $recommended_resolution
})
CREATE (cf)-[:INVOLVES {role: 'existing'}]->(existing)
CREATE (cf)-[:INVOLVES {role: 'incoming'}]->(incoming)
MERGE (incoming)-[c_rel:CONTRADICTS]->(existing)
ON CREATE SET c_rel.conflict_id = $conflict_id, c_rel.created_at = $detected_at
FOREACH (_ IN CASE WHEN $mark_incoming_disputed THEN [1] ELSE [] END |
    SET incoming.status = 'disputed', incoming.updated_at = $detected_at
)
CREATE (ev:MemoryEvent {
    event_id: $event_id,
    action: 'CONFLICT_REGISTERED',
    memory_id: $incoming_memory_id,
    timestamp: $detected_at,
    reason: $description,
    previous_status: $incoming_prev_status,
    new_status: CASE WHEN $mark_incoming_disputed THEN 'disputed' ELSE $incoming_prev_status END,
    previous_state_json: $prev_state_json,
    new_state_json: $new_state_json
})
CREATE (incoming)-[:HAS_EVENT]->(ev)
RETURN cf
"""

GET_CONFLICT_BY_ID = """
MATCH (cf:Conflict {conflict_id: $conflict_id})
RETURN cf
"""

LIST_CONFLICTS = """
MATCH (cf:Conflict)
WHERE ($status IS NULL OR cf.status = $status)
RETURN cf
ORDER BY cf.detected_at DESC, cf.conflict_id DESC
SKIP $offset
LIMIT $limit
"""

COUNT_CONFLICTS = """
MATCH (cf:Conflict)
WHERE ($status IS NULL OR cf.status = $status)
RETURN count(cf) AS total
"""

# ---------------------------------------------------------------------------
# Graph Visualization, Timeline & Dashboard Queries
# ---------------------------------------------------------------------------

GET_FULL_GRAPH = """
MATCH (n)
WHERE n:Entity OR n:Memory OR n:Source OR n:Context OR n:Conflict OR n:MemoryDecision
WITH collect(DISTINCT n) AS nodes
UNWIND nodes AS a
OPTIONAL MATCH (a)-[r]->(b)
WHERE b IN nodes
  AND type(r) IN [
    'HAS_MEMORY', 'DERIVED_FROM', 'VALID_IN', 'SUPERSEDES',
    'CONTRADICTS', 'SUPPORTS', 'DEPENDS_ON', 'INVOLVES',
    'EVALUATED', 'RESULTED_IN', 'BASED_ON', 'RESOLVED'
  ]
WITH nodes, [item IN collect(DISTINCT {rel: r, src: a, dst: b}) WHERE item.rel IS NOT NULL] AS rels
RETURN nodes, rels
"""

GET_ENTITY_SUBGRAPH = """
MATCH (center:Entity {entity_id: $entity_id})
OPTIONAL MATCH (center)-[:HAS_MEMORY]->(m:Memory)
OPTIONAL MATCH (m)-[:DERIVED_FROM]->(s:Source)
OPTIONAL MATCH (m)-[:VALID_IN]->(c:Context)
OPTIONAL MATCH (cf:Conflict)-[:INVOLVES]->(m)
OPTIONAL MATCH (cf)-[:INVOLVES]->(other_m:Memory)
OPTIONAL MATCH (other_e:Entity)-[:HAS_MEMORY]->(other_m)
OPTIONAL MATCH (d:MemoryDecision)-[:BASED_ON|RESULTED_IN]->(m)
OPTIONAL MATCH (center)-[:DEPENDS_ON]->(dep_out:Entity)
OPTIONAL MATCH (dep_in:Entity)-[:DEPENDS_ON]->(center)
WITH [center]
     + collect(DISTINCT m)
     + collect(DISTINCT s)
     + collect(DISTINCT c)
     + collect(DISTINCT cf)
     + collect(DISTINCT d)
     + collect(DISTINCT other_m)
     + collect(DISTINCT other_e)
     + collect(DISTINCT dep_out)
     + collect(DISTINCT dep_in) AS raw_nodes
UNWIND raw_nodes AS n
WITH collect(DISTINCT n) AS nodes
UNWIND nodes AS a
OPTIONAL MATCH (a)-[r]->(b)
WHERE b IN nodes
  AND type(r) IN [
    'HAS_MEMORY', 'DERIVED_FROM', 'VALID_IN', 'SUPERSEDES',
    'CONTRADICTS', 'SUPPORTS', 'DEPENDS_ON', 'INVOLVES',
    'EVALUATED', 'RESULTED_IN', 'BASED_ON', 'RESOLVED'
  ]
WITH nodes, [item IN collect(DISTINCT {rel: r, src: a, dst: b}) WHERE item.rel IS NOT NULL] AS rels
RETURN nodes, rels
"""

GET_ENTITY_TIMELINE = """
MATCH (e:Entity {entity_id: $entity_id})-[:HAS_MEMORY]->(m:Memory)-[:DERIVED_FROM]->(s:Source)
MATCH (m)-[:VALID_IN]->(c:Context)
OPTIONAL MATCH (m)-[:SUPERSEDES]->(older:Memory)
OPTIONAL MATCH (newer:Memory)-[:SUPERSEDES]->(m)
RETURN m, e, s, c, older.memory_id AS supersedes_memory_id, newer.memory_id AS superseded_by_memory_id
ORDER BY coalesce(m.valid_from, m.recorded_at) ASC, m.version ASC, m.recorded_at ASC
"""

GET_DASHBOARD_COUNTS = """
OPTIONAL MATCH (m:Memory)
WITH count(m) AS total_memories,
     sum(CASE WHEN m.status = 'current' THEN 1 ELSE 0 END) AS current_memories,
     sum(CASE WHEN m.status = 'historical' THEN 1 ELSE 0 END) AS historical_memories,
     sum(CASE WHEN m.status = 'disputed' THEN 1 ELSE 0 END) AS disputed_memories,
     sum(CASE WHEN m.status = 'pending_review' THEN 1 ELSE 0 END) AS pending_review_memories,
     sum(CASE WHEN m.status = 'scheduled' THEN 1 ELSE 0 END) AS scheduled_memories,
     sum(CASE WHEN m.status = 'rejected' THEN 1 ELSE 0 END) AS rejected_memories,
     sum(CASE WHEN m.status = 'archived' THEN 1 ELSE 0 END) AS archived_memories
OPTIONAL MATCH (e:Entity)
WITH total_memories, current_memories, historical_memories, disputed_memories,
     pending_review_memories, scheduled_memories, rejected_memories, archived_memories,
     count(e) AS total_entities
OPTIONAL MATCH (s:Source)
WITH total_memories, current_memories, historical_memories, disputed_memories,
     pending_review_memories, scheduled_memories, rejected_memories, archived_memories,
     total_entities, count(s) AS total_sources
OPTIONAL MATCH (cf:Conflict)
WITH total_memories, current_memories, historical_memories, disputed_memories,
     pending_review_memories, scheduled_memories, rejected_memories, archived_memories,
     total_entities, total_sources,
     count(cf) AS total_conflicts,
     sum(CASE WHEN cf.status IN ['open', 'under_review'] THEN 1 ELSE 0 END) AS open_conflicts
OPTIONAL MATCH ()-[r]->()
RETURN total_memories, current_memories, historical_memories, disputed_memories,
       pending_review_memories, scheduled_memories, rejected_memories, archived_memories,
       total_entities, total_sources, total_conflicts, open_conflicts,
       count(r) AS total_graph_relationships
"""

GET_RECENT_EVENTS = """
MATCH (ev:MemoryEvent)
RETURN ev
ORDER BY ev.timestamp DESC, ev.event_id DESC
LIMIT $limit
"""

GET_MEMORIES_FOR_RECONCILIATION = """
MATCH (e:Entity)-[:HAS_MEMORY]->(m:Memory)-[:DERIVED_FROM]->(s:Source)
MATCH (m)-[:VALID_IN]->(c:Context)
RETURN m.memory_id AS memory_id,
       e.entity_id AS entity_id,
       e.canonical_name AS entity,
       m.property AS property,
       m.value AS value,
       m.raw_text AS raw_text,
       m.status AS status,
       m.version AS version,
       m.recorded_at AS recorded_at,
       m.updated_at AS updated_at,
       s.source_id AS source_id,
       c.context_id AS context_id,
       c.normalized_key AS context_key,
       c.context_json AS context_json,
       coalesce(m.vector_status, 'pending_index') AS vector_status,
       m.embedding_model AS embedding_model
"""

UPDATE_MEMORY_VECTOR_STATUS = """
MATCH (m:Memory {memory_id: $memory_id})
SET m.vector_status = $vector_status,
    m.embedding_model = $embedding_model
RETURN m.memory_id AS memory_id, m.vector_status AS vector_status
"""

ADD_ENTITY_ALIAS = """
MATCH (e:Entity {entity_id: $entity_id})
WITH e,
     CASE WHEN $alias IN coalesce(e.aliases, []) THEN coalesce(e.aliases, []) ELSE coalesce(e.aliases, []) + [$alias] END AS next_aliases,
     CASE WHEN $normalized_alias IN coalesce(e.normalized_aliases, []) THEN coalesce(e.normalized_aliases, []) ELSE coalesce(e.normalized_aliases, []) + [$normalized_alias] END AS next_norm
SET e.aliases = next_aliases,
    e.normalized_aliases = next_norm
RETURN e
"""

CREATE_STANDALONE_EVENT = """
CREATE (ev:MemoryEvent {
    event_id: $event_id,
    action: $action,
    memory_id: $target_id,
    timestamp: $timestamp,
    reason: $reason,
    previous_status: $previous_status,
    new_status: $new_status,
    previous_state_json: $previous_state_json,
    new_state_json: $new_state_json
})
RETURN ev
"""

CREATE_SUPPORTS_RELATIONSHIP = """
MATCH (src:Memory {memory_id: $source_memory_id})
MATCH (dst:Memory {memory_id: $target_memory_id})
OPTIONAL MATCH (src)-[existing:SUPPORTS]->(dst)
WITH src, dst, existing
WHERE existing IS NULL
CREATE (src)-[r:SUPPORTS {created_at: $created_at, reason: $reason}]->(dst)
CREATE (ev:MemoryEvent {
    event_id: $event_id,
    action: 'RELATIONSHIP_CREATED',
    memory_id: src.memory_id,
    timestamp: $created_at,
    reason: $reason,
    previous_status: src.status,
    new_status: src.status,
    previous_state_json: null,
    new_state_json: $new_state_json
})
CREATE (src)-[:HAS_EVENT]->(ev)
RETURN src.memory_id AS source_memory_id, dst.memory_id AS target_memory_id, ev
"""

MIGRATE_MEMORY_PROPERTY_VALUE = """
MATCH (m:Memory {memory_id: $memory_id})
MATCH (e:Entity)-[:HAS_MEMORY]->(m)
MATCH (m)-[:DERIVED_FROM]->(s:Source)
MATCH (m)-[:VALID_IN]->(c:Context)
SET m.property = $property,
    m.value = $value,
    m.metadata_json = $metadata_json,
    m.updated_at = $updated_at,
    m.vector_status = 'stale'
CREATE (ev:MemoryEvent {
    event_id: $event_id,
    action: 'METADATA_UPDATED',
    memory_id: $memory_id,
    timestamp: $updated_at,
    reason: $reason,
    previous_status: m.status,
    new_status: m.status,
    previous_state_json: $previous_state_json,
    new_state_json: $new_state_json
})
CREATE (m)-[:HAS_EVENT]->(ev)
RETURN m, e, s, c
"""

