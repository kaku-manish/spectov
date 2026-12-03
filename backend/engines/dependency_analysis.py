"""Phase 4 bounded cycle-safe dependency impact analysis engine."""

from collections import deque

from backend.models.reasoning import DependencyImpactItem, DependencyImpactResponse


class DependencyAnalysisEngine:
    """Finds entities that depend on a modified target entity up to a configured max depth."""

    def __init__(self, max_depth: int = 3) -> None:
        self._max_depth = max(1, min(5, max_depth))

    def analyze_from_repo(
        self,
        *,
        entity_repo: object,
        entity_id: str | None,
        entity_name: str,
        memory_id: str | None = None,
        max_depth: int | None = None,
    ) -> DependencyImpactResponse:
        """Traverse incoming DEPENDS_ON edges safely without infinite cycles or blind property cascade."""
        depth_limit = max(1, min(5, max_depth or self._max_depth))
        if not entity_id or entity_repo is None:
            return DependencyImpactResponse(
                entity_id=entity_id,
                entity_name=entity_name,
                memory_id=memory_id,
                max_depth=depth_limit,
                potentially_affected_entities=[],
                summary=f"No resolved graph entity ID to trace dependents for '{entity_name}'.",
            )

        visited: set[str] = {entity_id}
        best_by_entity: dict[str, DependencyImpactItem] = {}
        queue: deque[tuple[str, int]] = deque([(entity_id, 0)])

        while queue:
            current_id, current_depth = queue.popleft()
            if current_depth >= depth_limit:
                continue
            try:
                deps = entity_repo.get_dependencies(current_id)  # type: ignore[attr-defined]
            except Exception:
                continue

            for item in deps.depended_by:
                hop_depth = current_depth + max(1, int(item.depth or 1))
                if hop_depth > depth_limit:
                    continue
                dep_id = item.source_entity_id
                if dep_id == entity_id:
                    continue
                existing = best_by_entity.get(dep_id)
                if existing is None or hop_depth < existing.depth:
                    best_by_entity[dep_id] = DependencyImpactItem(
                        entity_id=dep_id,
                        canonical_name=item.source_name,
                        relationship_type=item.relationship_type,
                        depth=hop_depth,
                        direction="upstream_dependent",
                        description=item.description,
                        impact_note=(
                            f"'{item.source_name}' depends on '{item.target_name}' "
                            f"(hop depth {hop_depth}); verify compatibility manually—never auto-mutated."
                        ),
                    )
                if dep_id not in visited and int(item.depth or 1) == 1:
                    visited.add(dep_id)
                    queue.append((dep_id, current_depth + 1))

        impacted = sorted(
            best_by_entity.values(),
            key=lambda x: (x.depth, x.canonical_name.lower()),
        )
        if impacted:
            names = ", ".join(f"{item.canonical_name} (depth {item.depth})" for item in impacted[:5])
            summary = (
                f"Identified {len(impacted)} potentially affected dependent entity/entities "
                f"within {depth_limit} hop(s) of {entity_name}: {names}."
            )
        else:
            summary = f"No registered dependent entities rely on {entity_name} within {depth_limit} hop(s)."

        return DependencyImpactResponse(
            entity_id=entity_id,
            entity_name=entity_name,
            memory_id=memory_id,
            max_depth=depth_limit,
            potentially_affected_entities=impacted,
            summary=summary,
        )
