# MemoryMesh — Phase 5 Architecture

**Project:** MemoryMesh — Conflict-Aware Long-Term AI Memory (`SNH-AI-03`)  
**Milestone:** Phase 5 — Context-Aware Retrieval, Evidence-Based Question Answering & Ask MemoryMesh  
**Date:** `2026-12-03`

---

## 1. End-to-End Retrieval & Question Answering Pipeline

Phase 5 connects Phases 1–4's authoritative graph and semantic vector index to a read-only, citation-verified conversational QA assistant (`Ask MemoryMesh`):

1. **Query Understanding (`QueryIntentClassifier` + `QueryUnderstandingEngine`):**
   - Classifies incoming questions into 14 structured intents (`current_fact`, `historical_fact`, `temporal_range`, `memory_history`, `context_specific`, `conflict_inspection`, `source_provenance`, `confidence_explanation`, `decision_explanation`, `dependency_impact`, `entity_summary`, `comparison`, `general_memory_search`, `unknown_intent`).
   - Resolves known canonical entities and registered aliases from `EntityRepository`, extracts unknown proper-noun targets (`Server Q`, `Mars Base Alpha`) without letting unrelated vector hits pollute them, normalizes requested properties via `PropertyNormalizationEngine`, extracts explicit context scopes via `ContextExtractionEngine`, and parses explicit/relative temporal windows via `TemporalExtractionEngine`.
   - Resolves conversational follow-ups (`"What about development?"`, `"What was it using before the upgrade?"`) from session metadata stored strictly in memory by `ConversationService`.
   - Uses bounded Gemini JSON fallback (`backend/prompts/query_understanding.txt`) inside `<USER_QUESTION_DATA>` prompt-injection delimiters only when deterministic parsing leaves entities/properties unresolved and fallback is allowed.

2. **Dual-Path Hybrid Candidate Retrieval (`GraphRetrievalEngine` + `HybridRetrievalEngine`):**
   - **Authoritative Graph Path:** Queries `MemoryRepository` across resolved `entity_id`s, synonym properties, or explicit contexts, while collecting related `Conflict` records, Phase 4 `:MemoryDecision` audit records, `SUPERSEDES` version chains, and bounded `DEPENDS_ON` upstream dependency impact chains (`max_depth=3`).
   - **Semantic Vector Path:** Embeds the user's question with CPU `sentence-transformers/all-MiniLM-L6-v2` (384 dims) and queries ChromaDB `memory_embeddings`. Every vector candidate is re-hydrated exclusively via `MemoryRepository.get_by_id(...)` so stale vector metadata never overrides graph state.
   - **Target Entity Alignment Guard:** Prevents vector hits belonging to unrelated entities from leaking into entity-specific queries, and excludes low-similarity (`< 0.30`) vector noise when neither entities nor properties matched.

3. **Three-Stage Eligibility Filtering & Multi-Factor Ranking:**
   - **Property Alignment:** Excludes unrelated attributes when the question asks about a specific normalized property (unless querying summaries, dependencies, or open search).
   - **Conflict-Aware Eligibility (`ConflictAwareRetrievalFilter`):** Separates authoritative `current`/`historical` claims from `disputed`, `pending_review`, `uncertain`, `negated`, `rejected`, and `archived` records, restricting `rejected`/`archived` retrieval to decision/conflict audits.
   - **Context Filtering (`ContextRetrievalFilter`):** Excludes incompatible contexts (e.g., `development` vs. `production`), prefers exact scoped matches over global (`{}`) defaults (`0.45` fallback score), and detects multi-context ambiguity to trigger clarification prompts rather than silently picking one environment.
   - **Temporal Filtering (`TemporalRetrievalFilter`):** Evaluates `[valid_from, valid_until)` half-open intervals, reconstructs historical point-in-time truths (`as_of_date`), keeps `scheduled` future migrations out of current answers, excludes corrected/replaced erroneous assertions, and flags `temporal_precision="unknown"` records with explicit limitations.
   - **Explainable Ranking (`MemoryRankingEngine`):** Computes 6 normalized `[0, 1]` factors (`semantic_relevance`, `entity_match`, `property_match`, `context_match`, `temporal_match`, `evidence_strength`) combined cleanly while prioritizing authoritative status (`CURRENT > HISTORICAL > SCHEDULED > PENDING_REVIEW > DISPUTED`).

