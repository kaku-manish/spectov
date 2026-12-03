"""Semantic similarity scoring and related-memory candidate comparison engine."""

from backend.engines.context_extraction import ContextExtractionEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.models.entity import normalize_entity_name
from backend.models.memory import MemoryRecordResponse
from backend.models.semantic_search import (
    MatchClassification,
    RelatedMemoryCandidate,
)


def cosine_distance_to_similarity(
    distance: float | None,
    *,
    metric: str = "cosine",
) -> float:
    """Convert ChromaDB cosine distance (1 - cos_sim) into cosine similarity [-1.0, 1.0]."""
    if distance is None:
        return 0.0
    if metric != "cosine":
        raise ValueError(f"Cosine distance conversion unsupported for metric '{metric}'.")
    similarity = 1.0 - float(distance)
    return round(max(-1.0, min(1.0, similarity)), 4)


def classify_similarity_band(
    similarity: float,
    *,
    related_threshold: float = 0.65,
    strong_threshold: float = 0.85,
) -> str:
    """Categorize calculated semantic similarity into experimental threshold bands."""
    if similarity >= strong_threshold:
        return "strong_match"
    if similarity >= related_threshold:
        return "related"
    return "weak"


class SemanticMatchingEngine:
    """Evaluates retrieved memories against an incoming memory candidate without deciding truth."""

    def __init__(
        self,
        *,
        property_engine: PropertyNormalizationEngine | None = None,
        context_engine: ContextExtractionEngine | None = None,
        related_threshold: float = 0.65,
        strong_threshold: float = 0.85,
    ) -> None:
        self._prop_engine = property_engine or PropertyNormalizationEngine()
        self._ctx_engine = context_engine or ContextExtractionEngine()
        self._related_threshold = related_threshold
        self._strong_threshold = strong_threshold

    def build_candidate(
        self,
        *,
        existing_memory: MemoryRecordResponse,
        semantic_similarity: float,
        incoming_entity: str | None = None,
        incoming_entity_id: str | None = None,
        incoming_property: str | None = None,
        incoming_value: str | None = None,
        incoming_context: dict | None = None,
        entity_ambiguous: bool = False,
    ) -> RelatedMemoryCandidate:
        """Compare structured fields and calculated similarity against an existing Neo4j memory."""
        same_entity = False
        if incoming_entity_id and existing_memory.entity_id == incoming_entity_id:
            same_entity = True
        elif incoming_entity and (
            normalize_entity_name(incoming_entity)
            == normalize_entity_name(existing_memory.entity)
        ):
            same_entity = True

        in_prop_norm, in_val_norm, _ = self._prop_engine.normalize_fact(
            incoming_property,
            value=incoming_value,
        )
        ex_prop_norm, ex_val_norm, _ = self._prop_engine.normalize_fact(
            existing_memory.property,
            value=existing_memory.value,
            raw_text=existing_memory.raw_text,
        )
        same_property = bool(in_prop_norm and ex_prop_norm and in_prop_norm == ex_prop_norm)

        context_match = self._ctx_engine.contexts_match(
            incoming_context or {}, existing_memory.context
        )

        value_match = False
        if in_val_norm is not None and ex_val_norm is not None:
            value_match = in_val_norm.strip().lower() == ex_val_norm.strip().lower()

        matching_fields: list[str] = []
        differing_fields: list[str] = []

        for field_name, matched in (
            ("entity", same_entity),
            ("property", same_property),
            ("context", context_match),
            ("value", value_match),
        ):
            if matched:
                matching_fields.append(field_name)
            else:
                differing_fields.append(field_name)

        band = classify_similarity_band(
            semantic_similarity,
            related_threshold=self._related_threshold,
            strong_threshold=self._strong_threshold,
        )

        if entity_ambiguous and not same_entity:
            classification = MatchClassification.AMBIGUOUS_ENTITY_CANDIDATE
        elif same_entity and same_property and context_match and value_match:
            classification = MatchClassification.EXACT_MATCH_CANDIDATE
        elif band == "strong_match" and value_match and context_match:
            classification = MatchClassification.SEMANTIC_DUPLICATE_CANDIDATE
        elif same_entity and same_property and context_match and not value_match:
            classification = MatchClassification.DIFFERING_VALUE_CANDIDATE
        elif same_entity and same_property and not context_match:
            classification = MatchClassification.DIFFERENT_CONTEXT_CANDIDATE
        else:
            classification = MatchClassification.RELATED_CANDIDATE

        return RelatedMemoryCandidate(
            existing_memory_id=existing_memory.memory_id,
            existing_entity_id=existing_memory.entity_id,
            existing_entity=existing_memory.entity,
            existing_property=existing_memory.property,
            existing_value=existing_memory.value,
            existing_context=existing_memory.context,
            existing_valid_from=existing_memory.valid_from,
            existing_valid_until=existing_memory.valid_until,
            existing_source_id=existing_memory.source_id,
            existing_source_name=existing_memory.source_name,
            existing_source_verified=existing_memory.source_verified,
            existing_status=existing_memory.status.value,
            existing_raw_text=existing_memory.raw_text,
            same_entity=same_entity,
            same_property=same_property,
            context_match=context_match,
            value_match=value_match,
            matching_fields=matching_fields,
            differing_fields=differing_fields,
            semantic_similarity=round(float(semantic_similarity), 4),
            similarity_band=band,
            classification=classification,
            note="Requires Phase 4 reasoning",
        )
