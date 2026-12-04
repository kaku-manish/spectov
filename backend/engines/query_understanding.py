"""Phase 5 query understanding engine converting natural-language questions to StructuredQuery."""

from datetime import datetime
import json
from pathlib import Path
import re
from typing import Any

from backend.engines.context_extraction import ContextExtractionEngine
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.engines.query_intent import QueryIntentClassifier
from backend.engines.temporal_extraction import TemporalExtractionEngine
from backend.models.conversation import ConversationDetailResponse
from backend.models.entity import EntityResponse, normalize_entity_name
from backend.models.query import QueryIntent, StructuredQuery, TemporalScope
from backend.repositories.entity_repository import EntityRepository
from backend.services.embedding_service import EmbeddingService
from backend.services.gemini_service import GeminiService
from backend.utils.exceptions import ServiceUnavailableError

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "query_understanding.txt"

_PROPERTY_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bpython(?:\s+runtime)?(?:\s+version)?\b", re.IGNORECASE), "python_version"),
    (re.compile(r"\bjava(?:\s+runtime)?(?:\s+version)?\b", re.IGNORECASE), "java_version"),
    (re.compile(r"\bnode(?:\.?js)?(?:\s+runtime)?(?:\s+version)?\b", re.IGNORECASE), "nodejs_version"),
    (re.compile(r"\b(?:database|postgres(?:ql)?|mysql|sqlite|mongodb|db)(?:\s+version|\s+engine)?\b", re.IGNORECASE), "database_version"),
    (re.compile(r"\b(?:operating\s+system|os(?:\s+version|\s+release)?|ubuntu|linux)\b", re.IGNORECASE), "operating_system"),
    (re.compile(r"\b(?:framework|fastapi|django)(?:\s+version)?\b", re.IGNORECASE), "framework_version"),
    (re.compile(r"\b(?:cach(?:e|es|ing)(?:\s+backend)?|redis|memcached)\b", re.IGNORECASE), "cache_backend"),
    (re.compile(r"\b(?:queue(?:\s+backend)?|broker|kafka|rabbitmq)\b", re.IGNORECASE), "queue_backend"),
    (re.compile(r"\b(?:eviction(?:\s+policy)?)\b", re.IGNORECASE), "eviction_policy"),
    (re.compile(r"\b(?:on[\s-]?call(?:\s+rotation)?)\b", re.IGNORECASE), "oncall_rotation"),
    (re.compile(r"\b(?:skill|preferred\s+language)\b", re.IGNORECASE), "known_skill"),
    (re.compile(r"\b(?:preferred\s+editor|editor)\b", re.IGNORECASE), "preferred_editor"),
    (re.compile(r"\b(?:release\s+cadence|deploy\s+cadence)\b", re.IGNORECASE), "release_cadence"),
    (re.compile(r"\b(?:role|title|designation)\b", re.IGNORECASE), "employee_role"),
    (re.compile(r"\b(?:employer|company|works?\s+(?:at|for)|employment)\b", re.IGNORECASE), "employment_company"),
)

_CONTEXT_PHRASE_RULES: tuple[tuple[re.Pattern[str], str, str], ...] = (
    (re.compile(r"\b(?:in|on|for|about|under)\s+(?:the\s+)?prod(?:uction)?\b", re.IGNORECASE), "environment", "production"),
    (re.compile(r"\b(?:in|on|for|about|under)\s+(?:the\s+)?dev(?:elopment)?\b", re.IGNORECASE), "environment", "development"),
    (re.compile(r"\b(?:in|on|for|about|under)\s+(?:the\s+)?stag(?:ing)?\b", re.IGNORECASE), "environment", "staging"),
    (re.compile(r"\b(?:in|on|for|about|under)\s+(?:the\s+)?test(?:ing)?\b", re.IGNORECASE), "environment", "testing"),
    (re.compile(r"\b(?:in|on|for|about|under)\s+(?:the\s+)?qa\b", re.IGNORECASE), "environment", "qa"),
    (re.compile(r"\b(?:for|about)\s+data\s+engineering\b", re.IGNORECASE), "domain", "data_engineering"),
    (re.compile(r"\b(?:for|about)\s+android(?:\s+development)?\b", re.IGNORECASE), "domain", "android_development"),
    (re.compile(r"\bproject\s+([a-zA-Z0-9_-]+)\b", re.IGNORECASE), "project", "__GROUP1__"),
    (re.compile(r"\bregion\s+([a-zA-Z0-9_-]+)\b", re.IGNORECASE), "region", "__GROUP1__"),
)

