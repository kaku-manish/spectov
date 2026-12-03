"""Unit tests for Phase 4 ContextReasoningEngine."""

from backend.engines.context_reasoning import ContextReasoningEngine
from backend.models.reasoning import ContextCompatibility


def test_exact_match_and_alias_equivalence() -> None:
    engine = ContextReasoningEngine()
    res = engine.evaluate(
        {"env": "prod"},
        {"environment": "production"},
    )
    assert res.compatibility == ContextCompatibility.EXACT_MATCH
    assert res.is_exact_match is True


def test_distinct_contexts_allow_coexistence() -> None:
    engine = ContextReasoningEngine()
    res = engine.evaluate(
        {"environment": "staging"},
        {"environment": "production"},
    )
    assert res.compatibility == ContextCompatibility.DIFFERENT_CONTEXT
    assert res.can_coexist is True

    disjoint = engine.evaluate(
        {"project": "atlas"},
        {"environment": "production"},
    )
    assert disjoint.compatibility == ContextCompatibility.DIFFERENT_CONTEXT
    assert disjoint.can_coexist is True


def test_missing_context_never_matches_explicit_context() -> None:
    engine = ContextReasoningEngine()
    res = engine.evaluate({}, {"environment": "production"})
    assert res.compatibility == ContextCompatibility.UNKNOWN_CONTEXT
    assert res.is_exact_match is False
    assert res.can_coexist is False


def test_partial_and_compatible_contexts() -> None:
    engine = ContextReasoningEngine()
    partial = engine.evaluate(
        {"environment": "production"},
        {"environment": "production", "region": "us-east"},
    )
    assert partial.compatibility == ContextCompatibility.PARTIAL_CONTEXT
    assert "region" in partial.missing_dimensions

    compat = engine.evaluate(
        {"environment": "production", "region": "us-east"},
        {"environment": "production"},
    )
    assert compat.compatibility == ContextCompatibility.COMPATIBLE_CONTEXT
