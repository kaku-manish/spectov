# MemoryMesh — Phase 4 Architecture

**Project:** MemoryMesh — Conflict-Aware Long-Term AI Memory (`SNH-AI-03`)  
**Milestone:** Phase 4 — Conflict Detection, Temporal Reasoning, Confidence Scoring & Intelligent Decision Engine

---

## 1. End-to-End Ingestion & Reasoning Pipeline

Phase 4 connects Phase 3 natural-language extraction (`POST /api/memory/analyze`) and direct claim evaluation (`POST /api/reasoning/evaluate`) to deterministic graph-backed reasoning and confirmation-gated persistence:

1. **Extraction & Normalization (Phase 3 -> Phase 4 Bridge):**
   - `ExtractionEngine` parses natural language via Gemini (`gemini-3.5-flash-lite`) inside prompt-injection delimiters (`<USER_STATEMENT_DATA>`).
   - `PropertyNormalizationEngine` resolves aliases (`db` → `database_version`), enforces single-valued vs. multi-valued cardinality, and compares software versions as string tokens (`"3.10" != "3.1"`), while handling known vendor shorthands (`Postgres` ↔ `PostgreSQL`).
   - `ContextExtractionEngine` canonicalizes explicit dimensions (`env=prod` → `environment=production`) without fabricating unstated scopes.
   - `TemporalExtractionEngine` resolves dates (`day`, `month`, `year`, `relative`, `unknown`) without erasing ambiguity.

2. **Hybrid Candidate Gathering (`ReasoningService`):**
   - `MemoryRepository.find_candidates_by_entity_and_properties()` queries Neo4j for resolved entity/alias matches across canonical and legacy synonymous property names.
   - `SemanticSearchService` merges ChromaDB `memory_embeddings` (`all-MiniLM-L6-v2`) nearest candidates safely without treating embedding cosine similarity as factual confidence.
   - Within multi-fact `POST /api/memory/analyze` batches, earlier facts in the same statement are passed as synthetic intra-batch candidates so self-contradictory statements are detected before confirmation.

3. **Specialized Phase 4 Reasoning Engines (`backend/engines/`):**
   - `ContextReasoningEngine`: Classifies `EXACT_MATCH`, `COMPATIBLE_CONTEXT`, `DIFFERENT_CONTEXT`, `PARTIAL_CONTEXT`, `UNKNOWN_CONTEXT`, or `AMBIGUOUS_CONTEXT`. Missing context never auto-matches an explicit context.
   - `TemporalReasoningEngine`: Evaluates `[valid_from, valid_until)` half-open intervals; separates explicit migrations, temporal progression, out-of-order historical backfills, future scheduled transitions, factual corrections, overlapping contradictions, and invalid intervals (`valid_until <= valid_from`).
   - `DuplicateDetectionEngine`: Requires canonical entity, canonical property, normalized value equality, exact context match, compatible assertion polarity, and non-conflicting temporal status (`same_source_repeat` vs. `independent_source`).
   - `ContradictionDetectionEngine`: Classifies `DIRECT_CONTRADICTION`, `TEMPORAL_UPDATE`, `TEMPORAL_OVERLAP`, `SEMANTIC_DUPLICATE`, `CONTEXT_DIFFERENCE`, `SOURCE_DISAGREEMENT`, `NEGATION_CONFLICT`, `PARTIAL_INFORMATION`, `AMBIGUOUS_ENTITY`, `AMBIGUOUS_CONTEXT`, `INSUFFICIENT_EVIDENCE`, and `NO_CONFLICT`.
   - `ProvenanceReasoningEngine`: Reads server-side `SourceResponse` metadata and `ReasoningPolicyConfig.source_reliability_policy`, ignoring misleading display keywords (`"official"`, `"verified"`), comparing authority margin, and deduplicating repeated claims from the same `source_id`.
   - `ConfidenceScoringEngine`: Computes weighted heuristic evidence strength (`0.35*source + 0.25*corroboration + 0.15*temporal + 0.15*context + 0.10*consistency`) with `high` / `medium` / `low` bands and enumerated `missing_evidence` flags.
   - `DependencyAnalysisEngine`: Cycle-safe BFS across incoming `DEPENDS_ON` edges (`depended_by`) up to `dependency_max_depth` (`<= 5`), flagging impacted entities without cascading speculative property writes.
   - `DecisionExplainer` & `DecisionEngine`: Runs a deterministic 14-step priority order selecting one of 8 operations (`ADD`, `UPDATE`, `MERGE`, `COEXIST`, `REPLACE`, `REJECT`, `DISPUTE`, `FLAG`) with structured reason codes and `ProposedGraphOperation` previews.

4. **Transactional Execution & Vector Sync (`ResolutionService`):**
   - Executed only after human confirmation via `POST /api/decisions/{decision_id}/apply`, `POST /api/memory/confirm` (with `apply_decision=true`), or Conflict Center `POST /api/conflicts/{conflict_id}/resolve`.
   - Enforces idempotency, server-side `confirm_replace=true` + verified-source guardstones for `REPLACE`, non-destructive `historical` archiving on `UPDATE` via `SUPERSEDES`, `Conflict` registration on `DISPUTE`, and ChromaDB synchronization (`index`, `sync_updated_memory`, `sync_archived_memory`).
   - Persists `:MemoryDecision` nodes with `BASED_ON`, `RESULTED_IN`, `EVALUATED`, and `RESOLVED` edges alongside `:MemoryEvent` audit records.

---

## 2. Backend & Frontend Inventory (Phase 4)

| Layer | Modules / Components |
| --- | --- |
| **Config & Schemas** | `backend/config.py`, `backend/.env.example`, `backend/models/{policy,confidence,reasoning,decision,conflict,analysis,memory,relationship}.py` |
| **Engines** | `backend/engines/{property_normalization,context_reasoning,temporal_reasoning,duplicate_detection,contradiction,provenance_reasoning,confidence,dependency_analysis,decision_explainer,decision}.py` |
| **Database & Repos** | `backend/database/{schema_init,graph_queries,phase4_queries}.py`, `backend/repositories/{_decoders,decision_repository,memory_repository,conflict_repository,graph_repository}.py` |
| **Services** | `backend/services/{policy_service,decision_audit_service,reasoning_service,resolution_service,memory_analysis_service,graph_service}.py` |
| **API Routes** | `backend/routes/{reasoning,decisions,conflict}.py` wired in `backend/main.py` |
| **CLI & Benchmark** | `backend/scripts/{evaluate_phase4,evaluate_pending_memories}.py`, `data/sample_memories.json` (`phase4_evaluation_scenarios`) |
| **Frontend UI** | `frontend/src/services/reasoningService.js`, `frontend/src/utils/phase4Formatters.js`, `frontend/src/components/{ConfidenceBreakdown,FactDecisionPanel,ConflictResolutionPanel,Phase4DashboardSection}.jsx`, updates to `AddMemoryPage.jsx`, `ConflictCenterPage.jsx`, `MemoryGraphPage.jsx`, `MemoryTimelinePage.jsx`, `DashboardPage.jsx` |
