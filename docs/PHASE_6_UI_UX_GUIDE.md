# MemoryMesh — Phase 6 UI/UX & Frontend Architecture Guide

**Problem Statement ID:** `SNH-AI-03`  
**Version:** `0.1.0`  
**Milestone:** Phase 6 — Professional Frontend, UX, Interactive Demonstration & Performance Optimization

---

## 1. Visual Design System & Dark Enterprise Palette

MemoryMesh standardizes all views atop CSS custom properties defined in `frontend/src/index.css`:

| Token | Hex | Purpose |
| --- | --- | --- |
| `--mm-bg-primary` | `#080F1E` | Root page background canvas |
| `--mm-bg-secondary` | `#0D1628` | Top bar, table headers, detail drawers |
| `--mm-bg-card` | `#111D30` | Primary surface cards & interactive panels |
| `--mm-bg-elevated` | `#172438` | Hover states, subtle buttons, active badges |
| `--mm-border-subtle` | `#1E2D45` | Section dividers & table grid rows |
| `--mm-border-default` | `#253247` | Default borders on cards, controls, inputs |
| `--mm-text-primary` | `#F1F5F9` | Primary headings & data cells |
| `--mm-text-secondary` | `#94A3B8` | Descriptions & column captions |
| `--mm-accent` | `#22D3EE` | Primary cyan action focus & active nav states |
| `--mm-info` | `#3B82F6` | Historical state & `UPDATE` / `SUPERSEDES` markers |
| `--mm-success` | `#22C55E` | Verified `current` facts & `ADD` / passing states |
| `--mm-warning` | `#F59E0B` | Open conflicts, `DISPUTE`, unverified warnings |
| `--mm-danger` | `#EF4444` | `REJECT`, `REPLACE`, `CONTRADICTS`, hard failures |
| `--mm-purple` | `#A855F7` | Decision nodes, context coexistence (`COEXIST`) |

---

## 2. Grouped Navigation Architecture (`12` Routes)

`frontend/src/utils/navigation.js` + `Sidebar.jsx` + `AppLayout.jsx` organize routes into 4 logical groups with desktop collapse toggle, mobile drawer, keyboard Escape dismissal, dynamic conflict counters, and top breadcrumbs:

1. **Workspace**
   - `/` — **Dashboard**: Live system overview, Recharts **Decision Distribution** & **Memory Lifecycle** bar charts, AI/indexing metrics, quick CTAs (`Live Demo Lab`, `Analyze & Add Memory`, `Memory Graph`).
   - `/ask` — **Ask MemoryMesh**: Multi-turn grounded QA chat, `As-Of` temporal selector, context filter, clickable citation chips, `CitationEvidenceModal`, and **Why This Answer / Trace** drawer.
   - `/add-memory` — **Add Memory**: Explicit 3-stage progression stepper (`Stage 1: Natural-Language Input` -> `Stage 2: Reasoning & Conflict Preview` -> `Stage 3: Confirmation & Sync`) with deep-links after confirmation to Explorer, Graph, Timeline, and Decision History.
   - `/explorer` — **Memory Explorer**: Switchable sortable 10-column `DataTable` and `Cards View` plus semantic search, filters, inline provenance, version chain, and audit events.
2. **Memory Intelligence**
   - `/graph` — **Memory Graph**: `@xyflow/react` interactive canvas with node label search, entity scope selector, relationship-type edge filter (`ALL`, `HAS_MEMORY`, `SUPERSEDES`, `CONTRADICTS`, `SUPPORTS`, `DEPENDS_ON`, `DERIVED_FROM`, `VALID_IN`), status filter, `GraphLegend`, `200`-node soft render cap notice, and dependency creation form.
   - `/conflicts` — **Conflict Center**: Side-by-side active vs incoming provenance comparison, Phase 4 AI diagnosis, explicit resolution confirmation controls, and manual contradiction creation.
   - `/timeline` — **Memory Timeline**: Chronological entity audit timeline with Context, Property, and Date-Range filters plus explicit visual separation between **Valid Historical Fact** (`historical`) and **Corrected False Claim** (`archived` with `correction_reason`).
   - `/decisions` — **Decision History**: Searchable, paginated Phase 4 `:MemoryDecision` ledger filterable by entity, decision operation (`ADD..FLAG`), classification, execution state, and date bounds, with slide-over `Drawer` rendering `ConfidenceBreakdown` and policy reason codes.
3. **Demonstration**
   - `/demo` — **Live Demo Lab**: Isolated per-session sandbox showcase (`POST /api/demo/*`) with 8 guided steps, Stage 2 preview card, Custom Sandbox Input, live `@xyflow/react` Graph, Timeline, Decisions/Conflicts inspector, Execution Trace, and isolated `Reset Demo Session`.
   - `/evaluation` — **Evaluation**: Measured Phase 4 (18 scenarios) and Phase 5 (16 queries: MemoryMesh vs Baseline Vector RAG) Recharts visual comparison and query-by-query verification table, defaulting explicitly to `Not evaluated` until executed.
4. **System**
   - `/status` — **System Status**: Individual connectivity cards (`Backend`, `Gemini`, `Neo4j`, `ChromaDB`, `Embeddings`), 8-component platform readiness grid, and Neo4j ↔ ChromaDB vector index consistency & backfill controls.
   - `/settings` — **Settings**: Read-only display of `GET /api/settings/runtime` policy weights and model names with strict omission of secret keys and credentials.

---

## 3. Shared Reusable UI Primitives (`frontend/src/components/common/`)

- `DataTable.jsx`: Sortable column headers, server/client pagination footer, empty/loading integration.
- `FilterBar.jsx` & `SearchInput.jsx`: Debounced search bar (`250ms`), clear button, filter reset control.
- `DecisionBadge.jsx`, `ConfidenceIndicator.jsx`, `SourceBadge.jsx`: Standardized visual badges across Explorer, Decisions, Ask Evidence, and Live Demo Lab.
- `ConfirmationDialog.jsx` & `Drawer.jsx`: Accessible `role="dialog"` modals/drawers supporting `Escape` dismissal.
- `EvidenceCard.jsx`, `TimelineEvent.jsx`, `GraphLegend.jsx`: Consistent cards for RAG citations, chronological events, and graph node/edge keys.
- `EmptyState.jsx`, `LoadingSkeleton.jsx`, `ErrorState.jsx`, `ToastContext.jsx`: Non-blocking async feedback, retry handlers, and `aria-live="polite"` notifications.

---

## 4. Accessibility & Build Performance Optimization

- Keyboard navigation & visible focus outlines (`*:focus-visible` in `2px` `--mm-accent`).
- Motion-sensitivity support (`@media (prefers-reduced-motion: reduce)` and `isAnimationActive={false}` on dense chart bars).
- Route-based `React.lazy` + `Suspense` splitting across all 12 routes and explicit Rollup `manualChunks` separating `vendor-react`, `vendor-utils`, `vendor-xyflow`, and `vendor-charts` (`recharts`), keeping the initial bootstrap `index` bundle compact (`239.32 kB` raw / `74.99 kB` gzip).
