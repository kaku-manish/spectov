"""Phase 5 unit tests for QueryIntentClassifier and QueryUnderstandingEngine."""

from unittest.mock import MagicMock

from backend.engines.query_intent import QueryIntentClassifier
from backend.engines.query_understanding import QueryUnderstandingEngine
from backend.models.conversation import ConversationDetailResponse, ConversationMessage
from backend.models.query import QueryIntent
from backend.tests.in_memory_store import FakeEntityRepository, InMemoryGraphState
from backend.utils.exceptions import ServiceUnavailableError


def _make_entity_repo() -> FakeEntityRepository:
    state = InMemoryGraphState()
    state.entities["ENT-SERVER-DEMO"] = {
        "entity_id": "ENT-SERVER-DEMO",
        "canonical_name": "Server Demo",
        "normalized_name": "server demo",
        "entity_type": "infrastructure",
        "aliases": ["demo-server", "prod demo"],
        "normalized_aliases": ["demo server", "prod demo"],
        "description": "Primary demo server",
        "created_at": "2026-01-01T00:00:00Z",
    }
    state.entities["ENT-POSTGRES"] = {
        "entity_id": "ENT-POSTGRES",
        "canonical_name": "Postgres Primary",
        "normalized_name": "postgres primary",
        "entity_type": "database",
        "aliases": ["pg-primary"],
        "normalized_aliases": ["pg primary"],
        "description": "Primary transactional DB",
        "created_at": "2026-01-01T00:00:00Z",
    }
    return FakeEntityRepository(state)


def test_intent_classifier_covers_all_phase5_categories() -> None:
    clf = QueryIntentClassifier()
    assert clf.classify("What Python version does Server Demo use?") == QueryIntent.CURRENT_FACT
    assert clf.classify("What did Server Demo run on February 2026?") == QueryIntent.HISTORICAL_FACT
    assert clf.classify("What changed during 2025?") == QueryIntent.TEMPORAL_RANGE
    assert clf.classify("Show Python upgrade history of Server Demo") == QueryIntent.MEMORY_HISTORY
    assert clf.classify("What Python version does Server Demo use in development?") == QueryIntent.CONTEXT_SPECIFIC
    assert clf.classify("Are there any unresolved conflicts for Server Demo?") == QueryIntent.CONFLICT_INSPECTION
    assert clf.classify("Where did the Python 3.12 memory come from?") == QueryIntent.SOURCE_PROVENANCE
    assert clf.classify("How confident is the system about Server Demo's Python version?") == QueryIntent.CONFIDENCE_EXPLANATION
    assert clf.classify("Why did the system choose REPLACE or keep Python 3.12?") == QueryIntent.DECISION_EXPLANATION
    assert clf.classify("Which apps are impacted if Postgres Primary changes?") == QueryIntent.DEPENDENCY_IMPACT
    assert clf.classify("Tell me everything you know about Server Demo") == QueryIntent.ENTITY_SUMMARY
    assert clf.classify("Compare development vs production Python on Server Demo") == QueryIntent.COMPARISON


def test_query_understanding_resolves_aliases_properties_contexts_and_dates() -> None:
    engine = QueryUnderstandingEngine(entity_repo=_make_entity_repo())
    sq = engine.parse(
        "What Python version did demo-server run in production on June 1, 2024?",
        allow_gemini_fallback=False,
    )
    assert sq.query_intent == QueryIntent.HISTORICAL_FACT
    assert "ENT-SERVER-DEMO" in sq.resolved_entity_ids
    assert "Server Demo" in sq.entities
    assert "python_version" in sq.properties
    assert sq.context == {"environment": "production"}
    assert sq.temporal_scope.type == "historical_point"
    assert sq.temporal_scope.as_of is not None
    assert sq.temporal_scope.as_of.startswith("2024-06-01")
    assert sq.include_historical is True


def test_query_understanding_extracts_unknown_entities_cleanly() -> None:
    engine = QueryUnderstandingEngine(entity_repo=_make_entity_repo())
    sq1 = engine.parse("What operating system does Server Q use?", allow_gemini_fallback=False)
    assert "Server Q" in sq1.entities
    assert sq1.resolved_entity_ids == []

    sq2 = engine.parse(
        "What is the nuclear fusion reactor output of Mars Base Alpha?",
        allow_gemini_fallback=False,
    )
    assert "Mars Base Alpha" in sq2.entities
    assert sq2.resolved_entity_ids == []


def test_query_understanding_inherits_entities_and_shifts_context_on_followup() -> None:
    engine = QueryUnderstandingEngine(entity_repo=_make_entity_repo())
    conv = ConversationDetailResponse(
        conversation_id="CONV-001",
        title="Server Demo QA",
        active_entities=["Server Demo"],
        active_properties=["python_version"],
        active_context={"environment": "production"},
        messages=[
            ConversationMessage(
                message_id="MSG-1",
                conversation_id="CONV-001",
                role="user",
                content="What Python version does Server Demo use in production?",
                resolved_entities=["Server Demo"],
                resolved_entity_ids=["ENT-SERVER-DEMO"],
                resolved_properties=["python_version"],
                context={"environment": "production"},
                timestamp="2026-06-01T10:00:00Z",
            )
        ],
        created_at="2026-06-01T10:00:00Z",
        updated_at="2026-06-01T10:00:00Z",
    )

    sq_dev = engine.parse("What about development?", conversation=conv, allow_gemini_fallback=False)
    assert sq_dev.parsed_from_conversation is True
    assert "ENT-SERVER-DEMO" in sq_dev.resolved_entity_ids
    assert "python_version" in sq_dev.properties
    assert sq_dev.context == {"environment": "development"}

    sq_hist = engine.parse("What did it use before the upgrade?", conversation=conv, allow_gemini_fallback=False)
    assert sq_hist.parsed_from_conversation is True
    assert "ENT-SERVER-DEMO" in sq_hist.resolved_entity_ids
    assert sq_hist.include_historical is True


def test_query_understanding_vague_question_flags_clarification_without_crashing_on_gemini_error() -> None:
    mock_gemini = MagicMock()
    mock_gemini.is_configured = True
    mock_gemini.extract_structured_json.side_effect = ServiceUnavailableError("Gemini offline")
    engine = QueryUnderstandingEngine(entity_repo=_make_entity_repo(), gemini_service=mock_gemini)

    sq = engine.parse("Which version?", allow_gemini_fallback=True)
    assert sq.requires_clarification is True
    assert sq.clarification_reason
    assert sq.used_gemini_parser is False


def test_query_understanding_merges_valid_gemini_refinement_safely() -> None:
    mock_gemini = MagicMock()
    mock_gemini.is_configured = True
    mock_gemini.extract_structured_json.return_value = (
        '{"query_intent": "context_specific", "entities": ["Server Demo"], '
        '"properties": ["python_version"], "context": {"environment": "staging"}, '
        '"temporal_scope": {"type": "current"}, "requires_clarification": false}'
    )
    engine = QueryUnderstandingEngine(entity_repo=_make_entity_repo(), gemini_service=mock_gemini)

    sq = engine.parse("Check staging runtime setup please", allow_gemini_fallback=True)
    assert sq.used_gemini_parser is True
    assert sq.query_intent == QueryIntent.CONTEXT_SPECIFIC
    assert "ENT-SERVER-DEMO" in sq.resolved_entity_ids
    assert "python_version" in sq.properties
    assert sq.context == {"environment": "staging"}
