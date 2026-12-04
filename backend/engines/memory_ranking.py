"""Phase 5 explainable evidence-based memory ranking engine."""

from dataclasses import dataclass

from backend.engines.confidence import ConfidenceScoringEngine
from backend.engines.context_reasoning import ContextReasoningEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.engines.provenance_reasoning import ProvenanceReasoningEngine
from backend.models.confidence import ConfidenceBreakdown
from backend.models.entity import normalize_entity_name
from backend.models.memory import MemoryRecordResponse, MemoryStatus
from backend.models.query import StructuredQuery
from backend.models.reasoning import ConflictClassification
from backend.models.retrieval import RankingFactors
from backend.models.source import SourceResponse


@dataclass(frozen=True)
class RankingWeights:
    """Configurable normalized ranking weights (must sum to 1.0)."""

    semantic: float = 0.25
    entity: float = 0.20
    property: float = 0.15
    context: float = 0.15
    temporal: float = 0.15
    evidence: float = 0.10


class MemoryRankingEngine:
    """Ranks eligible memories transparently without conflating similarity with factual confidence."""

    def __init__(
        self,
        *,
        weights: RankingWeights | None = None,
        property_engine: PropertyNormalizationEngine | None = None,
        context_reasoning: ContextReasoningEngine | None = None,
        provenance_engine: ProvenanceReasoningEngine | None = None,
        confidence_engine: ConfidenceScoringEngine | None = None,
    ) -> None:
        self._weights = weights or RankingWeights()
        self._prop_engine = property_engine or PropertyNormalizationEngine()
        self._ctx_reasoning = context_reasoning or ContextReasoningEngine()
        self._prov_engine = provenance_engine or ProvenanceReasoningEngine()
        self._conf_engine = confidence_engine or ConfidenceScoringEngine()

    @property
    def weights_dict(self) -> dict[str, float]:
        return {
            "semantic_relevance": self._weights.semantic,
            "entity_match": self._weights.entity,
            "property_match": self._weights.property,
            "context_match": self._weights.context,
            "temporal_match": self._weights.temporal,
            "evidence_strength": self._weights.evidence,
        }

    def compute_evidence_breakdown(
        self,
        memory: MemoryRecordResponse,
        *,
        source: SourceResponse | None = None,
        has_conflict: bool = False,
    ) -> ConfidenceBreakdown:
        """Compute deterministic heuristic evidence breakdown from stored provenance, dates, and context."""
        can_prop, _, _ = self._prop_engine.normalize_fact(
            memory.property, value=memory.value, raw_text=memory.raw_text
        )
        can_prop = can_prop or memory.property
        src_obj = source
        if src_obj is None and memory.source_id:
            src_obj = SourceResponse(
                source_id=memory.source_id,
                source_name=memory.source_name or memory.source_id,
                source_type=memory.source_type or "unknown",
                reliability_score=memory.source_reliability,
                verified=bool(memory.source_verified),
                created_at=memory.recorded_at,
            )

        prov = self._prov_engine.evaluate(
            incoming_source_id=memory.source_id,
            incoming_source=src_obj,
            entity_type="concept",
            canonical_property=can_prop,
            context=memory.context,
            supporting_memories=[],
            contradicting_memories=[],
        )
        spec = self._prop_engine.get_spec(can_prop)
        return self._conf_engine.compute(
            provenance=prov,
            valid_from=memory.valid_from,
            valid_until=memory.valid_until,
            temporal_precision=memory.temporal_precision or ("day" if memory.valid_from else "none"),
            temporal_expression=memory.temporal_expression,
            assertion_type=memory.assertion_type or "affirmed",
            context=memory.context,
            context_scoped=spec.context_scoped if spec is not None else True,
            contradicts=has_conflict,
            contradiction_classification=(
                ConflictClassification.SOURCE_DISAGREEMENT
                if has_conflict
                else ConflictClassification.NO_CONFLICT
            ),
        )

    def score_candidate(
        self,
        *,
        memory: MemoryRecordResponse,
        structured_query: StructuredQuery,
        semantic_similarity: float,
        context_score: float,
        temporal_score: float,
        source: SourceResponse | None = None,
        has_conflict: bool = False,
    ) -> tuple[float, RankingFactors, ConfidenceBreakdown]:
        """Score an already-eligible candidate cleanly across all 6 configured ranking dimensions."""
        # Entity match factor
        if not structured_query.entities and not structured_query.resolved_entity_ids:
            entity_match = 0.5
        elif memory.entity_id in structured_query.resolved_entity_ids:
            entity_match = 1.0
        else:
            norm_mem_ent = normalize_entity_name(memory.entity)
            if any(normalize_entity_name(e) == norm_mem_ent for e in structured_query.entities):
                entity_match = 1.0
            else:
                entity_match = 0.0

        # Property match factor
        can_mem_prop, _, _ = self._prop_engine.normalize_fact(
            memory.property, value=memory.value, raw_text=memory.raw_text
        )
        can_mem_prop = can_mem_prop or memory.property
        if not structured_query.properties:
            property_match = 0.6
        else:
            norm_q_props = {
                (self._prop_engine.normalize(p)[0] or p) for p in structured_query.properties
            }
            property_match = 1.0 if can_mem_prop in norm_q_props else 0.15

        breakdown = self.compute_evidence_breakdown(
            memory, source=source, has_conflict=has_conflict
        )
        evidence_strength = (
            float(memory.confidence)
            if memory.confidence is not None
            else breakdown.confidence_score
        )
        sem_clamped = max(0.0, min(1.0, float(semantic_similarity)))

        factors = RankingFactors(
            semantic_relevance=round(sem_clamped, 4),
            entity_match=round(entity_match, 4),
            property_match=round(property_match, 4),
            context_match=round(max(0.0, min(1.0, context_score)), 4),
            temporal_match=round(max(0.0, min(1.0, temporal_score)), 4),
            evidence_strength=round(max(0.0, min(1.0, evidence_strength)), 4),
        )
        score = round(
            self._weights.semantic * factors.semantic_relevance
            + self._weights.entity * factors.entity_match
            + self._weights.property * factors.property_match
            + self._weights.context * factors.context_match
            + self._weights.temporal * factors.temporal_match
            + self._weights.evidence * factors.evidence_strength,
            4,
        )
        return score, factors, breakdown

    @staticmethod
    def status_priority(status: str) -> int:
        """Authoritative states strictly rank ahead of disputed/pending/rejected."""
        order = {
            MemoryStatus.CURRENT.value: 5,
            MemoryStatus.HISTORICAL.value: 4,
            MemoryStatus.SCHEDULED.value: 3,
            MemoryStatus.PENDING_REVIEW.value: 2,
            MemoryStatus.DISPUTED.value: 1,
            MemoryStatus.ARCHIVED.value: 0,
            MemoryStatus.REJECTED.value: 0,
        }
        return order.get(status, 0)
