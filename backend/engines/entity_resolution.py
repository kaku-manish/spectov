"""Entity resolution engine combining deterministic normalization, aliases, and optional semantic candidates."""

import numpy as np

from backend.models.analysis import EntityMatchCandidate, EntityResolutionResult
from backend.models.entity import EntityResponse, normalize_entity_name
from backend.repositories.entity_repository import EntityRepository
from backend.services.embedding_service import EmbeddingService


def _cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return round(float(np.dot(a, b) / denom), 4)


class EntityResolutionEngine:
    """Resolves extracted entity names against existing Neo4j entities without auto-merging unrelated entities."""

    def __init__(
        self,
        entity_repo: EntityRepository,
        embedding_service: EmbeddingService | None = None,
        semantic_threshold: float = 0.72,
    ) -> None:
        self._repo = entity_repo
        self._embeddings = embedding_service
        self._semantic_threshold = semantic_threshold

    def _list_all_entities(self) -> list[EntityResponse]:
        items, _ = self._repo.list_entities(limit=200, offset=0)
        return items

    def resolve(
        self,
        input_entity: str | None,
        *,
        entity_type: str | None = None,
        use_semantic: bool = True,
    ) -> EntityResolutionResult:
        """Resolve an entity name through exact canonical, alias, lexical, and semantic candidate matching."""
        cleaned = (input_entity or "").strip()
        if not cleaned:
            return EntityResolutionResult(
                input_entity="",
                canonical_entity=None,
                entity_id=None,
                match_type="missing",
                requires_review=True,
                candidates=[],
            )

        normalized_input = normalize_entity_name(cleaned)
        all_entities = self._list_all_entities()

        # 1. Exact canonical normalized match
        exact_canonical = [
            e for e in all_entities if e.normalized_name == normalized_input
        ]
        if len(exact_canonical) == 1:
            match = exact_canonical[0]
            return EntityResolutionResult(
                input_entity=cleaned,
                canonical_entity=match.canonical_name,
                entity_id=match.entity_id,
                match_type="normalized_exact",
                requires_review=False,
                candidates=[
                    EntityMatchCandidate(
                        entity_id=match.entity_id,
                        canonical_name=match.canonical_name,
                        normalized_name=match.normalized_name,
                        entity_type=match.entity_type,
                        match_type="normalized_exact",
                        similarity=1.0,
                    )
                ],
            )

        # 2. Exact registered alias match
        alias_matches: list[EntityResponse] = []
        for ent in all_entities:
            norm_aliases = {normalize_entity_name(a) for a in ent.aliases}
            if normalized_input in norm_aliases:
                alias_matches.append(ent)

        if len(alias_matches) == 1:
            match = alias_matches[0]
            return EntityResolutionResult(
                input_entity=cleaned,
                canonical_entity=match.canonical_name,
                entity_id=match.entity_id,
                match_type="alias_exact",
                requires_review=False,
                candidates=[
                    EntityMatchCandidate(
                        entity_id=match.entity_id,
                        canonical_name=match.canonical_name,
                        normalized_name=match.normalized_name,
                        entity_type=match.entity_type,
                        match_type="alias_exact",
                        similarity=1.0,
                    )
                ],
            )
        if len(alias_matches) > 1:
            return EntityResolutionResult(
                input_entity=cleaned,
                canonical_entity=None,
                entity_id=None,
                match_type="ambiguous",
                requires_review=True,
                candidates=[
                    EntityMatchCandidate(
                        entity_id=m.entity_id,
                        canonical_name=m.canonical_name,
                        normalized_name=m.normalized_name,
                        entity_type=m.entity_type,
                        match_type="alias_exact",
                        similarity=1.0,
                    )
                    for m in alias_matches
                ],
            )

        # 3. Lexical containment & token overlap (e.g. "Production Server A" -> candidate "Server A")
        candidates: list[EntityMatchCandidate] = []
        seen_ids: set[str] = set()
        input_tokens = set(normalized_input.split())

        for ent in all_entities:
            ent_tokens = set(ent.normalized_name.split())
            overlap_tokens = input_tokens & ent_tokens
            union_tokens = input_tokens | ent_tokens
            # Require containment (e.g. 'Production Server A' contains 'Server A') or
            # strong multi-token overlap (>=2 shared tokens and >=0.67 token ratio) so
            # distinct entities like 'Server Z' vs 'Server A' do not trigger false ambiguity.
            is_lexical = (
                ent.normalized_name in normalized_input
                or normalized_input in ent.normalized_name
                or (
                    len(overlap_tokens) >= 2
                    and (len(overlap_tokens) / max(len(input_tokens), len(ent_tokens))) >= 0.67
                )
            )
            if is_lexical:
                # Prefer compatible entity_type if provided, still surface if lexical containment holds
                type_note = (
                    entity_type is None
                    or ent.entity_type.lower() == entity_type.lower()
                    or ent.entity_type == "concept"
                )
                if type_note or ent.normalized_name in normalized_input:
                    overlap_score = round(
                        len(overlap_tokens) / max(len(union_tokens), 1),
                        4,
                    )
                    candidates.append(
                        EntityMatchCandidate(
                            entity_id=ent.entity_id,
                            canonical_name=ent.canonical_name,
                            normalized_name=ent.normalized_name,
                            entity_type=ent.entity_type,
                            match_type="lexical_candidate",
                            similarity=overlap_score,
                        )
                    )
                    seen_ids.add(ent.entity_id)

        # 4. Semantic similarity candidates (never auto-merged without user review!)
        if (
            use_semantic
            and self._embeddings is not None
            and self._embeddings.is_available()
            and all_entities
        ):
            try:
                remaining = [e for e in all_entities if e.entity_id not in seen_ids]
                if remaining:
                    texts = [cleaned] + [e.canonical_name for e in remaining]
                    vectors = self._embeddings.embed_batch(texts)
                    query_vec = vectors[0]
                    for ent, ent_vec in zip(remaining, vectors[1:]):
                        sim = _cosine_similarity(query_vec, ent_vec)
                        if sim >= self._semantic_threshold:
                            candidates.append(
                                EntityMatchCandidate(
                                    entity_id=ent.entity_id,
                                    canonical_name=ent.canonical_name,
                                    normalized_name=ent.normalized_name,
                                    entity_type=ent.entity_type,
                                    match_type="semantic_similarity",
                                    similarity=sim,
                                )
                            )
            except Exception:
                # Semantic similarity fallback is non-fatal for entity resolution.
                pass

        if candidates:
            candidates.sort(key=lambda c: c.similarity or 0.0, reverse=True)
            match_type = "ambiguous" if len(candidates) > 1 else "semantic_candidate"
            return EntityResolutionResult(
                input_entity=cleaned,
                canonical_entity=None,
                entity_id=None,
                match_type=match_type,
                requires_review=True,
                candidates=candidates[:5],
            )

        return EntityResolutionResult(
            input_entity=cleaned,
            canonical_entity=cleaned,
            entity_id=None,
            match_type="new_entity",
            requires_review=False,
            candidates=[],
        )
