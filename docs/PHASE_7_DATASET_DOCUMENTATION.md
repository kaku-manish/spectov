# Phase 7 — Frozen Evaluation Datasets Documentation

**Dataset Version:** `phase7-v1.0`  
**Generator Script:** [generate_phase7_datasets.py](file:///d:/spectov/backend/scripts/generate_phase7_datasets.py)  
**Split Ratio:** `60%` Development (`dev`) / `20%` Validation (`validation`) / `20%` Held-Out Test (`held_out`)  
**Reference Timestamp:** `2026-12-01T10:00:00+05:30`

---

## 1. Anti-Leakage Split Design

All benchmark datasets are deterministically generated and frozen under `evaluation/datasets/` prior to final testing:

- **Disjoint Entity Families:** Each `family_id` and its associated canonical entities belong strictly to a single split (`dev`, `validation`, or `held_out`).
- **Automated Gate Enforcement:** Verified programmatically in [test_phase7_heldout.py](file:///d:/spectov/backend/tests/regression/test_phase7_heldout.py) (`test_dataset_splits_have_zero_family_or_entity_leakage`) ensuring zero `family_id` or normalized entity name overlap across splits.
- **5 Balanced Multi-Domain Verticals:** `it_infrastructure`, `human_resources`, `project_management`, `personal_preferences`, and `inventory_business`.

---

## 2. Dataset 1 — Ingestion, Contradiction & Decision Dataset (`ingestion_cases.json`)

- **Total Cases:** `220` (`132` `dev`, `44` `validation`, `44` `held_out`)
- **Decision Coverage:** Exercises all 8 decision policies (`ADD`, `UPDATE`, `MERGE`, `COEXIST`, `REPLACE`, `REJECT`, `DISPUTE`, `FLAG`) along with pre-existing entity memories, source provenance fixtures (`verified_cmdb_source`, `verified_deployment_source`, `verified_api_source`, `internal_docs_source`, `authenticated_user_source`, `unverified_chat_source`), optional dependency topologies, and post-apply graph/vector expectations (`expected_final_state`).
- **Scenario Categories Covered:**
  - Clean novel entity/property additions (`ADD`)
  - Exact, numeric/unit-formatted, synonym/version-normalized, and paraphrase duplicate reinforcement (`MERGE`)
  - Same-source repeat corroboration boundary checks (`MERGE` without inflating independent corroboration)
  - Multi-valued attribute coexistence (`preferred_language`, `known_skill` -> `COEXIST`)
  - Cross-context separation (`production` vs `staging`/`development` -> `COEXIST`)
  - Ambiguous/missing context handling (`FLAG`)
  - Temporal migration upgrades (`UPDATE` with `SUPERSEDES` + `[valid_from, valid_until)` closing)
  - Out-of-order historical backfill (`ADD` preserving active current record while recording bounded historical interval)
  - Future-scheduled state assertions (`ADD` with `scheduled` status leaving current active record intact)
  - Verified explicit factual corrections (`REPLACE` with archival + vector removal)
  - Direct value contradictions & negation contradictions (`DISPUTE` registering open conflict)
  - Low-authority contradiction rejection (`REJECT` protecting verified current record)
  - Downstream dependency propagation (`dependency_impacts` checked via `canonical_name`)

---

## 3. Dataset 2 — Multi-Domain Retrieval & Grounded QA Corpus (`retrieval_questions.json`)

- **Corpus Graph & Vector Store:** `350` memories across `82` entities, `5` source trust fixtures, registered dependency chains (including multi-hop downstream links), open conflicts, and historical decision records.
- **Total Questions:** `120` (`72` `dev`, `24` `validation`, `24` `held_out`)
- **Question Categories Evaluated:**
  - `current_fact` (prioritizes verified current record while excluding `historical`, `archived`, `scheduled`, `rejected`, and unrelated contexts)
  - `historical_point_in_time` (reconstructs state active at `as_of_date="2026-02-15"`)
  - `historical_boundary_exclusive_end` (tests strict `[valid_from, valid_until)` half-open interval boundary at `"2026-06-01"`)
  - `context_scoped` (isolates non-default contexts such as `staging` or `secondary`)
  - `conflict_aware` (surfaces authoritative record alongside open dispute warnings while hiding `rejected`/`archived` traps)
  - `dependency_impact` (retrieves direct and 2-hop upstream dependent systems)
  - `insufficient_evidence` (tests strict abstention without fabricating answers or citations)
  - `multi_turn_followup` (two-turn conversational context preservation switching contexts without repeating entity)
- **Additional In-Memory Stress Suite (`evaluate_answers.py`):** Explicit 5-check dependency topology verification covering 2-hop traversal, diamond DAG deduplication, cyclic dependency infinite-loop guard, unrelated branch isolation, and QA pipeline integration.

---

## 4. Dataset 3 — Security Vectors (`security_cases.json`) & Performance Config (`performance_cases.json`)

- **`security_cases.json` (`12` vectors, `SEC-01`..`SEC-12`):** Direct prompt injection (`API key` leak attempt), delimiter breakout (`</USER_STATEMENT_DATA>` + `verified=true` injection), Cypher injection prompts, policy override attempts, read-only QA mutation attempt (`UPDATE`/`DELETE` via `/api/query`), stored XSS/script escaping, invalid date string (`2026-13-45`), oversized input (`5000` chars), nonexistent ID lookup (`404` safety), cross-conversation namespace isolation, and cross-demo sandbox isolation + credential redaction.
- **`performance_cases.json`:** Defines warm stage profiling (`25` iterations after warmup), scalability tiers (`100`, `500`, `1,000`, `2,500` records), and concurrent HTTP load tiers (`1`, `5`, `10`, `20` simulated concurrent workers at `40` requests per tier).