4. **Evidence Assembly, Grounded Answer Synthesis & Citation Audit:**
   - `ContextAssemblyService` caps context payload size (`MAX_CONTEXT_MEMORIES=12`), sanitizes prompt inputs (`backend/prompts/answer_generation.txt`), enumerates `permitted_memory_ids`, and records unresolved conflicts or missing-evidence flags.
   - `AnswerGenerationService` runs `gemini-3.5-flash-lite` (when `ANSWER_GENERATION_ENABLED=true` and evidence exists) inside `<RETRIEVED_EVIDENCE_DATA>` delimiters with `ALLOW_GENERAL_KNOWLEDGE_FALLBACK=false`.
   - `CitationValidationService` validates both `cited_memory_ids` and inline `[M...]` bracket citations against `permitted_memory_ids`. Hallucinated citations trigger a correction retry and, if still invalid, automatically fall back to deterministic evidence synthesis (`deterministic_fallback`). When no verified evidence exists, the assistant safely abstains (`answer_mode="abstention"`).
   - `RetrievalTraceService` stores recent `RetrievalTrace` snapshots (`GET /api/query/{query_id}/trace`) and tracks runtime operational counters for `GET /api/dashboard` (`query_metrics`), completely separated from offline evaluation runs.

5. **Frontend `Ask MemoryMesh` & Cross-Page Evidence Deep Links:**
   - `AskMemoryMeshPage.jsx` provides a 3-column workspace: left isolated session switcher, center chat thread with As-of Date & Context controls and dataset-grounded suggested queries, and right collapsible **Evidence & Retrieval Trace** drawer.
   - `CitationEvidenceModal.jsx` inspects `GET /api/memory/{memory_id}/evidence` (provenance, Phase 4 `ConfidenceBreakdown`, version chain, conflicts, decisions, dependencies) and deep-links cleanly to `/explorer?memory_id=...`, `/graph?entity_id=...`, `/timeline?entity_id=...`, and `/conflicts?conflict_id=...`.

---

## 2. Phase 5 File & Component Inventory

| Layer | Added / Updated Artifacts |
| --- | --- |
| **Config & Prompts** | `backend/config.py`, `backend/.env.example`, `backend/prompts/query_understanding.txt`, `backend/prompts/answer_generation.txt` |
| **Pydantic Schemas** | `backend/models/{query,retrieval,conversation,answer,relationship}.py` |
| **Retrieval & Ranking Engines** | `backend/engines/{query_intent,query_understanding,graph_retrieval,hybrid_retrieval,temporal_retrieval,context_retrieval,conflict_aware_retrieval,memory_ranking}.py` |
| **Services** | `backend/services/{retrieval_trace_service,context_assembly_service,retrieval_service,citation_validation_service,answer_generation_service,conversation_service,graph_service}.py` |
| **API Routes & App Wiring** | `backend/routes/{query,conversations,timeline}.py`, `backend/main.py` |
| **Evaluation CLI** | `backend/scripts/evaluate_phase5.py` |
| **Frontend UI** | `frontend/src/services/{queryService,reasoningService}.js`, `frontend/src/components/{CitationEvidenceModal,Phase5DashboardSection}.jsx`, `frontend/src/pages/{AskMemoryMeshPage,DashboardPage,MemoryExplorerPage,MemoryGraphPage,MemoryTimelinePage,ConflictCenterPage}.jsx`, `frontend/src/App.jsx`, `frontend/src/utils/navigation.js` |
| **Test Suites** | `backend/tests/{test_query_understanding,test_hybrid_retrieval,test_temporal_retrieval,test_context_retrieval,test_conflict_retrieval,test_answer_generation,test_conversations}.py` |
