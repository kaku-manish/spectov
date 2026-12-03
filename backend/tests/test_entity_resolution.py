"""Automated tests for deterministic, alias, ambiguous, and semantic entity resolution."""

from backend.engines.entity_resolution import EntityResolutionEngine
from backend.tests.in_memory_store import FakeEntityRepository, InMemoryGraphState


def _seeded_entity_repo() -> FakeEntityRepository:
    state = InMemoryGraphState()
    repo = FakeEntityRepository(state)
    repo.create(
        entity_id="ENT-SERVER-A",
        canonical_name="Server A",
        normalized_name="server a",
        entity_type="infrastructure",
        aliases=["srv-a", "Main App Server"],
        normalized_aliases=["srv a", "main app server"],
        description=None,
        created_at="2026-01-01T00:00:00Z",
    )
    repo.create(
        entity_id="ENT-SERVER-B",
        canonical_name="Server B",
        normalized_name="server b",
        entity_type="infrastructure",
        aliases=[],
        normalized_aliases=[],
        description=None,
        created_at="2026-01-01T00:00:00Z",
    )
    return repo


def test_entity_resolution_exact_and_alias_matches() -> None:
    repo = _seeded_entity_repo()
    resolver = EntityResolutionEngine(entity_repo=repo, embedding_service=None)

    res1 = resolver.resolve("server-a", use_semantic=False)
    assert res1.entity_id == "ENT-SERVER-A"
    assert res1.canonical_entity == "Server A"
    assert res1.match_type == "normalized_exact"
    assert res1.requires_review is False

    res2 = resolver.resolve("SRV-A", use_semantic=False)
    assert res2.entity_id == "ENT-SERVER-A"
    assert res2.match_type == "alias_exact"
    assert res2.requires_review is False


def test_entity_resolution_flags_candidates_and_does_not_auto_merge() -> None:
    repo = _seeded_entity_repo()
    resolver = EntityResolutionEngine(entity_repo=repo, embedding_service=None)

    res = resolver.resolve("Production Server A", use_semantic=False)
    assert res.entity_id is None
    assert res.requires_review is True
    assert any(c.entity_id == "ENT-SERVER-A" for c in res.candidates)

    brand_new = resolver.resolve("Kubernetes Ingress Gateway", use_semantic=False)
    assert brand_new.match_type == "new_entity"
    assert brand_new.entity_id is None
    assert brand_new.canonical_entity == "Kubernetes Ingress Gateway"
