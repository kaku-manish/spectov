"""Phase 4 explainable heuristic evidence-strength scoring engine."""

from typing import Any

from backend.engines.context_reasoning import ContextReasoningEngine
from backend.engines.temporal_reasoning import TemporalReasoningEngine
from backend.models.confidence import ConfidenceBreakdown, ConfidenceFactors
from backend.models.policy import ReasoningPolicyConfig
from backend.models.reasoning import (
    ConflictClassification,
    ProvenanceAssessment,
    TemporalRelation,
)


class ConfidenceScoringEngine:
    """Computes transparent, reproducible evidence-strength scores without treating vector similarity as confidence."""

    def __init__(
        self,
        *,
        policy_config: ReasoningPolicyConfig | None = None,
        context_reasoning: ContextReasoningEngine | None = None,
        temporal_reasoning: TemporalReasoningEngine | None = None,
    ) -> None:
        self._policy = policy_config or ReasoningPolicyConfig()
        self._ctx_reasoning = context_reasoning or ContextReasoningEngine()
        self._temp_reasoning = temporal_reasoning or TemporalReasoningEngine()

    def compute(
        self,
        *,
        provenance: ProvenanceAssessment,
        valid_from: str | None,
        valid_until: str | None,
        temporal_precision: str = "none",
        temporal_expression: str | None = None,
        assertion_type: str = "affirmed",
        context: dict[str, Any] | None = None,
        context_scoped: bool = True,
        contradicts: bool = False,
        contradiction_classification: ConflictClassification = ConflictClassification.NO_CONFLICT,
        temporal_relation: TemporalRelation | None = None,
        ambiguity_flags: list[str] | None = None,
    ) -> ConfidenceBreakdown:
        """Compute [0.0, 1.0] weighted heuristic evidence strength and list all missing evidence gaps."""
        missing_evidence: list[str] = []
        weights = self._policy.weights

        # 1. Source reliability
        source_factor = provenance.context_adjusted_authority
        if not provenance.source_verified:
            missing_evidence.append("unverified_source")
        if provenance.source_type in {None, "", "unknown"}:
            missing_evidence.append("unregistered_or_unknown_source")

        # 2. Independent corroboration (never increases for same_source_id repeats)
        ind = provenance.independent_supporting_sources
        if ind == 0:
            corroboration_factor = 0.25 if contradicts else 0.45
            missing_evidence.append("no_independent_corroboration")
        elif ind == 1:
            corroboration_factor = 0.62 if contradicts else 0.78
        elif ind == 2:
            corroboration_factor = 0.80 if contradicts else 0.92
        else:
            corroboration_factor = 0.90 if contradicts else 1.0

        # 3. Temporal specificity (older valid historical facts are NOT penalized for age)
        temporal_factor, temporal_missing = self._temp_reasoning.compute_temporal_quality(
            valid_from=valid_from,
            valid_until=valid_until,
            temporal_precision=temporal_precision,
            temporal_expression=temporal_expression,
            assertion_type=assertion_type,
        )
        missing_evidence.extend(temporal_missing)

        # 4. Context completeness (missing context never equals full quality on scoped properties)
        context_factor, context_missing = self._ctx_reasoning.evaluate_completeness(
            context,
            context_scoped=context_scoped,
        )
        missing_evidence.extend(context_missing)

        # 5. Evidence consistency
        in_assertion = (assertion_type or "affirmed").lower()
        if in_assertion in {"uncertain", "conditional"}:
            consistency_factor = 0.25
            missing_evidence.append("uncertain_or_conditional_claim")
        elif contradiction_classification in {
            ConflictClassification.NO_CONFLICT,
            ConflictClassification.SEMANTIC_DUPLICATE,
            ConflictClassification.CONTEXT_DIFFERENCE,
        }:
            consistency_factor = 1.0
        elif contradiction_classification == ConflictClassification.TEMPORAL_UPDATE:
            if temporal_relation == TemporalRelation.EXPLICIT_MIGRATION:
                consistency_factor = 0.90
            else:
                consistency_factor = 0.75
        elif contradiction_classification in {
            ConflictClassification.AMBIGUOUS_CONTEXT,
            ConflictClassification.AMBIGUOUS_ENTITY,
            ConflictClassification.PARTIAL_INFORMATION,
        }:
            consistency_factor = 0.45
            missing_evidence.append("ambiguous_context_or_entity")
        elif contradiction_classification == ConflictClassification.INSUFFICIENT_EVIDENCE:
            consistency_factor = 0.35
            missing_evidence.append("insufficient_evidence")
        else:
            # DIRECT_CONTRADICTION, NEGATION_CONFLICT, SOURCE_DISAGREEMENT, TEMPORAL_OVERLAP
            margin = provenance.authority_margin or 0.0
            consistency_factor = 0.35 if margin > 0.20 else 0.15
            missing_evidence.append("unresolved_active_contradiction")

        if ambiguity_flags:
            for flag in ambiguity_flags:
                if flag not in missing_evidence:
                    missing_evidence.append(flag)

        weighted_score = (
            weights.source_reliability * source_factor
            + weights.independent_corroboration * corroboration_factor
            + weights.temporal_quality * temporal_factor
            + weights.context_quality * context_factor
            + weights.evidence_consistency * consistency_factor
        )
        if in_assertion in {"uncertain", "conditional"}:
            weighted_score = min(weighted_score, 0.49)

        score = round(max(0.0, min(1.0, weighted_score)), 4)

        if score >= self._policy.confidence_high_threshold:
            band = "high"
        elif score >= self._policy.confidence_medium_threshold:
            band = "medium"
        else:
            band = "low"

        # Deduplicate preserving order
        dedup_missing = list(dict.fromkeys(missing_evidence))

        return ConfidenceBreakdown(
            confidence_score=score,
            score_type="heuristic_evidence_strength",
            strength_band=band,
            factors=ConfidenceFactors(
                source_reliability=round(source_factor, 4),
                independent_corroboration=round(corroboration_factor, 4),
                temporal_quality=round(temporal_factor, 4),
                context_quality=round(context_factor, 4),
                evidence_consistency=round(consistency_factor, 4),
            ),
            weights={
                "source_reliability": weights.source_reliability,
                "independent_corroboration": weights.independent_corroboration,
                "temporal_quality": weights.temporal_quality,
                "context_quality": weights.context_quality,
                "evidence_consistency": weights.evidence_consistency,
            },
            missing_evidence=dedup_missing,
            policy_version=self._policy.policy_version,
            details={
                "source_type": provenance.source_type,
                "source_verified": provenance.source_verified,
                "independent_supporting_sources": provenance.independent_supporting_sources,
                "same_source_repeat_count": provenance.same_source_repeat_count,
                "contradicting_source_count": provenance.contradicting_source_count,
                "temporal_precision": temporal_precision,
                "contradiction_classification": contradiction_classification.value,
            },
        )