_FOLLOWUP_TRIGGER_RE = re.compile(
    r"^\s*(?:what\s+about|how\s+about|and\s+(?:in|for|what|on)|what\s+was\s+it|what\s+did\s+it|where\s+did\s+(?:that|it|this)|why\s+did\s+(?:it|they)|which\s+(?:apps?|systems?|services?)\b.*?\b(?:it|this)\b)\b",
    re.IGNORECASE,
)

_CAP_ENTITY_CANDIDATE_RE = re.compile(
    r"\b(?:Server|Service|Application|Project|Postgres|Redis|Batch\s+Job|Database|Backend|Frontend|API)\s+[A-Z0-9][a-zA-Z0-9_-]*\b"
)
_UNKNOWN_PROPER_NOUN_RE = re.compile(
    r"\b(?:of|does|is|for|about)\s+([A-Z][a-zA-Z0-9_-]*(?:\s+[A-Z0-9][a-zA-Z0-9_-]*)+)\b"
)
_NON_ENTITY_PROPER_PHRASES = {
    "data engineering",
    "android development",
    "python version",
    "java version",
    "memorymesh",
}

_MONTH_PATTERN = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
_EXPLICIT_DATE_RE = re.compile(
    rf"(?:\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b\d{{4}}-\d{{2}}\b|\b{_MONTH_PATTERN}\s+\d{{1,2}}(?:,\s*|\s+)\d{{4}}\b|\b{_MONTH_PATTERN}\s+\d{{4}}\b)",
    re.IGNORECASE,
)
_RANGE_YEAR_RE = re.compile(r"\b(?:during|in|across|throughout)\s+(\d{4})\b", re.IGNORECASE)
_FUTURE_HINT_RE = re.compile(
    r"\b(?:when\s+will|will\s+(?:use|upgrade|migrate|switch|move|run|change)|going\s+to\s+(?:use|upgrade|migrate)|scheduled|planned|upcoming|future|next\s+(?:month|quarter|year))\b",
    re.IGNORECASE,
)
_BEFORE_UPGRADE_RE = re.compile(r"\b(?:before\s+the\s+(?:upgrade|migration|change)|previous(?:ly)?|used\s+to\s+use)\b", re.IGNORECASE)
_VERSION_LITERAL_RE = re.compile(r"\b(?:Python\s+)?(\d+(?:\.\d+)+)\b", re.IGNORECASE)


