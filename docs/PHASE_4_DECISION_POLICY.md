# MemoryMesh — Phase 4 Decision Policy (`v1.0`)

This document describes the immutable, server-side reasoning policy exposed by `GET /api/reasoning/policies` (`PolicyService`).

---

## 1. Decision Mode & Guardrails

| Policy Parameter | Default Value | Description |
| --- | --- | --- |
| `policy_version` | `"1.0"` | Audited policy version attached to all persisted `MemoryDecision` records |
| `reasoning_enabled` | `true` | Enables Phase 4 reasoning inside `/api/memory/analyze` and `/api/reasoning/evaluate` |
| `auto_apply_decisions` | `false` | Keeps Phase 4 in `review_and_confirm` mode by default |
| `confidence_high_threshold` | `0.80` | Minimum score for `"high"` strength band |
| `confidence_medium_threshold` | `0.50` | Minimum score for `"medium"` band (below `0.50` is `"low"`) |
| `dependency_max_depth` | `3` | Bounded `DEPENDS_ON` impact traversal depth (`1..5`) |

---

## 2. Heuristic Confidence Formula

`ConfidenceScoringEngine` scores **heuristic evidence strength** (not a calibrated truth probability):

$$\text{score} = 0.35 \cdot f_{\text{source}} + 0.25 \cdot f_{\text{corroboration}} + 0.15 \cdot f_{\text{temporal}} + 0.15 \cdot f_{\text{context}} + 0.10 \cdot f_{\text{consistency}}$$

- **`source_reliability` (`0.35`)**: Derived solely from `Source.source_type` and `Source.verified`:
  - `Deployment log`: verified `0.95` / unverified `0.55`
  - `Official database`: verified `0.95` / unverified `0.60`
  - `Verified API`: verified `0.90` / unverified `0.50`
  - `Internal documentation`: verified `0.80` / unverified `0.45`
  - `Authenticated user`: verified `0.65` / unverified `0.50`
  - `User statement`: verified `0.60` / unverified `0.45`
  - `Unverified source`: verified `0.40` / unverified `0.35`
  - `unknown`: `0.30`
- **`independent_corroboration` (`0.25`)**: Counts distinct other `source_id`s supporting the exact normalized claim; repeated submissions from the same `source_id` contribute `0` additional corroboration.
- **`temporal_quality` (`0.15`)**: Scores date specificity (`day` / closed `[valid_from, valid_until)` vs. `month` vs. `year` vs. `unknown`) without penalizing historical records for age.
- **`context_quality` (`0.15`)**: Rewards explicit context keys on context-scoped properties (`missing_context` flagged when omitted).
- **`evidence_consistency` (`0.10`)**: `1.0` when unconflicted/coexisting/duplicate, `0.90` on explicit migration, down to `0.15` under unresolved active contradiction.
- **Safety Cap**: `uncertain` or `conditional` assertions are capped below `0.50` (`strength_band = "low"`).

---

## 3. Eight Intelligent Decision Operations (14-Step Priority)

1. **`FLAG`**: Selected for entity resolution ambiguity, uncertain/conditional phrasing, ambiguous dates (`precision == "unknown"`), or missing/partial context when scoped active memories already exist.
2. **`REJECT`**: Selected for invalid temporal intervals (`valid_until <= valid_from`) or weak unverified claims directly contradicting verified high-authority active records. Persisted with `status='rejected'` for auditability without indexing as an active memory.
3. **`ADD`**: Clean new facts, valid out-of-order historical backfills (`status='historical'`, preserving current memory), or concrete future-dated transitions (`status='scheduled'`).
4. **`MERGE`**: Exact or semantically equivalent active duplicates in matching context. Attaches `supporting_source_ids` and emits `DUPLICATE_MERGED` without creating duplicate active records.
5. **`COEXIST`**: Multi-valued properties or valid non-conflicting contexts (`staging` vs. `production`).
6. **`UPDATE`**: Valid temporal progression or explicit migration backed by non-low-authority evidence. Atomically closes the prior memory (`valid_until = new.valid_from`, `status = 'historical'`) and links `SUPERSEDES`.
7. **`REPLACE`**: Strictly restricted to authorized factual corrections (`event_type='correction'` or correction signal) from verified equal-or-higher authority sources. Execution requires explicit `confirm_replace=true` and non-`system` `actor`; archives erroneous target (`FACT_CORRECTED` audit event).
8. **`DISPUTE`**: Overlapping single-valued contradictions or negation conflicts requiring human resolution. Stores incoming claim as `pending_review`, preserves active record, and registers an unresolved `Conflict` node.
