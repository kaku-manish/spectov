# MemoryMesh — UI/UX & Frontend Architecture Guide (Neural Atlas)

**Problem Statement ID:** `SNH-AI-03`  
**Version:** `0.1.0`  
**Originating Milestone:** Phase 6 — Frontend & Interactive Demonstration *(Redesigned in Phase 8 UI Transformation to the **Neural Atlas** design system — see [FINAL_UI_TRANSFORMATION_REPORT.md](file:///d:/spectov/docs/FINAL_UI_TRANSFORMATION_REPORT.md))*

---

## 1. Neural Atlas Visual Design System

MemoryMesh standardizes all views atop Tailwind CSS v4 `@theme` font tokens and CSS custom properties defined in [index.css](file:///d:/spectov/frontend/src/index.css) with bundled local `@fontsource` fonts (`Space Grotesk` headings, `Plus Jakarta Sans` UI body, `JetBrains Mono` technical metadata):

| Token | Value | Purpose |
| --- | --- | --- |
| `--atlas-bg` | `#F7F7F2` | Porcelain White dot-grid root background canvas |
| `--atlas-surface` | `#FFFFFF` | Primary tactile surface cards & light graph canvases |
| `--atlas-surface-alt` | `#EFEFE8` | Supporting panels, table headers, subtle strips |
| `--atlas-surface-muted` | `#E6E6DE` | Dividers, inactive rails & muted containers |
| `--atlas-ink` | `#202420` | Obsidian primary typography & tactile structural borders |
| `--atlas-ink-secondary` | `#4C524C` | Supporting copy, table headers, secondary controls |
| `--atlas-lime` | `#D5F24B` | Electric Lime primary CTAs, active workspace indicators & MemoryMesh benchmark series |
| `--atlas-indigo` | `#625BF6` | Royal Indigo AI extraction, semantic search, ablation & Baseline RAG contrast |
| `--atlas-orange` | `#E76F51` | Burnt Orange contradiction alerts, `DISPUTE` / `REPLACE` markers & error states |

---

## 2. Contextual Top Navigation Architecture (`12` Routes)

`frontend/src/utils/navigation.js` + `TopNavbar.jsx` + `AppLayout.jsx` (replacing the legacy Phase 6 `Sidebar.jsx`) organize all `12` routes into 4 top-level contextual zones (`Workspace`, `Intelligence`, `Benchmarks`, `System`) with a sibling sub-navigation strip, `ATLAS > ...` breadcrumb, dynamic conflict counter badge, Electric Lime `Live Demo Lab` CTA, responsive mobile drawer, and keyboard `Escape` dismissal:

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

- Keyboard navigation & visible focus outlines (`*:focus-visible` in `2px` `--atlas-indigo`).
- Motion-sensitivity support (`@media (prefers-reduced-motion: reduce)` and `isAnimationActive={false}` on dense chart bars).
- Route-based `React.lazy` + `Suspense` splitting across all 12 routes and explicit Rollup `manualChunks` separating `vendor-react`, `vendor-utils`, `vendor-xyflow`, and `vendor-charts` (`recharts`), keeping the initial bootstrap `index` bundle compact (`239.32 kB` raw / `74.99 kB` gzip).
