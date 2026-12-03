"""Versioned Phase 4 reasoning policy and provenance reliability configuration schemas."""

from typing import Literal

from pydantic import BaseModel, Field, model_validator


DEFAULT_SOURCE_RELIABILITY_POLICY: dict[str, dict[str, float]] = {
    "Deployment log": {"verified": 0.95, "unverified": 0.55},
    "Official database": {"verified": 0.95, "unverified": 0.60},
    "Verified API": {"verified": 0.90, "unverified": 0.50},
    "Internal documentation": {"verified": 0.80, "unverified": 0.45},
    "Authenticated user": {"verified": 0.65, "unverified": 0.50},
    "User statement": {"verified": 0.60, "unverified": 0.45},
    "Unverified source": {"verified": 0.40, "unverified": 0.35},
    "unknown": {"verified": 0.30, "unverified": 0.30},
}


class ConfidenceWeights(BaseModel):
    """Normalized weights governing heuristic evidence-strength scoring."""

    source_reliability: float = Field(default=0.35, ge=0.0, le=1.0)
    independent_corroboration: float = Field(default=0.25, ge=0.0, le=1.0)
    temporal_quality: float = Field(default=0.15, ge=0.0, le=1.0)
    context_quality: float = Field(default=0.15, ge=0.0, le=1.0)
    evidence_consistency: float = Field(default=0.10, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def ensure_weights_sum_to_one(self) -> "ConfidenceWeights":
        total = (
            self.source_reliability
            + self.independent_corroboration
            + self.temporal_quality
            + self.context_quality
            + self.evidence_consistency
        )
        if abs(total - 1.0) > 1e-4:
            raise ValueError(
                f"Confidence weights must sum to 1.0 (got {total:.4f})."
            )
        return self


class ReasoningPolicyConfig(BaseModel):
    """Read-only versioned Phase 4 reasoning policy snapshot exposed via /api/reasoning/policies."""

    policy_version: str = Field(default="1.0", min_length=1)
    reasoning_enabled: bool = True
    auto_apply_decisions: bool = False
    decision_mode: Literal["review_and_confirm", "semi_auto_low_risk"] = "review_and_confirm"
    confidence_high_threshold: float = Field(default=0.80, ge=0.0, le=1.0)
    confidence_medium_threshold: float = Field(default=0.50, ge=0.0, le=1.0)
    dependency_max_depth: int = Field(default=3, ge=1, le=5)
    weights: ConfidenceWeights = Field(default_factory=ConfidenceWeights)
    source_reliability_policy: dict[str, dict[str, float]] = Field(
        default_factory=lambda: {
            k: dict(v) for k, v in DEFAULT_SOURCE_RELIABILITY_POLICY.items()
        }
    )
    assumptions: list[str] = Field(
        default_factory=lambda: [
            "Confidence scores measure heuristic evidence strength, not calibrated statistical truth probability.",
            "Semantic embedding similarity is never treated as factual confidence.",
            "Missing context never matches an explicit context automatically.",
            "Repeated claims from the same source_id do not increase independent corroboration.",
            "Software version comparisons preserve string tokens ('3.10' != '3.1').",
            "Automatic replacement of authoritative current records is disabled without stronger authorized correction evidence or explicit review.",
        ]
    )

    @model_validator(mode="after")
    def validate_thresholds(self) -> "ReasoningPolicyConfig":
        if self.confidence_high_threshold < self.confidence_medium_threshold:
            raise ValueError(
                "confidence_high_threshold must be >= confidence_medium_threshold."
            )
        return self
