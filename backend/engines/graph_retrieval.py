"""Phase 5 Neo4j graph-aware candidate, conflict, decision, history, and dependency retrieval engine."""

from collections import deque
from typing import Any

from backend.engines.dependency_analysis import DependencyAnalysisEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.models.conflict import ConflictResponse
from backend.models.decision import MemoryDecisionResponse
from backend.models.entity import EntityResponse, normalize_entity_name
from backend.models.memory import MemoryEventResponse, MemoryRecordResponse
from backend.models.query import QueryIntent, StructuredQuery
from backend.models.reasoning import DependencyImpactItem
from backend.models.source import SourceResponse
from backend.repositories.conflict_repository import ConflictRepository
from backend.repositories.decision_repository import DecisionRepository
from backend.repositories.entity_repository import EntityRepository
from backend.repositories.memory_repository import MemoryRepository
from backend.repositories.source_repository import SourceRepository


class GraphRetrievalEngine:
    """Retrieves authoritative graph facts, provenance, version chains, conflicts, decisions, and dependency paths."""

    def __init__(
        self,
        *,
        memory_repo: MemoryRepository,
        entity_repo: EntityRepository,
        source_repo: SourceRepository,
        conflict_repo: ConflictRepository | None = None,
        decision_repo: DecisionRepository | None = None,
        property_engine: PropertyNormalizationEngine | None = None,
        max_depth: int = 3,
    ) -> None:
        self._memory_repo = memory_repo
        self._entity_repo = entity_repo
        self._source_repo = source_repo
        self._conflict_repo = conflict_repo
        self._decision_repo = decision_repo
        self._prop_engine = property_engine or PropertyNormalizationEngine()
        self._max_depth = max(1, min(5, max_depth))
        self._dep_engine = DependencyAnalysisEngine(max_depth=self._max_depth)

    def retrieve_graph_candidates(
        self,
        structured_query: StructuredQuery,
    ) -> tuple[list[MemoryRecordResponse], dict[str, SourceResponse]]:
        """Fetch Neo4j records by resolved entity IDs / canonical properties without relying on vector top-k."""
        candidates_by_id: dict[str, MemoryRecordResponse] = {}

        target_entity_ids = list(structured_query.resolved_entity_ids)
        # Try resolving any text entities that didn't map yet via exact normalized/alias lookup
        for e_name in structured_query.entities:
            ent = self._entity_repo.find_by_normalized_or_alias(normalize_entity_name(e_name))
            if ent is not None and ent.entity_id not in target_entity_ids:
                target_entity_ids.append(ent.entity_id)

        for eid in target_entity_ids:
            # Fetch all records for the entity (including archived/rejected so exclusion trace & audit queries see them)
            items, _ = self._memory_repo.list_memories(entity_id=eid, limit=200, offset=0)
            for m in items:
                candidates_by_id[m.memory_id] = m

        # If no resolved entities (e.g., context/keyword search), check property or keyword query
        if not target_entity_ids and structured_query.properties:
            prop_terms = []
            for p in structured_query.properties:
                prop_terms.extend(self._prop_engine.get_query_property_names(p))
            for term in dict.fromkeys(prop_terms[:4]):
                items, _ = self._memory_repo.list_memories(search=term, limit=50, offset=0)
                for m in items:
                    candidates_by_id[m.memory_id] = m

        if not candidates_by_id and not structured_query.entities and structured_query.context:
            ctx_val = next(iter(structured_query.context.values()), None)
            if ctx_val:
                items, _ = self._memory_repo.list_memories(
                    context_filter=str(ctx_val), limit=50, offset=0
                )
                for m in items:
                    candidates_by_id[m.memory_id] = m

        source_lookup: dict[str, SourceResponse] = {}
        for m in candidates_by_id.values():
            if m.source_id and m.source_id not in source_lookup:
                try:
                    src = self._source_repo.get_by_id(m.source_id)
                    if src is not None:
                        source_lookup[m.source_id] = src
                except Exception:
                    continue

        return list(candidates_by_id.values()), source_lookup

    def gather_conflicts_and_decisions(
        self, memory_ids: set[str]
    ) -> tuple[list[ConflictResponse], list[MemoryDecisionResponse]]:
        """Collect stored Conflict nodes and Phase 4 MemoryDecision records related to candidate memories."""
        conflicts: list[ConflictResponse] = []
        if self._conflict_repo is not None and memory_ids:
            try:
                all_cf, _ = self._conflict_repo.list_conflicts(limit=200, offset=0)
                for cf in all_cf:
                    if cf.existing_memory_id in memory_ids or cf.incoming_memory_id in memory_ids:
                        conflicts.append(cf)
            except Exception:
                pass

        decisions: list[MemoryDecisionResponse] = []
        if self._decision_repo is not None and memory_ids:
            try:
                all_decs, _ = self._decision_repo.list_decisions(limit=200, offset=0)
                for dec in all_decs:
                    related = set(dec.matched_memory_ids) | set(dec.resulting_memory_ids)
                    if related & memory_ids:
                        decisions.append(dec)
            except Exception:
                pass

        return conflicts, decisions

    def gather_dependency_paths(
        self, structured_query: StructuredQuery
    ) -> list[DependencyImpactItem]:
        """Run bounded cycle-safe dependency traversal capturing direct and indirect impact paths."""
        if not structured_query.resolved_entity_ids:
            return []

        depth_limit = self._max_depth
        all_items: list[DependencyImpactItem] = []
        seen_pairs: set[tuple[str, str]] = set()

        for root_eid in structured_query.resolved_entity_ids[:3]:
            root_ent = self._entity_repo.get_by_id(root_eid)
            root_name = root_ent.canonical_name if root_ent else root_eid

            visited: set[str] = {root_eid}
            queue: deque[tuple[str, str, int, list[str]]] = deque(
                [(root_eid, root_name, 0, [root_name])]
            )

            while queue:
                curr_id, curr_name, curr_depth, path_names = queue.popleft()
                if curr_depth >= depth_limit:
                    continue
                try:
                    deps = self._entity_repo.get_dependencies(curr_id)
                except Exception:
                    continue
                for item in deps.depended_by:
                    dep_id = item.source_entity_id
                    if dep_id == root_eid:
                        continue
                    hop_depth = curr_depth + 1
                    if hop_depth > depth_limit:
                        continue
                    chain = [item.source_name] + path_names
                    chain_str = " -> ".join(chain)
                    pair_key = (root_eid, dep_id)
                    if pair_key not in seen_pairs:
                        seen_pairs.add(pair_key)
                        relation_desc = "direct dependency" if hop_depth == 1 else f"indirect dependency (depth {hop_depth} via {curr_name})"
                        all_items.append(
                            DependencyImpactItem(
                                entity_id=dep_id,
                                canonical_name=item.source_name,
                                relationship_type=item.relationship_type,
                                depth=hop_depth,
                                direction="upstream_dependent",
                                description=item.description,
                                impact_note=(
                                    f"Potential impact ({relation_desc}): path {chain_str}."
                                ),
                            )
                        )
                    if dep_id not in visited:
                        visited.add(dep_id)
                        queue.append((dep_id, item.source_name, hop_depth, chain))

        all_items.sort(key=lambda x: (x.depth, x.canonical_name.lower()))
        return all_items

    def gather_version_and_event_context(
        self, memory_ids: list[str]
    ) -> tuple[list[MemoryRecordResponse], dict[str, list[MemoryEventResponse]]]:
        """Collect SUPERSEDES chains and audit events for selected histories/decisions."""
        chain_map: dict[str, MemoryRecordResponse] = {}
        events_by_id: dict[str, list[MemoryEventResponse]] = {}
        for mid in memory_ids[:5]:
            try:
                for vm in self._memory_repo.get_version_chain(mid):
                    chain_map[vm.memory_id] = vm
            except Exception:
                pass
            try:
                events_by_id[mid] = self._memory_repo.get_events(mid)
            except Exception:
                events_by_id[mid] = []
        return list(chain_map.values()), events_by_id
