"""Explainable evidence-based confidence scoring schemas (Phase 4)."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class ConfidenceFactors(BaseModel):
    """Normalized [0.0, 1.0] component factors behind heuristic evidence strength."""

    source_reliability: float = Field(..., ge=0.0, le=1.0)
    independent_corroboration: float = Field(..., ge=0.0, le=1.0)
    temporal_quality: float = Field(..., ge=0.0, le=1.0)
    context_quality: float = Field(..., ge=0.0, le=1.0)
    evidence_consistency: float = Field(..., ge=0.0, le=1.0)


class ConfidenceBreakdown(BaseModel):
    """Reproducible heuristic evidence-strength score breakdown."""

    confidence_score: float = Field(..., ge=0.0, le=1.0)
    score_type: str = "heuristic_evidence_strength"
    strength_band: Literal["high", "medium", "low"]
    factors: ConfidenceFactors
    weights: dict[str, float] = Field(default_factory=dict)
    missing_evidence: list[str] = Field(default_factory=list)
    policy_version: str = "1.0"
    details: dict[str, Any] = Field(default_factory=dict)
    disclaimer: str = (
        "Heuristic evidence strength computed from source policy weights, independent "
        "corroboration, temporal specificity, context completeness, and evidence consistency; "
        "not a calibrated statistical probability."
    )
