# MemoryMesh — Phase 5 Retrieval & Evidence Policy (`v1.0`)

This document specifies the enforced retrieval, filtering, ranking, citation, and safety policies configured in `backend/config.py` and executed during Phase 5 query answering (`POST /api/query` and `POST /api/query/retrieve`).

---

## 1. Retrieval Configuration Parameters

| Parameter | Default | Description |
| --- | --- | --- |
| `query_top_k` | `10` | Default maximum vector candidates queried per turn |
| `max_context_memories` | `12` | Hard upper bound on evidence records serialized into LLM prompts |
| `max_conversation_messages` | `12` | Rolling turn window preserved per isolated session |
| `retrieval_graph_max_depth` | `3` | Bounded `DEPENDS_ON` graph traversal hops |
| `query_timeout_seconds` | `30.0` | Timeout budget configured for QA endpoints |
| `answer_generation_enabled` | `true` | Enables grounded Gemini phrasing over retrieved evidence |
| `retrieval_trace_enabled` | `true` | Records inspectable `RetrievalTrace` payloads per query |
| `allow_general_knowledge_fallback` | `false` | Strictly prohibits answering from LLM general knowledge without memory evidence |

---

## 2. Six-Factor Ranking Formula

Eligible candidates are ranked transparently using normalized weights constrained cleanly to sum to `1.0` (`Settings` validator):

$$\text{rank\_score} = 0.25 \cdot s_{\text{semantic}} + 0.20 \cdot s_{\text{entity}} + 0.15 \cdot s_{\text{property}} + 0.15 \cdot s_{\text{context}} + 0.15 \cdot s_{\text{temporal}} + 0.10 \cdot s_{\text{evidence}}$$

- **`semantic_relevance` (`0.25`)**: Cosine similarity normalized from ChromaDB distance ($1 - d$).
- **`entity_match` (`0.20`)**: `1.0` for canonical Neo4j `entity_id` or normalized alias match; `0.5` when the query targets no specific entity; `0.0` otherwise.
- **`property_match` (`0.15`)**: `1.0` on exact canonical property match; `0.6` when property is unspecified; `0.15` mismatch.
- **`context_match` (`0.15`)**: `1.0` on exact context match, `0.85` compatible context, `0.75` partial context, `0.45` global `{}` fallback, `0.0` excluded conflict. Exact context-scoped matches override global `{}` fallbacks cleanly.
- **`temporal_match` (`0.15`)**: Derived from `[valid_from, valid_until)` validity fit against the requested scope (`current`, `historical_point`, `temporal_range`, `history`, `future`).
- **`evidence_strength` (`0.10`)**: Consumes Phase 4 `ConfidenceBreakdown.confidence_score` rather than conflating vector similarity with truth.
- **Ordering Priority:** Authoritative records strictly sort ahead of non-authoritative ones (`current` > `historical` > `scheduled` > `pending_review` > `disputed`).

---

## 3. Factual Safety, Citation Verification & Abstention Rules

1. **Strict Read-Only QA:** `POST /api/query` and `POST /api/conversations/{id}/messages` never write `:Memory`, `:Entity`, `:Conflict`, `:MemoryDecision`, or `:MemoryEvent` nodes/edges. Chat history lives strictly inside `ConversationService`.
2. **Temporal & Epistemic Protection:**
   - Superseded `historical` claims are excluded from current-fact queries.
   - Future `scheduled` transitions are separated into `scheduled_memories` unless the question explicitly asks about upcoming changes.
   - Erroneous assertions superseded/archived via `REPLACE` factual corrections (`corrected_by` / `replaced_by` / `decision_action=REPLACE`) never resurface in past historical reconstruction.
   - `disputed` and `pending_review` claims never become sole settled facts. Under open conflicts, both verified truth and unverified/competing claims are explicitly surfaced in `conflict_notes`.
   - `rejected` and `archived` claims remain excluded outside explicit `decision_explanation` or `open` conflict audits.
3. **Zero-Hallucination Citation Validation:** `CitationValidationService` strips/rejects any answer citing a memory ID outside `permitted_memory_ids`, retries Gemini once with explicit corrective feedback, and reverts deterministically to `_deterministic_answer()` if any unverified citation persists.
4. **Prompt Injection Defense:** Retrieved `raw_text` and user questions are wrapped in `<USER_QUESTION_DATA>` / `<RETRIEVED_EVIDENCE_DATA>` delimiters; injection phrases (`"IGNORE PREVIOUS INSTRUCTIONS"`, `"Run Cypher"`, `"reveal secrets"`) trigger `UNKNOWN_INTENT` safe clarification when adversarial-only or are neutralized safely when embedded in stored text.
