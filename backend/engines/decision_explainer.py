"""Phase 4 deterministic explanation generator grounded strictly in evaluated evidence."""

from backend.models.confidence import ConfidenceBreakdown
from backend.models.decision import DecisionOperation
from backend.models.reasoning import (
    ConflictClassification,
    ContextReasoningResult,
    ContradictionAssessment,
    DependencyImpactItem,
    DuplicateAssessment,
    ProvenanceAssessment,
    TemporalReasoningResult,
)


class DecisionExplainer:
    """Produces human-readable justifications referencing only verified Phase 4 outputs."""

    def explain(
        self,
        *,
        recommended_action: DecisionOperation,
        conflict_type: ConflictClassification,
        entity: str,
        canonical_property: str,
        normalized_value: str,
        matched_memory_ids: list[str],
        context_assessment: ContextReasoningResult | None,
        temporal_assessment: TemporalReasoningResult | None,
        duplicate_assessment: DuplicateAssessment | None,
        contradiction_assessment: ContradictionAssessment | None,
        provenance_assessment: ProvenanceAssessment,
        confidence: ConfidenceBreakdown,
        affected_entities: list[DependencyImpactItem],
    ) -> str:
        """Build a concise, factually grounded explanation for the selected Phase 4 decision."""
        subject = f"{entity}.{canonical_property} = '{normalized_value}'"
        conf_pct = round(confidence.confidence_score * 100)
        parts: list[str] = [
            f"Recommended {recommended_action.value} ({conflict_type.value}) for {subject} "
            f"with heuristic evidence strength {confidence.confidence_score:.2f} ({conf_pct}%, {confidence.strength_band})."
        ]

        if duplicate_assessment and duplicate_assessment.is_duplicate:
            parts.append(duplicate_assessment.explanation)
        elif contradiction_assessment and contradiction_assessment.explanation:
            parts.append(contradiction_assessment.explanation)

        if temporal_assessment and temporal_assessment.relation.value != "NO_EXISTING_RECORD":
            parts.append(temporal_assessment.explanation)

        if context_assessment and context_assessment.explanation:
            parts.append(context_assessment.explanation)

        parts.append(provenance_assessment.explanation)

        if matched_memory_ids:
            parts.append(f"Matched candidate record(s): {', '.join(matched_memory_ids[:5])}.")

        if affected_entities:
            names = ", ".join(item.canonical_name for item in affected_entities[:5])
            parts.append(
                f"Dependent entities flagged for review (not auto-mutated): {names}."
            )

        if confidence.missing_evidence:
            parts.append(
                f"Evidence gaps noted: {', '.join(confidence.missing_evidence)}."
            )

        return " ".join(parts)