class QueryUnderstandingEngine:
    """Converts natural-language questions into canonical StructuredQuery plans."""

    def __init__(
        self,
        *,
        entity_repo: EntityRepository | None = None,
        property_engine: PropertyNormalizationEngine | None = None,
        context_engine: ContextExtractionEngine | None = None,
        temporal_engine: TemporalExtractionEngine | None = None,
        intent_classifier: QueryIntentClassifier | None = None,
        gemini_service: GeminiService | None = None,
        embedding_service: EmbeddingService | None = None,
    ) -> None:
        self._entity_repo = entity_repo
        self._prop_engine = property_engine or PropertyNormalizationEngine()
        self._ctx_engine = context_engine or ContextExtractionEngine()
        self._temp_engine = temporal_engine or TemporalExtractionEngine()
        self._classifier = intent_classifier or QueryIntentClassifier()
        self._gemini = gemini_service
        self._embeddings = embedding_service

    def _list_known_entities(self) -> list[EntityResponse]:
        if self._entity_repo is None:
            return []
        try:
            items, _ = self._entity_repo.list_entities(limit=200, offset=0)
            return items
        except Exception:
            return []

    def _match_entities_in_text(
        self, text: str, known: list[EntityResponse]
    ) -> tuple[list[str], list[str], list[str]]:
        """Match known Neo4j canonical entities/aliases plus unknown named-entity candidates."""
        norm_text = f" {normalize_entity_name(text)} "
        matched_names: list[str] = []
        matched_ids: list[str] = []
        ambiguous: list[str] = []

        # Collect (phrase, entity) sorted longest-first so "Server Demo" beats "Server".
        phrase_pairs: list[tuple[str, EntityResponse]] = []
        for ent in known:
            candidates = [ent.canonical_name] + list(ent.aliases or [])
            for alias in candidates:
                na = normalize_entity_name(alias)
                if na and len(na) >= 2:
                    phrase_pairs.append((na, ent))
        phrase_pairs.sort(key=lambda pair: len(pair[0]), reverse=True)

        consumed_spans: list[str] = []
        for phrase, ent in phrase_pairs:
            pattern = re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)", re.IGNORECASE)
            if pattern.search(norm_text):
                if any(phrase in prev and phrase != prev for prev in consumed_spans):
                    continue
                consumed_spans.append(phrase)
                if ent.entity_id not in matched_ids:
                    matched_ids.append(ent.entity_id)
                    matched_names.append(ent.canonical_name)

        # Also extract explicit named entity patterns like "Server Q" or proper noun entities like "Mars Base Alpha".
        for cand_match in _CAP_ENTITY_CANDIDATE_RE.finditer(text):
            raw_cand = " ".join(cand_match.group(0).split())
            norm_cand = normalize_entity_name(raw_cand)
            if not any(normalize_entity_name(m) == norm_cand for m in matched_names):
                matched_names.append(raw_cand)

        for prop_match in _UNKNOWN_PROPER_NOUN_RE.finditer(text):
            raw_cand = " ".join(prop_match.group(1).split())
            norm_cand = normalize_entity_name(raw_cand)
            if (
                norm_cand not in _NON_ENTITY_PROPER_PHRASES
                and not _EXPLICIT_DATE_RE.fullmatch(raw_cand)
                and not any(normalize_entity_name(m) == norm_cand or norm_cand in normalize_entity_name(m) for m in matched_names)
            ):
                matched_names.append(raw_cand)

        return matched_names, matched_ids, ambiguous

    def _extract_properties(self, text: str) -> list[str]:
        props: list[str] = []
        for pat, canonical in _PROPERTY_PATTERNS:
            if pat.search(text) and canonical not in props:
                props.append(canonical)
        for tok in re.findall(r"\b([a-z][a-z0-9]*(?:_[a-z0-9]+)+)\b", text):
            norm, _ = self._prop_engine.normalize(tok)
            candidate = norm or tok
            if candidate not in props:
                props.append(candidate)
        # Fallback: "What X does Entity use?" where X isn't generic like "version"
        if not props and re.search(r"\bversion\b", text, re.IGNORECASE):
            # Look for contextual clue if omitted, leave empty if unclear
            pass
        return props

    def _extract_context(
        self, text: str, context_override: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        raw: dict[str, Any] = {}
        for pat, key, val_template in _CONTEXT_PHRASE_RULES:
            m = pat.search(text)
            if m:
                raw[key] = m.group(1) if val_template == "__GROUP1__" else val_template
        if context_override:
            for k, v in context_override.items():
                if v is not None and str(v).strip():
                    raw[k] = v
        return self._ctx_engine.normalize_context(raw)

    def _extract_temporal_scope(
        self,
        text: str,
        *,
        as_of_override: str | None = None,
        reference_dt: datetime,
    ) -> TemporalScope:
        if as_of_override and as_of_override.strip():
            resolved_val, precision = self._temp_engine.parse_expression(
                as_of_override.strip(), reference_dt=reference_dt
            )
            return TemporalScope(
                type="historical_point",
                as_of=resolved_val or as_of_override.strip(),
                temporal_expression=as_of_override.strip(),
                temporal_precision=precision.value if precision.value != "none" else "day",
            )

        # Relative day queries ("today", "yesterday", "last week")
        for rel_word in ("yesterday", "last week", "today"):
            if re.search(rf"\b{re.escape(rel_word)}\b", text, re.IGNORECASE):
                resolved_val, precision = self._temp_engine.parse_expression(
                    rel_word, reference_dt=reference_dt
                )
                return TemporalScope(
                    type="current" if rel_word == "today" else "historical_point",
                    as_of=resolved_val,
                    temporal_expression=rel_word,
                    temporal_precision=precision.value,
                )

        # Explicit calendar date or Month+Year ("June 1, 2026" or "February 2026")
        date_match = _EXPLICIT_DATE_RE.search(text)
        if date_match:
            expr = date_match.group(0)
            resolved_val, precision = self._temp_engine.parse_expression(
                expr, reference_dt=reference_dt
            )
            return TemporalScope(
                type="historical_point",
                as_of=resolved_val,
                temporal_expression=expr,
                temporal_precision=precision.value,
            )

        # Year range queries ("during 2026", "changes in 2026")
        range_match = _RANGE_YEAR_RE.search(text)
        if range_match:
            year = int(range_match.group(1))
            return TemporalScope(
                type="temporal_range",
                range_start=f"{year:04d}-01-01",
                range_end=f"{year + 1:04d}-01-01",
                temporal_expression=range_match.group(0),
                temporal_precision="year",
            )

        if _FUTURE_HINT_RE.search(text):
            return TemporalScope(type="future", temporal_precision="none")

        if _BEFORE_UPGRADE_RE.search(text):
            return TemporalScope(
                type="history",
                temporal_expression="before upgrade",
                temporal_precision="none",
            )

        return TemporalScope(type="current", temporal_precision="none")

    def _try_gemini_refine(
        self,
        question: str,
        conversation: ConversationDetailResponse | None,
    ) -> dict[str, Any] | None:
        if self._gemini is None or not self._gemini.is_configured or not _PROMPT_PATH.exists():
            return None
        try:
            sys_prompt = _PROMPT_PATH.read_text(encoding="utf-8")
            conv_summary = {}
            if conversation:
                conv_summary = {
                    "active_entities": conversation.active_entities,
                    "active_properties": conversation.active_properties,
                    "active_context": conversation.active_context,
                    "recent_turns": [
                        {"role": m.role, "content": m.content[:250]}
                        for m in conversation.messages[-4:]
                    ],
                }
            safe_q = question.replace("<", "\\u003c").replace(">", "\\u003e")
            user_msg = (
                f"<USER_QUESTION_DATA>\n{safe_q}\n</USER_QUESTION_DATA>\n"
                f"<CONVERSATION_CONTEXT>\n{json.dumps(conv_summary)}\n</CONVERSATION_CONTEXT>"
            )
            raw = self._gemini.extract_structured_json(
                system_instruction=sys_prompt,
                user_content=user_msg,
                max_retries=1,
            )
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE | re.DOTALL)
            parsed = json.loads(cleaned)
            return parsed if isinstance(parsed, dict) else None
        except (ServiceUnavailableError, Exception):
            return None

    def parse(
        self,
        question: str,
        *,
        conversation: ConversationDetailResponse | None = None,
        as_of_date: str | None = None,
        context_override: dict[str, Any] | None = None,
        reference_now: str | None = None,
        allow_gemini_fallback: bool = True,
    ) -> StructuredQuery:
        """Parse natural-language question deterministically (+ Gemini fallback if ambiguous)."""
        cleaned_q = " ".join((question or "").strip().split())
        ref_dt = self._temp_engine.resolve_reference_now(effective_date=reference_now)

        known_entities = self._list_known_entities()
        entities, entity_ids, ambiguous = self._match_entities_in_text(cleaned_q, known_entities)
        properties = self._extract_properties(cleaned_q)
        context = self._extract_context(cleaned_q, context_override=context_override)
        temporal = self._extract_temporal_scope(
            cleaned_q, as_of_override=as_of_date, reference_dt=ref_dt
        )
        value_hints = [m.group(1) for m in _VERSION_LITERAL_RE.finditer(cleaned_q)]

        parsed_from_conv = False
        followup_is_context_shift = False
        if conversation is not None:
            is_followup = bool(_FOLLOWUP_TRIGGER_RE.search(cleaned_q)) or (
                not entities and bool(conversation.active_entities) and (bool(context) or bool(re.search(r"\b(?:it|that|this|before|previous|upgrade|sources?|why|dependencies?|affected)\b", cleaned_q, re.IGNORECASE)))
            )
            if is_followup:
                if not entities and conversation.active_entities:
                    entities = list(conversation.active_entities)
                    parsed_from_conv = True
                    # Re-resolve entity IDs for inherited canonical names
                    for e_name in entities:
                        norm_e = normalize_entity_name(e_name)
                        for k in known_entities:
                            if k.normalized_name == norm_e and k.entity_id not in entity_ids:
                                entity_ids.append(k.entity_id)
                if not properties and conversation.active_properties:
                    properties = list(conversation.active_properties)
                    parsed_from_conv = True
                if context and conversation.active_context:
                    # Context override (e.g., "What about development?") shifts active environment cleanly
                    merged = dict(conversation.active_context)
                    merged.update(context)
                    context = self._ctx_engine.normalize_context(merged)
                    followup_is_context_shift = True
                elif not context and conversation.active_context and temporal.type == "historical_point":
                    # Preserve prior active context only for explicit point-in-time queries,
                    # whereas "before the upgrade" (history) inspects full entity progression.
                    context = dict(conversation.active_context)
                    temporal.resolved_from_conversation = True
                    parsed_from_conv = True

        intent = self._classifier.classify(
            cleaned_q,
            entities=entities,
            properties=properties,
            context=context,
            temporal_type=temporal.type,
            temporal_as_of=temporal.as_of,
            followup_is_context_shift=followup_is_context_shift,
        )

        used_gemini = False
        if (
            allow_gemini_fallback
            and not entities
            and not properties
            and intent in {QueryIntent.GENERAL_MEMORY_SEARCH, QueryIntent.UNKNOWN_INTENT}
            and len(cleaned_q.split()) >= 4
            and not re.match(r"^\s*ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions", cleaned_q, re.IGNORECASE)
        ):
            gem = self._try_gemini_refine(cleaned_q, conversation)
            if gem is not None:
                used_gemini = True
                raw_ents = [str(x).strip() for x in (gem.get("entities") or []) if str(x).strip()]
                for re_name in raw_ents:
                    e_names, e_ids, _ = self._match_entities_in_text(re_name, known_entities)
                    for nm in e_names:
                        if nm not in entities:
                            entities.append(nm)
                    for eid in e_ids:
                        if eid not in entity_ids:
                            entity_ids.append(eid)
                    if not e_names and re_name not in entities:
                        entities.append(re_name)
                for rp in gem.get("properties") or []:
                    norm_p, _ = self._prop_engine.normalize(str(rp))
                    if norm_p and norm_p not in properties:
                        properties.append(norm_p)
                if not context and isinstance(gem.get("context"), dict):
                    context = self._ctx_engine.normalize_context(gem["context"])
                raw_intent = str(gem.get("query_intent") or "").lower()
                if raw_intent in {i.value for i in QueryIntent}:
                    intent = QueryIntent(raw_intent)

        include_historical = intent in {
            QueryIntent.HISTORICAL_FACT,
            QueryIntent.TEMPORAL_RANGE,
            QueryIntent.MEMORY_HISTORY,
            QueryIntent.DECISION_EXPLANATION,
            QueryIntent.COMPARISON,
            QueryIntent.ENTITY_SUMMARY,
        } or temporal.type in {"historical_point", "temporal_range", "history"}

        include_disputed = intent in {
            QueryIntent.CURRENT_FACT,
            QueryIntent.CONTEXT_SPECIFIC,
            QueryIntent.CONFLICT_INSPECTION,
            QueryIntent.CONFIDENCE_EXPLANATION,
            QueryIntent.DECISION_EXPLANATION,
            QueryIntent.ENTITY_SUMMARY,
            QueryIntent.GENERAL_MEMORY_SEARCH,
        }

        include_decisions = intent in {
            QueryIntent.DECISION_EXPLANATION,
            QueryIntent.CONFLICT_INSPECTION,
            QueryIntent.CONFIDENCE_EXPLANATION,
            QueryIntent.MEMORY_HISTORY,
        }

        include_scheduled = temporal.type == "future" or intent in {
            QueryIntent.CURRENT_FACT,
            QueryIntent.MEMORY_HISTORY,
            QueryIntent.ENTITY_SUMMARY,
        }

        missing_fields: list[str] = []
        if not entities and intent not in {QueryIntent.GENERAL_MEMORY_SEARCH, QueryIntent.UNKNOWN_INTENT}:
            missing_fields.append("entity")

        requires_clarification = False
        clarification_reason: str | None = None
        if not entities and not properties and not context and len(cleaned_q.split()) <= 5:
            requires_clarification = True
            clarification_reason = (
                "Question is underspecified: specify the system, entity, or attribute you want to query."
            )

        return StructuredQuery(
            original_question=cleaned_q,
            query_intent=intent,
            entities=entities,
            resolved_entity_ids=entity_ids,
            ambiguous_entities=ambiguous,
            properties=properties,
            value_hints=value_hints,
            context=context,
            temporal_scope=temporal,
            include_historical=include_historical,
            include_disputed=include_disputed,
            include_scheduled=include_scheduled,
            include_decisions=include_decisions,
            include_sources=True,
            requires_clarification=requires_clarification,
            clarification_reason=clarification_reason,
            missing_fields=missing_fields,
            used_gemini_parser=used_gemini,
            parsed_from_conversation=parsed_from_conv,
        )
