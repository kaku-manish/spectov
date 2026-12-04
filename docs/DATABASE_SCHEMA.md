# MemoryMesh — Database Schema & Dual-Store Architecture

**Project:** MemoryMesh — Conflict-Aware Long-Term AI Memory (`SNH-AI-03`)  
**Authoritative Graph Store:** Neo4j (Configured via `NEO4J_URI`; tested Cypher schema compatible with AuraDB and local Neo4j `5.26-community`)  
**Derived Semantic Index:** ChromaDB `PersistentClient` (`memory_embeddings` HNSW cosine collection, `sentence-transformers/all-MiniLM-L6-v2`, 384 dims)

---

## 1. Architectural Invariant: Authoritative Graph vs. Derived Vector Store

MemoryMesh strictly separates transactional state from semantic lookup:
1. **Neo4j Knowledge Graph** ([schema_init.py](file:///d:/spectov/backend/database/schema_init.py), [graph_queries.py](file:///d:/spectov/backend/database/graph_queries.py), [phase4_queries.py](file:///d:/spectov/backend/database/phase4_queries.py)) is the single source of truth for entity identities, factual values, temporal intervals `[valid_from, valid_until)`, scoped contexts, source provenance, conflicts, decision records, and immutable audit events.
2. **ChromaDB Persistent Vector Index** ([chroma_db.py](file:///d:/spectov/backend/database/chroma_db.py)) is a derived semantic retrieval index. Every vector candidate retrieved from ChromaDB is re-hydrated from Neo4j by `memory_id` before ranking or synthesis. Memories marked `status='archived'` are excluded (`vector_status='archived'`) from active semantic retrieval.

```mermaid
erDiagram
    Entity ||--o{ Memory : "HAS_MEMORY"
    Entity ||--o{ Entity : "DEPENDS_ON"
    Memory }o--|| Source : "DERIVED_FROM"
    Memory }o--|| Context : "VALID_IN"
    Memory ||--o{ MemoryEvent : "HAS_EVENT"
    Memory }o--o| Memory : "SUPERSEDES"
    Memory }o--o| Memory : "CONTRADICTS"
    Memory }o--o| Memory : "SUPPORTS"
    Conflict }o--|| Memory : "INVOLVES"
    MemoryDecision }o--o{ Memory : "BASED_ON"
    MemoryDecision }o--o{ Memory : "RESULTED_IN"
    MemoryDecision }o--o| Conflict : "RESOLVED"
```

---

## 2. Neo4j Graph Node Labels & Verified Properties

### `:Entity`
Canonical entity registry supporting deterministic lexical/alias normalization and transitive dependency tracking:
- `entity_id` *(unique)*, `canonical_name`, `normalized_name`, `entity_type`, `aliases` *(string list)*, `normalized_aliases` *(string list)*, `description`, `created_at`

### `:Memory`
Versioned, context-scoped, source-linked factual claim:
- `memory_id` *(unique)*, `property` *(canonical `snake_case`)*, `value`, `data_type`, `raw_text`, `confidence`
- `status`: `'current' | 'historical' | 'disputed' | 'pending_review' | 'scheduled' | 'rejected' | 'archived'`
- Temporal bounds & extraction metadata: `valid_from`, `valid_until`, `event_time`, `temporal_expression`, `temporal_precision`, `assertion_type`, `previous_value`
- Audit & vector sync state: `analysis_id`, `recorded_at`, `updated_at`, `version`, `tags`, `metadata_json`, `vector_status`, `embedding_model`

### `:Source`
Server-side provenance record used for authority comparisons and corroboration checks:
- `source_id` *(unique)*, `source_name`, `source_type`, `reliability_score`, `verified`, `description`, `created_at`

### `:Context`
Normalized validity scope (default `{}` for unscoped facts):
- `context_id` *(unique)*, `context_name`, `context_type`, `normalized_key`, `context_json`, `description`

### `:Conflict`
Explicitly registered disagreement between active/incoming memories:
- `conflict_id` *(unique)*, `existing_memory_id`, `incoming_memory_id`, `conflict_type`, `status`, `description`, `detected_at`, `resolved_at`, `resolution`, `resolution_action`, `actor`, `registration_mode`, `decision_id`, `recommended_action`, `recommended_resolution`

### `:MemoryEvent`
Append-only audit trail linked to `:Memory` via `HAS_EVENT`:
- `event_id` *(unique)*, `action` (`CREATED`, `METADATA_UPDATED`, `ARCHIVED`, `SUPERSEDED`, `CONFLICT_REGISTERED`, `CONFLICT_RESOLVED`, `DUPLICATE_MERGED`, `FACT_CORRECTED`, `RELATIONSHIP_CREATED`), `memory_id`, `timestamp`, `reason`, `previous_status`, `new_status`, `previous_state_json`, `new_state_json`

### `:MemoryDecision`
Persisted Phase 4 reasoning ledger record:
- `decision_id` *(unique)*, `recommended_action`, `selected_action`, `conflict_type`, `confidence_score`, `strength_band`, `policy_version`, `execution_status`, `requires_review`, `created_at`, `executed_at`, `actor`, `matched_memory_ids`, `resulting_memory_ids`, `created_conflict_ids`, `reason_codes`, `reasoning_latency_ms`, `explanation`, `decision_payload_json`

---

## 3. Graph Relationships (Verified in Cypher Queries)

| Relationship | Direction | Purpose | Key Properties |
| --- | --- | --- | --- |
| `HAS_MEMORY` | `(:Entity)-[:HAS_MEMORY]->(:Memory)` | Links entity to its facts | — |
| `DERIVED_FROM` | `(:Memory)-[:DERIVED_FROM]->(:Source)` | Provenance attribution | — |
| `VALID_IN` | `(:Memory)-[:VALID_IN]->(:Context)` | Explicit scope attachment | — |
| `HAS_EVENT` | `(:Memory)-[:HAS_EVENT]->(:MemoryEvent)` | Immutable lifecycle audit trail | — |
| `SUPERSEDES` | `(:Memory)-[:SUPERSEDES]->(:Memory)` | Temporal evolution & factual corrections | `created_at`, `reason`, `event_type` *(optional: `'factual_correction'`)* |
| `CONTRADICTS` | `(:Memory)-[:CONTRADICTS]->(:Memory)` | Direct claim conflict edge | `conflict_id`, `created_at` |
| `SUPPORTS` | `(:Memory)-[:SUPPORTS]->(:Memory)` | Corroborating evidence link | `created_at`, `reason` |
| `DEPENDS_ON` | `(:Entity)-[:DEPENDS_ON]->(:Entity)` | Structural dependency DAG/graph (`depth <= 5`) | `relationship_type`, `description`, `created_at` |
| `INVOLVES` | `(:Conflict)-[:INVOLVES]->(:Memory)` | Connects conflict node to involved claims | `role` (`'existing'` \| `'incoming'`) |
| `BASED_ON` | `(:MemoryDecision)-[:BASED_ON]->(:Memory)` | Existing memories inspected during reasoning | — |
| `RESULTED_IN` | `(:MemoryDecision)-[:RESULTED_IN]->(:Memory)` | Memory records produced/updated by apply | — |
| `RESOLVED` | `(:MemoryDecision)-[:RESOLVED]->(:Conflict)` | Links resolution decision to resolved conflict | — |

*(Note: `GET_FULL_GRAPH` and `GET_ENTITY_SUBGRAPH` in [graph_queries.py](file:///d:/spectov/backend/database/graph_queries.py) also permit traversing `EVALUATED` alongside the active edge set above.)*

---

## 4. Constraints & Indexes ([schema_init.py](file:///d:/spectov/backend/database/schema_init.py))

Idempotently applied via `initialize_neo4j_schema` (`7` uniqueness constraints + `15` property indexes):

### Uniqueness Constraints (`7`)
1. `entity_id_unique` on `(:Entity).entity_id`
2. `memory_id_unique` on `(:Memory).memory_id`
3. `source_id_unique` on `(:Source).source_id`
4. `context_id_unique` on `(:Context).context_id`
5. `conflict_id_unique` on `(:Conflict).conflict_id`
6. `event_id_unique` on `(:MemoryEvent).event_id`
7. `decision_id_unique` on `(:MemoryDecision).decision_id`

### Property Indexes (`15`)
- **Entity:** `entity_canonical_name_idx` (`canonical_name`), `entity_normalized_name_idx` (`normalized_name`)
- **Memory:** `memory_status_idx` (`status`), `memory_property_idx` (`property`), `memory_valid_from_idx` (`valid_from`), `memory_valid_until_idx` (`valid_until`), `memory_recorded_at_idx` (`recorded_at`)
- **Context:** `context_normalized_key_idx` (`normalized_key`)
- **Source:** `source_type_idx` (`source_type`)
- **Conflict:** `conflict_status_idx` (`status`)
- **MemoryEvent:** `event_memory_id_idx` (`memory_id`), `event_timestamp_idx` (`timestamp`)
- **MemoryDecision:** `decision_action_idx` (`recommended_action`), `decision_created_at_idx` (`created_at`), `decision_status_idx` (`execution_status`)

---

## 5. ChromaDB Vector Collection Schema ([chroma_db.py](file:///d:/spectov/backend/database/chroma_db.py))

- **Collection Name:** `memory_embeddings`
- **Similarity Metric / Metadata:** `"hnsw:space": "cosine"`, `"schema_version": "phase2"`, `embedding_function=None` (explicit CPU embeddings generated via `sentence-transformers/all-MiniLM-L6-v2`, `384` dimensions)
- **Persistence Directory:** `CHROMA_PATH` (`./storage/chroma` relative to `backend/`; mounted volume `/app/backend/storage/chroma` in Docker)
- **Synchronization Guarantees:**
  - `RECONCILE` / backfill queries non-archived memories and marks deleted/archived vector entries cleanly.
  - Seed dataset verification parity: `30` backup records (`1` intentionally `archived`) <-> **`29`** active vectors in `memory_embeddings`.
  - Isolated Live Demo Lab sessions and Phase 7 evaluation runners allocate separate temporary ChromaDB directories so production vectors are never polluted.
