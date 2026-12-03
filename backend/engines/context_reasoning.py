"""Phase 4 context compatibility and coexistence reasoning engine."""

from typing import Any

from backend.engines.context_extraction import ContextExtractionEngine
from backend.models.reasoning import ContextCompatibility, ContextReasoningResult


class ContextReasoningEngine:
    """Evaluates whether an incoming memory's context matches, narrows, misses, or coexists with existing memories."""

    def __init__(self, context_extractor: ContextExtractionEngine | None = None) -> None:
        self._extractor = context_extractor or ContextExtractionEngine()

    def normalize(self, raw_context: dict[str, Any] | None) -> dict[str, Any]:
        """Normalize context keys and canonical values without inventing missing dimensions."""
        return self._extractor.normalize_context(raw_context)

    def evaluate(
        self,
        incoming_context: dict[str, Any] | None,
        existing_context: dict[str, Any] | None,
    ) -> ContextReasoningResult:
        """Compare canonical incoming and existing contexts and classify compatibility."""
        inc = self.normalize(incoming_context)
        ex = self.normalize(existing_context)

        shared_dims = sorted(set(inc.keys()) & set(ex.keys()))
        differing_dims = sorted(
            dim for dim in shared_dims if str(inc[dim]).lower() != str(ex[dim]).lower()
        )
        missing_dims = sorted(set(ex.keys()) - set(inc.keys()))
        extra_dims = sorted(set(inc.keys()) - set(ex.keys()))

        if inc == ex:
            return ContextReasoningResult(
                compatibility=ContextCompatibility.EXACT_MATCH,
                incoming_context=inc,
                existing_context=ex,
                shared_dimensions=shared_dims,
                differing_dimensions=[],
                missing_dimensions=[],
                can_coexist=False,
                is_exact_match=True,
                explanation=(
                    "Incoming and existing contexts match exactly."
                    if inc
                    else "Both incoming and existing records have unspecified/global context."
                ),
            )

        if not inc and ex:
            # Missing incoming context must NEVER match an explicit existing context automatically.
            return ContextReasoningResult(
                compatibility=ContextCompatibility.UNKNOWN_CONTEXT,
                incoming_context=inc,
                existing_context=ex,
                shared_dimensions=[],
                differing_dimensions=[],
                missing_dimensions=sorted(ex.keys()),
                can_coexist=False,
                is_exact_match=False,
                explanation=(
                    f"Incoming statement has no explicit context while existing memory is scoped to {ex}; "
                    "cannot assume context equivalence."
                ),
            )

        if inc and not ex:
            return ContextReasoningResult(
                compatibility=ContextCompatibility.PARTIAL_CONTEXT,
                incoming_context=inc,
                existing_context=ex,
                shared_dimensions=[],
                differing_dimensions=[],
                missing_dimensions=[],
                can_coexist=False,
                is_exact_match=False,
                explanation=(
                    f"Incoming statement specifies context {inc} while existing memory has unspecified scope."
                ),
            )

        if differing_dims:
            return ContextReasoningResult(
                compatibility=ContextCompatibility.DIFFERENT_CONTEXT,
                incoming_context=inc,
                existing_context=ex,
                shared_dimensions=shared_dims,
                differing_dimensions=differing_dims,
                missing_dimensions=missing_dims,
                can_coexist=True,
                is_exact_match=False,
                explanation=(
                    f"Distinct values on context dimension(s) {', '.join(differing_dims)} "
                    f"({inc} vs {ex}) allow legitimate coexistence."
                ),
            )

        if not shared_dims and (missing_dims or extra_dims):
            # Completely disjoint explicit contexts (e.g., project=atlas vs environment=production)
            return ContextReasoningResult(
                compatibility=ContextCompatibility.DIFFERENT_CONTEXT,
                incoming_context=inc,
                existing_context=ex,
                shared_dimensions=[],
                differing_dimensions=[],
                missing_dimensions=missing_dims,
                can_coexist=True,
                is_exact_match=False,
                explanation=(
                    f"Disjoint explicit contexts ({inc} vs {ex}) represent distinct operational scopes."
                ),
            )

        if missing_dims and shared_dims:
            return ContextReasoningResult(
                compatibility=ContextCompatibility.PARTIAL_CONTEXT,
                incoming_context=inc,
                existing_context=ex,
                shared_dimensions=shared_dims,
                differing_dimensions=[],
                missing_dimensions=missing_dims,
                can_coexist=False,
                is_exact_match=False,
                explanation=(
                    f"Incoming context {inc} shares {', '.join(shared_dims)} with existing {ex} "
                    f"but omits dimension(s) {', '.join(missing_dims)}."
                ),
            )

        return ContextReasoningResult(
            compatibility=ContextCompatibility.COMPATIBLE_CONTEXT,
            incoming_context=inc,
            existing_context=ex,
            shared_dimensions=shared_dims,
            differing_dimensions=[],
            missing_dimensions=missing_dims,
            can_coexist=False,
            is_exact_match=False,
            explanation=(
                f"Incoming context {inc} refines existing {ex} along extra dimension(s) {', '.join(extra_dims)}."
            ),
        )

    def evaluate_completeness(
        self,
        context: dict[str, Any] | None,
        *,
        context_scoped: bool = True,
    ) -> tuple[float, list[str]]:
        """Return (context_quality_score [0..1], missing_evidence_flags) without fabricating missing context."""
        inc = self.normalize(context)
        if not inc:
            if context_scoped:
                return (0.45, ["missing_context"])
            return (0.75, [])
        if len(inc) == 1:
            return (0.90, [])
        return (1.0, [])
