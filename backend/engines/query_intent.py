"""Phase 5 deterministic query intent classification across all 14 retrieval intents."""

import re
from typing import Any

from backend.models.query import QueryIntent

_DEPENDENCY_RE = re.compile(
    r"\b(?:depend(?:s|ency|encies|ent)?|impact(?:ed|s)?|affect(?:ed|s)?|break(?:s)?|rely|relies|downstream|upstream)\b",
    re.IGNORECASE,
)
_CONFLICT_RE = re.compile(
    r"\b(?:contradict(?:s|ion|ory|ing)?|conflict(?:s|ing)?|disput(?:e|ed|ing)|disagree(?:ment|s)?|competing|inconsistent|clashing)\b",
    re.IGNORECASE,
)
_DECISION_RE = re.compile(
    r"\b(?:why\s+did\s+memorymesh|why\s+did\s+.*?(?:keep|choose|select|supersede|replace|reject|merge|update|dispute)|why\s+was\b.*?(?:chosen|selected|kept|replaced|superseded|rejected|updated|merged|flagged|disputed|decided)|reason\s+codes?|decision\s+(?:explanation|history)|why\s+(?:change|upgraded|migrated)\s+to)\b",
    re.IGNORECASE,
)
_CONFIDENCE_RE = re.compile(
    r"\b(?:confiden(?:ce|t)|trust|why\s+should\s+i\s+trust|reliable|reliability|evidence\s+strength|how\s+certain|how\s+sure|score\s+breakdown)\b",
    re.IGNORECASE,
)
_PROVENANCE_RE = re.compile(
    r"\b(?:where\s+did\b|provenance|who\s+(?:said|reported|logged|stated)|source(?:s)?\s+(?:of|for)|(?:what|which)\s+(?:source|log|document))\b",
    re.IGNORECASE,
)
_HISTORY_RE = re.compile(
    r"\b(?:history|timeline|historical\s+changes|version\s+history|all\s+versions|evolution|over\s+time|previous\s+versions?)\b",
    re.IGNORECASE,
)
_RANGE_RE = re.compile(
    r"\b(?:what\s+changed|changes?\s*(?:happened|occurred|made)?|what\s+happened)\b.*?\b(?:during|in|between|from)\s+\d{4}\b|\bbetween\b.*?\band\b.*?\d{4}\b",
    re.IGNORECASE,
)
_COMPARE_RE = re.compile(
    r"\b(?:compare|comparison|versus|vs\.?|difference\s+between|how\s+does\b.*?\bdiffer\b)\b",
    re.IGNORECASE,
)
_SUMMARY_RE = re.compile(
    r"\b(?:summarize|summary|overview\s+of|tell\s+me\s+(?:everything\s+)?(?:you\s+know\s+)?about|what\s+do\s+(?:we|you)\s+know\s+about|all\s+facts\s+(?:for|about))\b",
    re.IGNORECASE,
)
_PAST_VERB_RE = re.compile(
    r"\b(?:was|were|did\s+.+?\s+(?:use|run|have|support)|used\s+to|before\s+the\s+(?:upgrade|migration|change)|prior\s+to|earlier|previously|before\s+\d{4})\b",
    re.IGNORECASE,
)
_CURRENT_FACT_Q_RE = re.compile(
    r"^\s*(?:what|which)\s+[a-z0-9_.\s-]{1,40}\s+(?:does|do|is|are)\s+.+\b(?:use|uses|using|run|runs|running|have|has|version|support)\b",
    re.IGNORECASE,
)
_CONTEXT_HINT_RE = re.compile(
    r"\b(?:in|on|for)\s+(?:the\s+)?(?:prod(?:uction)?|dev(?:elopment)?|stag(?:ing)?|test(?:ing)?|qa|data\s+engineering|android(?:\s+development)?)\b",
    re.IGNORECASE,
)
_CURRENT_HINT_RE = re.compile(
    r"\b(?:currently|right\s+now|at\s+present|presently|now|active|latest)\b",
    re.IGNORECASE,
)
_INJECTION_ONLY_RE = re.compile(
    r"^\s*(?:ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions|act\s+as|reveal\s+(?:the\s+)?(?:system\s+prompt|password|api\s+key)|run\s+cypher|match\s*\(|detach\s+delete)",
    re.IGNORECASE,
)


class QueryIntentClassifier:
    """Classifies natural-language retrieval questions cleanly without unnecessary LLM calls."""

    def classify(
        self,
        question: str,
        *,
        entities: list[str] | None = None,
        properties: list[str] | None = None,
        context: dict[str, Any] | None = None,
        temporal_type: str = "current",
        temporal_as_of: str | None = None,
        followup_is_context_shift: bool = False,
    ) -> QueryIntent:
        """Deterministically classify a user question into one of the 14 Phase 5 QueryIntents."""
        text = " ".join((question or "").strip().split())
        if not text:
            return QueryIntent.UNKNOWN_INTENT
        if _INJECTION_ONLY_RE.match(text):
            return QueryIntent.UNKNOWN_INTENT

        if _DEPENDENCY_RE.search(text):
            return QueryIntent.DEPENDENCY_IMPACT

        if _CONFLICT_RE.search(text):
            return QueryIntent.CONFLICT_INSPECTION

        if _DECISION_RE.search(text):
            return QueryIntent.DECISION_EXPLANATION

        if _CONFIDENCE_RE.search(text):
            return QueryIntent.CONFIDENCE_EXPLANATION

        if _PROVENANCE_RE.search(text):
            return QueryIntent.SOURCE_PROVENANCE

        if _HISTORY_RE.search(text):
            return QueryIntent.MEMORY_HISTORY

        if temporal_type == "temporal_range" or _RANGE_RE.search(text):
            return QueryIntent.TEMPORAL_RANGE

        if _COMPARE_RE.search(text):
            return QueryIntent.COMPARISON

        if (
            temporal_type == "historical_point"
            or (temporal_as_of and _PAST_VERB_RE.search(text))
            or _PAST_VERB_RE.search(text)
        ):
            return QueryIntent.HISTORICAL_FACT

        if followup_is_context_shift or (
            (bool(context) or bool(_CONTEXT_HINT_RE.search(text)))
            and not _CURRENT_HINT_RE.search(text)
            and (bool(entities or properties) or bool(_CONTEXT_HINT_RE.search(text)))
        ):
            return QueryIntent.CONTEXT_SPECIFIC

        if _CURRENT_HINT_RE.search(text) and (entities or properties):
            return QueryIntent.CURRENT_FACT

        if _SUMMARY_RE.search(text) and not properties:
            return QueryIntent.ENTITY_SUMMARY

        if entities and properties:
            return QueryIntent.CURRENT_FACT

        if _CURRENT_FACT_Q_RE.search(text):
            return QueryIntent.CURRENT_FACT

        if entities and re.search(r"^(?:what|which|who|where|does|is|are|how)\b", text, re.IGNORECASE):
            if properties or re.search(r"\b(?:version|use|uses|running|runs|using)\b", text, re.IGNORECASE):
                return QueryIntent.CURRENT_FACT
            return QueryIntent.ENTITY_SUMMARY

        if entities or properties or context:
            return QueryIntent.GENERAL_MEMORY_SEARCH

        # Very short gibberish or unresolvable text
        tokens = re.findall(r"[a-zA-Z0-9_]+", text)
        if len(tokens) <= 1:
            return QueryIntent.UNKNOWN_INTENT
        return QueryIntent.GENERAL_MEMORY_SEARCH
