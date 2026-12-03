"""Phase 4 versioned reasoning policy and provenance reliability service."""

from backend.config import Settings, load_settings
from backend.models.policy import (
    DEFAULT_SOURCE_RELIABILITY_POLICY,
    ConfidenceWeights,
    ReasoningPolicyConfig,
)


class PolicyService:
    """Builds and exposes immutable versioned Phase 4 reasoning policy configuration."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or load_settings()

    def get_policy(self) -> ReasoningPolicyConfig:
        """Return server-enforced confidence weights, thresholds, depth bounds, and provenance rules."""
        weights = ConfidenceWeights(
            source_reliability=self._settings.source_reliability_weight,
            independent_corroboration=self._settings.corroboration_weight,
            temporal_quality=self._settings.temporal_quality_weight,
            context_quality=self._settings.context_quality_weight,
            evidence_consistency=self._settings.evidence_consistency_weight,
        )
        return ReasoningPolicyConfig(
            policy_version=self._settings.reasoning_policy_version,
            reasoning_enabled=self._settings.reasoning_enabled,
            auto_apply_decisions=self._settings.auto_apply_decisions,
            decision_mode=(
                "semi_auto_low_risk"
                if self._settings.auto_apply_decisions
                else "review_and_confirm"
            ),
            confidence_high_threshold=self._settings.confidence_high_threshold,
            confidence_medium_threshold=self._settings.confidence_medium_threshold,
            dependency_max_depth=self._settings.dependency_max_depth,
            weights=weights,
            source_reliability_policy={
                k: dict(v) for k, v in DEFAULT_SOURCE_RELIABILITY_POLICY.items()
            },
        )
