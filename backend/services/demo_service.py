"""Phase 6 Live Demo Lab service managing strictly isolated per-session namespaces."""

from __future__ import annotations

import json
from pathlib import Path
import re
import tempfile
import threading
from typing import Any
from uuid import uuid4

from backend.config import Settings
from backend.database.chroma_db import ChromaDatabase
from backend.engines.confidence import ConfidenceScoringEngine
from backend.engines.conflict_aware_retrieval import ConflictAwareRetrievalFilter
from backend.engines.context_extraction import ContextExtractionEngine
from backend.engines.context_reasoning import ContextReasoningEngine
from backend.engines.context_retrieval import ContextRetrievalFilter
from backend.engines.entity_resolution import EntityResolutionEngine
from backend.engines.extraction import ExtractionEngine
from backend.engines.graph_retrieval import GraphRetrievalEngine
from backend.engines.hybrid_retrieval import HybridRetrievalEngine
from backend.engines.memory_ranking import MemoryRankingEngine, RankingWeights
from backend.engines.property_normalization import PropertyNormalizationEngine
from backend.engines.provenance_reasoning import ProvenanceReasoningEngine
from backend.engines.query_understanding import QueryUnderstandingEngine
from backend.engines.semantic_matching import SemanticMatchingEngine
from backend.engines.temporal_extraction import TemporalExtractionEngine
from backend.engines.temporal_retrieval import TemporalRetrievalFilter
from backend.models.analysis import (
    AnalyzeMemoryRequest,
    ConfirmAnalysisRequest,
    ConfirmedFactInput,
)
from backend.models.demo import (
    DemoAnalyzeRequest,
    DemoAnalyzeResponse,
    DemoAskRequest,
    DemoAskResponse,
    DemoConfirmRequest,
    DemoConfirmResponse,
    DemoSessionResponse,
    DemoStepExecution,
    DemoStepSpec,
)
from backend.models.query import QueryRequest
from backend.models.relationship import TimelineResponse
from backend.models.source import SourceCreateRequest
from backend.services.answer_generation_service import AnswerGenerationService
from backend.services.citation_validation_service import CitationValidationService
from backend.services.context_assembly_service import ContextAssemblyService
from backend.services.conversation_service import ConversationService
from backend.services.decision_audit_service import DecisionAuditService
from backend.services.embedding_service import EmbeddingService
from backend.services.entity_service import EntityService
from backend.services.gemini_service import GeminiService
from backend.services.graph_service import GraphService
from backend.services.memory_analysis_service import MemoryAnalysisService
from backend.services.memory_service import MemoryService
from backend.services.policy_service import PolicyService
from backend.services.reasoning_service import ReasoningService
from backend.services.resolution_service import ResolutionService
from backend.services.retrieval_service import RetrievalService
from backend.services.retrieval_trace_service import RetrievalTraceService
from backend.services.semantic_search_service import SemanticSearchService
from backend.services.source_service import SourceService
from backend.services.vector_index_service import VectorIndexService
from backend.tests.in_memory_store import (
    FakeAuditService,
    FakeConflictRepository,
    FakeDecisionRepository,
    FakeEntityRepository,
    FakeGraphRepository,
    FakeMemoryRepository,
    FakeSourceRepository,
    InMemoryGraphState,
)
from backend.utils.exceptions import NotFoundError, ServiceUnavailableError, ValidationDomainError
from backend.utils.status_helpers import utc_now_iso

_GUIDED_STEPS: tuple[DemoStepSpec, ...] = (
    DemoStepSpec(
        step_number=1,
        title="Step 1 — Add Initial Memory",
        step_type="ingest",
        statement_or_question="Server Demo uses Python 3.10 in production.",
        recommended_source_id="DEMO-SRC-DEPLOY",
        recommended_source_label="CI/CD Deployment Pipeline (Deployment log, Verified)",
        context={"environment": "production"},
        effective_date="2026-01-01",
        expected_label="ADD",
        explanation="Establishes the initial baseline production runtime with verified deployment provenance.",
    ),
    DemoStepSpec(
        step_number=2,
        title="Step 2 — Introduce Duplicate Information",
        step_type="ingest",
        statement_or_question="Server Demo runs version 3.10 of Python in the production environment.",
        recommended_source_id="DEMO-SRC-CMDB",
        recommended_source_label="Official CMDB (Official database, Verified)",
        context={"environment": "production"},
        effective_date=None,
        expected_label="MERGE",
        explanation="Demonstrates canonical property normalization, semantic duplicate detection, and evidence reinforcement without creating duplicate nodes.",
    ),
    DemoStepSpec(
        step_number=3,
        title="Step 3 — Introduce Temporal Update",
        step_type="ingest",
        statement_or_question="Server Demo migrated from Python 3.10 to Python 3.12 on June 1, 2026.",
        recommended_source_id="DEMO-SRC-DEPLOY",
        recommended_source_label="CI/CD Deployment Pipeline (Deployment log, Verified)",
        context={"environment": "production"},
        effective_date="2026-06-01",
        expected_label="UPDATE",
        explanation="Records an explicit verified upgrade: closes Python 3.10 as historical [valid_until=2026-06-01] and links SUPERSEDES -> Python 3.12.",
    ),
    DemoStepSpec(
        step_number=4,
        title="Step 4 — Introduce Contradictory Information",
        step_type="ingest",
        statement_or_question="Server Demo currently uses Python 3.11 in production.",
        recommended_source_id="DEMO-SRC-MONITOR",
        recommended_source_label="Monitoring Telemetry API (Verified API, Verified)",
        context={"environment": "production"},
        effective_date=None,
        expected_label="DISPUTE",
        explanation="Evaluates a conflicting production runtime report from telemetry against CI/CD & CMDB evidence, registering an unresolved Conflict via real Phase 4 policy scoring.",
    ),
    DemoStepSpec(
        step_number=5,
        title="Step 5 — Introduce Context Difference",
        step_type="ingest",
        statement_or_question="Server Demo uses Python 3.11 in development.",
        recommended_source_id="DEMO-SRC-DEPLOY",
        recommended_source_label="CI/CD Deployment Pipeline (Deployment log, Verified)",
        context={"environment": "development"},
        effective_date=None,
        expected_label="COEXIST",
        explanation="Separates development context cleanly from production so both valid facts coexist side by side.",
    ),
    DemoStepSpec(
        step_number=6,
        title="Step 6 — Ask Current Question",
        step_type="query",
        statement_or_question="Which Python version does Server Demo currently use in production?",
        context={"environment": "production"},
        expected_label="Python 3.12",
        explanation="Hybrid retrieval prioritizes current production evidence (3.12), excludes superseded 3.10, and discloses any registered conflict.",
    ),
    DemoStepSpec(
        step_number=7,
        title="Step 7 — Ask Historical Question",
        step_type="query",
        statement_or_question="Which Python version did Server Demo use in February 2026?",
        context={"environment": "production"},
        expected_label="Python 3.10",
        explanation="Reconstructs point-in-time historical truth using [valid_from, valid_until) validity bounds as of 2026-02.",
    ),
    DemoStepSpec(
        step_number=8,
        title="Step 8 — Ask Context-Specific Question",
        step_type="query",
        statement_or_question="Which Python version does Server Demo use in development?",
        context={"environment": "development"},
        expected_label="Python 3.11",
        explanation="Filters strictly to development scope so production Python 3.12 does not contaminate the development answer.",
    ),
)

_STATEMENT_BLOCK_RE = re.compile(
    r"<USER_STATEMENT_DATA>\s*(.*?)\s*</USER_STATEMENT_DATA>",
    re.DOTALL | re.IGNORECASE,
)


class _DemoGeminiProxy:
    """Routes extraction/QA to live Gemini when configured, or falls back gracefully inside demo sessions."""

    def __init__(self, live_gemini: GeminiService | None) -> None:
        self._live = live_gemini
        self.last_used_gemini = False

    @property
    def is_configured(self) -> bool:
        return True

    def _rule_extract(self, user_content: str) -> str:
        raw_text = user_content or ""
        if "<USER_STATEMENT_DATA>" in raw_text:
            raw_block = raw_text.rsplit("<USER_STATEMENT_DATA>", 1)[-1]
            raw_block = raw_block.split("</USER_STATEMENT_DATA>", 1)[0]
        else:
            matches = _STATEMENT_BLOCK_RE.findall(raw_text)
            raw_block = matches[-1] if matches else raw_text
        raw_block = raw_block.replace("\\u003c", "<").replace("\\u003e", ">").strip()
        statement = raw_block
        if raw_block.startswith("{"):
            try:
                parsed_block = json.loads(raw_block)
                if isinstance(parsed_block, dict) and parsed_block.get("statement_data_only"):
                    statement = str(parsed_block["statement_data_only"]).strip()
            except Exception:
                pass

        # Simple deterministic extraction preserving ambiguity and temporal/context phrases
        entity_match = re.search(
            r"\b((?:Server|Service|Application|Project|Postgres|Redis|Database)\s+[A-Z0-9][a-zA-Z0-9_-]*)\b",
            statement,
        )
        entity = entity_match.group(1) if entity_match else None
        entity_type = "infrastructure" if entity and entity.lower().startswith("server") else "concept"

        prop = "note"
        val = statement
        prev_val = None
        if re.search(r"\bpython\b", statement, re.IGNORECASE):
            prop = "python_version"
            migrated = re.search(
                r"\bmigrat(?:ed|e)\s+from\s+(?:Python\s+)?(\d+(?:\.\d+)+)\s+to\s+(?:Python\s+)?(\d+(?:\.\d+)+)\b",
                statement,
                re.IGNORECASE,
            )
            if migrated:
                prev_val = migrated.group(1)
                val = migrated.group(2)
            else:
                ver = re.search(r"(?:version\s+|Python\s+)(\d+(?:\.\d+)+)", statement, re.IGNORECASE)
                if ver:
                    val = ver.group(1)
        elif re.search(r"\bpostgres(?:ql)?|mysql|sqlite|mongodb\b", statement, re.IGNORECASE):
            prop = "database_version"
            db_m = re.search(r"\b((?:PostgreSQL|Postgres|MySQL|SQLite|MongoDB)\s*\d+(?:\.\d+)?)\b", statement, re.IGNORECASE)
            if db_m:
                val = db_m.group(1)
        elif re.search(r"\bdepends\s+on\b", statement, re.IGNORECASE):
            prop = "dependency_note"
        else:
            # General multi-domain syntactic fallback for unseen entities & attributes
            svo_m = re.match(
                r"^(?P<subj>(?:(?:Dr|Mr|Ms|Prof)\.\s+)?[A-Z][A-Za-z0-9_.\- ]{1,60}?)\s+"
                r"(?:currently\s+|still\s+|typically\s+)?(?:uses|runs|has|holds|sets|charges|maintains|requires|supports|operates|is)\s+"
                r"(?P<rest>.+?)[.!?]?$",
                statement,
            )
            if svo_m:
                if not entity:
                    entity = svo_m.group("subj").strip()
                rest = svo_m.group("rest").strip()
                # Strip trailing environment/date qualifier from value span
                rest_clean = re.sub(
                    r"\s+(?:in|at|on|since|from)\s+(?:the\s+)?(?:prod(?:uction)?|dev(?:elopment)?|stag(?:ing)?|warehouse|clinic|office|[A-Z][a-z]+\s+\d{1,2},\s*\d{4}|\d{4}-\d{2}-\d{2})\s*$",
                    "",
                    rest,
                    flags=re.IGNORECASE,
                ).strip()
                snake_m = re.match(
                    r"^(?P<p>[a-z][a-z0-9]*(?:_[a-z0-9]+)+)\s+(?:of\s+|is\s+|as\s+)?(?P<v>.+)$",
                    rest_clean,
                )
                attr_m = re.match(
                    r"^(?P<p>specialization|department|budget|status|version|owner|lead|manager|deadline|location|region|tier|fee|port|protocol|role|title|framework|runtime|database|temperature)\s+(?:of\s+|is\s+|as\s+)?(?P<v>.+)$",
                    rest_clean,
                    re.IGNORECASE,
                )
                if snake_m:
                    prop = snake_m.group("p").lower()
                    val = snake_m.group("v").strip()
                elif attr_m:
                    prop = attr_m.group("p").lower()
                    val = attr_m.group("v").strip()
                else:
                    val = rest_clean

        if not entity:
            entity = "Demo System"

        ctx: dict[str, str] = {}
        if re.search(r"\bprod(?:uction)?\b", statement, re.IGNORECASE):
            ctx["environment"] = "production"
        elif re.search(r"\bdev(?:elopment)?\b", statement, re.IGNORECASE):
            ctx["environment"] = "development"
        elif re.search(r"\bstag(?:ing)?\b", statement, re.IGNORECASE):
            ctx["environment"] = "staging"

        date_m = re.search(
            r"\b(?:on|since|from)\s+([A-Z][a-z]+\s+\d{1,2},\s*\d{4}|\d{4}-\d{2}-\d{2})\b",
            statement,
        )
        temp_expr = date_m.group(1) if date_m else None
        event_type = "migration" if prev_val else None

        assertion = "affirmed"
        if re.search(r"\b(?:might|maybe|i\s+think|probably)\b", statement, re.IGNORECASE):
            assertion = "uncertain"
        elif re.search(r"\b(?:does\s+not|doesn't|never|no\s+longer)\b", statement, re.IGNORECASE):
            assertion = "negated"

        payload = {
            "facts": [
                {
                    "entity": entity,
                    "entity_type": entity_type,
                    "property": prop,
                    "raw_property": prop,
                    "value": val,
                    "raw_value": val,
                    "data_type": "string",
                    "previous_value": prev_val,
                    "context": ctx,
                    "event_type": event_type,
                    "temporal_expression": temp_expr,
                    "temporal_precision": "day" if temp_expr else "none",
                    "assertion_type": assertion,
                    "raw_text": statement,
                    "evidence_text": statement,
                }
            ],
            "relationships": [],
            "warnings": [],
        }
        return json.dumps(payload)

    def extract_structured_json(
        self,
        *,
        system_instruction: str,
        user_content: str,
        max_retries: int = 1,
    ) -> str:
        is_extraction = "USER_STATEMENT_DATA" in user_content
        if self._live is not None and self._live.is_configured:
            try:
                out = self._live.extract_structured_json(
                    system_instruction=system_instruction,
                    user_content=user_content,
                    max_retries=max_retries,
                )
                self.last_used_gemini = True
                return out
            except (ServiceUnavailableError, ValidationDomainError, Exception):
                self.last_used_gemini = False
                if not is_extraction:
                    raise ServiceUnavailableError("Gemini unavailable; falling back deterministically.")
                return self._rule_extract(user_content)

        self.last_used_gemini = False
        if not is_extraction:
            raise ServiceUnavailableError("Gemini not configured; using deterministic fallback.")
        return self._rule_extract(user_content)


class _IsolatedDemoNamespace:
    """Self-contained Neo4j-free + isolated ChromaDB runtime for one hackathon demo session."""

    def __init__(
        self,
        *,
        session_id: str,
        label: str,
        settings: Settings,
        embedding_service: EmbeddingService,
        live_gemini: GeminiService | None,
    ) -> None:
        self.session_id = session_id
        self.label = label
        self.created_at = utc_now_iso()
        self.updated_at = self.created_at
        self._settings = settings
        self._embeddings = embedding_service
        self._live_gemini = live_gemini
        self._temp_dir = tempfile.TemporaryDirectory(
            prefix=f"memorymesh_demo_{session_id.lower()}_",
            ignore_cleanup_errors=True,
        )
        self.step_history: list[DemoStepExecution] = []
        self._build_stack()

    def _build_stack(self) -> None:
        self.state = InMemoryGraphState()
        self.chroma = ChromaDatabase(persist_directory=Path(self._temp_dir.name))
        self.chroma.initialize()

        self.entity_repo = FakeEntityRepository(self.state)
        self.source_repo = FakeSourceRepository(self.state)
        self.memory_repo = FakeMemoryRepository(self.state)
        self.conflict_repo = FakeConflictRepository(self.state)
        self.decision_repo = FakeDecisionRepository(self.state)
        self.graph_repo = FakeGraphRepository(self.state, self.memory_repo)

        self.audit_service = FakeAuditService(self.state)
        self.decision_audit = DecisionAuditService(audit_service=self.audit_service, neo4j_db=None)
        self.policy_service = PolicyService(self._settings)
        self.vector_service = VectorIndexService(self.chroma, embedding_service=self._embeddings)
        self.prop_engine = PropertyNormalizationEngine()
        self.ctx_engine = ContextExtractionEngine()
        self.temp_engine = TemporalExtractionEngine(default_timezone=self._settings.app_timezone)

        self.entity_service = EntityService(self.entity_repo, audit_service=self.audit_service)
        self.source_service = SourceService(self.source_repo, memory_repo=self.memory_repo)
        self.memory_service = MemoryService(
            memory_repo=self.memory_repo,
            entity_service=self.entity_service,
            source_service=self.source_service,
            audit_service=self.audit_service,
            vector_service=self.vector_service,
            property_engine=self.prop_engine,
        )
        self.graph_service = GraphService(
            graph_repo=self.graph_repo,
            conflict_repo=self.conflict_repo,
            memory_repo=self.memory_repo,
            entity_repo=self.entity_repo,
            audit_service=self.audit_service,
            vector_service=self.vector_service,
        )
        self.gemini_proxy = _DemoGeminiProxy(self._live_gemini)

        self.extraction_engine = ExtractionEngine(
            gemini_service=self.gemini_proxy,  # type: ignore[arg-type]
            property_engine=self.prop_engine,
            context_engine=self.ctx_engine,
            temporal_engine=self.temp_engine,
            max_input_chars=self._settings.max_extraction_input_chars,
            max_facts=self._settings.max_extracted_facts,
        )
        self.entity_resolver = EntityResolutionEngine(
            entity_repo=self.entity_repo,
            embedding_service=self._embeddings,
        )
        self.semantic_search = SemanticSearchService(
            chroma_db=self.chroma,
            memory_repo=self.memory_repo,
            embedding_service=self._embeddings,
            matching_engine=SemanticMatchingEngine(
                property_engine=self.prop_engine,
                context_engine=self.ctx_engine,
            ),
            property_engine=self.prop_engine,
            context_engine=self.ctx_engine,
        )
        self.reasoning_service = ReasoningService(
            policy_service=self.policy_service,
            memory_repo=self.memory_repo,
            entity_repo=self.entity_repo,
            source_repo=self.source_repo,
            conflict_repo=self.conflict_repo,
            decision_repo=self.decision_repo,
            entity_resolver=self.entity_resolver,
            semantic_search_service=self.semantic_search,
            property_engine=self.prop_engine,
            decision_audit_service=self.decision_audit,
        )
        self.resolution_service = ResolutionService(
            memory_service=self.memory_service,
            entity_service=self.entity_service,
            source_service=self.source_service,
            graph_service=self.graph_service,
            memory_repo=self.memory_repo,
            conflict_repo=self.conflict_repo,
            decision_repo=self.decision_repo,
            reasoning_service=self.reasoning_service,
            vector_service=self.vector_service,
            audit_service=self.audit_service,
            decision_audit_service=self.decision_audit,
        )
        self.graph_service.set_reasoning_service(self.reasoning_service)
        self.analysis_service = MemoryAnalysisService(
            extraction_engine=self.extraction_engine,
            entity_resolution_engine=self.entity_resolver,
            semantic_search_service=self.semantic_search,
            memory_service=self.memory_service,
            entity_service=self.entity_service,
            source_service=self.source_service,
            vector_index_service=self.vector_service,
            memory_repo=self.memory_repo,
            reasoning_service=self.reasoning_service,
            resolution_service=self.resolution_service,
        )

        # Phase 5 retrieval + grounded QA stack inside isolated demo namespace
        ctx_reasoning = ContextReasoningEngine()
        policy_cfg = self.policy_service.get_policy()
        self.trace_service = RetrievalTraceService()
        qu = QueryUnderstandingEngine(
            entity_repo=self.entity_repo,
            property_engine=self.prop_engine,
            context_engine=self.ctx_engine,
            temporal_engine=self.temp_engine,
            gemini_service=None,
            embedding_service=self._embeddings,
        )
        gret = GraphRetrievalEngine(
            memory_repo=self.memory_repo,
            entity_repo=self.entity_repo,
            source_repo=self.source_repo,
            conflict_repo=self.conflict_repo,
            decision_repo=self.decision_repo,
            property_engine=self.prop_engine,
            max_depth=3,
        )
        hret = HybridRetrievalEngine(
            graph_retrieval=gret,
            chroma_db=self.chroma,
            memory_repo=self.memory_repo,
            source_repo=self.source_repo,
            embedding_service=self._embeddings,
            property_engine=self.prop_engine,
            context_engine=self.ctx_engine,
        )
        ranking = MemoryRankingEngine(
            weights=RankingWeights(),
            property_engine=self.prop_engine,
            context_reasoning=ctx_reasoning,
            provenance_engine=ProvenanceReasoningEngine(policy_cfg),
            confidence_engine=ConfidenceScoringEngine(
                policy_config=policy_cfg,
                context_reasoning=ctx_reasoning,
            ),
        )
        self.retrieval_service = RetrievalService(
            query_understanding=qu,
            hybrid_retrieval=hret,
            graph_retrieval=gret,
            temporal_filter=TemporalRetrievalFilter(self.temp_engine),
            context_filter=ContextRetrievalFilter(ctx_reasoning),
            conflict_filter=ConflictAwareRetrievalFilter(
                property_engine=self.prop_engine,
                context_reasoning=ctx_reasoning,
            ),
            ranking_engine=ranking,
            context_assembler=ContextAssemblyService(max_context_memories=10),
            trace_service=self.trace_service,
            policy_service=self.policy_service,
            memory_repo=self.memory_repo,
            source_repo=self.source_repo,
            conflict_repo=self.conflict_repo,
            decision_repo=self.decision_repo,
            reasoning_service=self.reasoning_service,
            property_engine=self.prop_engine,
        )
        self.answer_service = AnswerGenerationService(
            gemini_service=self._live_gemini,
            citation_validator=CitationValidationService(),
            trace_service=self.trace_service,
            answer_generation_enabled=bool(self._live_gemini and self._live_gemini.is_configured),
            allow_general_knowledge_fallback=False,
        )
        self.conversation_service = ConversationService(max_messages_per_conversation=12)

        self._seed_demo_sources()

    def _seed_demo_sources(self) -> None:
        self.source_service.create_source(
            SourceCreateRequest(
                source_id="DEMO-SRC-DEPLOY",
                source_name="CI/CD Deployment Pipeline",
                source_type="Deployment log",
                reliability_score=0.95,
                verified=True,
                description="Verified synthetic deployment pipeline source for isolated demo steps.",
            )
        )
        self.source_service.create_source(
            SourceCreateRequest(
                source_id="DEMO-SRC-CMDB",
                source_name="Official CMDB",
                source_type="Official database",
                reliability_score=0.95,
                verified=True,
                description="Verified synthetic CMDB source for duplicate/MERGE demonstration.",
            )
        )
        self.source_service.create_source(
            SourceCreateRequest(
                source_id="DEMO-SRC-MONITOR",
                source_name="Monitoring Telemetry API",
                source_type="Verified API",
                reliability_score=0.90,
                verified=True,
                description="Verified telemetry endpoint reporting conflicting runtime metrics to demonstrate DISPUTE handling.",
            )
        )
        self.source_service.create_source(
            SourceCreateRequest(
                source_id="DEMO-SRC-UNVERIFIED",
                source_name="Unverified Slack Chat",
                source_type="Unverified source",
                reliability_score=0.35,
                verified=False,
                description="Explicitly unverified synthetic source available in Custom Sandbox to demonstrate low-authority REJECT decisions.",
            )
        )

    def reset(self) -> None:
        self.chroma.close()
        self._temp_dir.cleanup()
        self._temp_dir = tempfile.TemporaryDirectory(
            prefix=f"memorymesh_demo_{self.session_id.lower()}_",
            ignore_cleanup_errors=True,
        )
        self._build_stack()
        self.updated_at = utc_now_iso()
        self.step_history.append(
            DemoStepExecution(
                action_id=f"ACT-{uuid4().hex[:8].upper()}",
                action_kind="reset",
                input_text="Reset isolated demo namespace",
                actual_outcome="Session cleared to 0 factual memories and 3 synthetic demo sources.",
                timestamp=self.updated_at,
            )
        )

    def close(self) -> None:
        try:
            self.chroma.close()
        except Exception:
            pass
        try:
            self._temp_dir.cleanup()
        except Exception:
            pass

    def snapshot(self) -> DemoSessionResponse:
        sources = self.source_repo.list_sources()
        entities, _ = self.entity_repo.list_entities(limit=50, offset=0)
        memories, _ = self.memory_repo.list_memories(limit=100, offset=0)
        conflicts = self.graph_service.list_conflicts(limit=50, offset=0).items
        decisions = self.reasoning_service.list_decisions(limit=50).items
        graph = self.graph_service.get_graph(entity_id=None)
        counts = self.graph_repo.get_dashboard_counts()

        timeline: TimelineResponse | None = None
        if entities:
            target_ent = next(
                (e for e in entities if "server demo" in e.canonical_name.lower()),
                entities[0],
            )
            timeline = self.graph_service.get_entity_timeline(target_ent.entity_id)

        return DemoSessionResponse(
            session_id=self.session_id,
            label=self.label,
            isolated_namespace=True,
            primary_db_untouched=True,
            created_at=self.created_at,
            updated_at=self.updated_at,
            guided_steps=list(_GUIDED_STEPS),
            step_history=list(self.step_history),
            counts=counts,
            sources=sources,
            entities=entities,
            memories=memories,
            conflicts=conflicts,
            decisions=decisions,
            graph=graph,
            timeline=timeline,
        )


class DemoService:
    """Manages isolated Live Demo Lab namespaces strictly separated from Neo4j and ChromaDB."""

    def __init__(
        self,
        *,
        settings: Settings,
        embedding_service: EmbeddingService,
        gemini_service: GeminiService | None = None,
    ) -> None:
        self._settings = settings
        self._embeddings = embedding_service
        self._gemini = gemini_service
        self._lock = threading.Lock()
        self._sessions: dict[str, _IsolatedDemoNamespace] = {}

    def create_session(self, label: str | None = None) -> DemoSessionResponse:
        if not self._embeddings.is_loaded:
            self._embeddings.initialize()
        sid = f"DEMO-{uuid4().hex[:10].upper()}"
        ns = _IsolatedDemoNamespace(
            session_id=sid,
            label=(label or "MemoryMesh Interactive Hackathon Demo").strip(),
            settings=self._settings,
            embedding_service=self._embeddings,
            live_gemini=self._gemini,
        )
        with self._lock:
            self._sessions[sid] = ns
        return ns.snapshot()

    def _get_ns(self, session_id: str) -> _IsolatedDemoNamespace:
        with self._lock:
            ns = self._sessions.get(session_id)
        if ns is None:
            raise NotFoundError(f"Demo session '{session_id}' not found.")
        return ns

    def get_session(self, session_id: str) -> DemoSessionResponse:
        return self._get_ns(session_id).snapshot()

    def reset_session(self, session_id: str) -> DemoSessionResponse:
        ns = self._get_ns(session_id)
        ns.reset()
        return ns.snapshot()

    def delete_session(self, session_id: str) -> dict[str, str]:
        with self._lock:
            ns = self._sessions.pop(session_id, None)
        if ns is None:
            raise NotFoundError(f"Demo session '{session_id}' not found.")
        ns.close()
        return {"deleted": session_id}

    def analyze(self, session_id: str, req: DemoAnalyzeRequest) -> DemoAnalyzeResponse:
        ns = self._get_ns(session_id)
        ns.gemini_proxy.last_used_gemini = False
        preview = ns.analysis_service.analyze(
            AnalyzeMemoryRequest(
                text=req.text,
                source_id=req.source_id,
                context=req.context,
                effective_date=req.effective_date,
            )
        )
        used_gem = ns.gemini_proxy.last_used_gemini
        actions = [
            fa.decision.recommended_action.value
            for fa in preview.fact_analyses
            if fa.decision is not None
        ]
        actual = ", ".join(actions) if actions else "NO_FACTS"
        matched = (
            req.expected_action.upper() in actions if req.expected_action else None
        )
        ns.updated_at = utc_now_iso()
        ns.step_history.append(
            DemoStepExecution(
                action_id=f"ACT-{uuid4().hex[:8].upper()}",
                step_number=req.step_number,
                action_kind="analyze",
                input_text=req.text,
                expected_outcome=req.expected_action,
                actual_outcome=actual,
                matched_expected=matched,
                used_gemini=used_gem,
                timestamp=ns.updated_at,
            )
        )
        note = None
        if req.expected_action and matched is False:
            note = (
                f"Engine selected '{actual}' based on real evidence/authority policy "
                f"(guided benchmark expected '{req.expected_action}'); showing actual unmodified decision."
            )
        return DemoAnalyzeResponse(
            session_id=session_id,
            used_gemini=used_gem,
            extraction_mode="gemini" if used_gem else "deterministic_fallback",
            preview=preview,
            execution_note=note,
        )

    def confirm(self, session_id: str, req: DemoConfirmRequest) -> DemoConfirmResponse:
        ns = self._get_ns(session_id)
        preview = ns.analysis_service.get_analysis(req.analysis_id)
        resolved_source_id = req.source_id or preview.source_id
        fixed_facts = [
            f if isinstance(f, ConfirmedFactInput) else ConfirmedFactInput(**f)
            for f in req.facts
        ]
        confirmation = ns.analysis_service.confirm(
            ConfirmAnalysisRequest(
                analysis_id=req.analysis_id,
                idempotency_key=req.idempotency_key,
                source_id=resolved_source_id,
                facts=fixed_facts,
                relationships=req.relationships,
            )
        )
        actual_actions: list[str] = []
        for d in confirmation.applied_decisions:
            if isinstance(d, dict):
                act = d.get("applied_action") or d.get("selected_action") or d.get("recommended_action")
                if act:
                    actual_actions.append(str(act))
            else:
                act = getattr(d, "selected_action", None) or getattr(d, "recommended_action", None)
                if act:
                    actual_actions.append(act.value if hasattr(act, "value") else str(act))
        if not actual_actions:
            actual_actions = [f"STORED:{m.status.value}" for m in confirmation.stored_memories]
        matched = (
            any(req.expected_action.upper() in a.upper() for a in actual_actions)
            if req.expected_action
            else None
        )
        ns.updated_at = utc_now_iso()
        ns.step_history.append(
            DemoStepExecution(
                action_id=f"ACT-{uuid4().hex[:8].upper()}",
                step_number=req.step_number,
                action_kind="confirm",
                input_text=f"Confirmed analysis {req.analysis_id}",
                expected_outcome=req.expected_action,
                actual_outcome=", ".join(actual_actions),
                matched_expected=matched,
                timestamp=ns.updated_at,
            )
        )
        return DemoConfirmResponse(
            session_id=session_id,
            confirmation=confirmation,
            actual_actions=actual_actions,
            matched_expected=matched,
        )

    def ask(self, session_id: str, req: DemoAskRequest) -> DemoAskResponse:
        ns = self._get_ns(session_id)
        conv = ns.conversation_service.ensure_conversation(None, first_question=req.question)
        retrieval = ns.retrieval_service.retrieve(
            QueryRequest(
                question=req.question,
                as_of_date=req.as_of_date,
                context_override=req.context_override,
                reference_now="2026-12-03T00:00:00Z",
                include_sources=True,
                include_retrieval_trace=True,
            ),
            conversation=conv,
        )
        answer_resp = ns.answer_service.generate_answer(
            retrieval=retrieval,
            conversation_id=conv.conversation_id,
            include_sources=True,
            include_retrieval_trace=True,
        )
        ns.conversation_service.record_qa_exchange(
            conversation_id=conv.conversation_id,
            question=req.question,
            response=answer_resp,
        )
        matched = None
        if req.expected_answer:
            exp_clean = req.expected_answer.lower().replace("python", "").strip()
            matched = (
                req.expected_answer.lower() in answer_resp.answer.lower()
                or (exp_clean and exp_clean in answer_resp.answer.lower())
            )
        ns.updated_at = utc_now_iso()
        ns.step_history.append(
            DemoStepExecution(
                action_id=f"ACT-{uuid4().hex[:8].upper()}",
                step_number=req.step_number,
                action_kind="query",
                input_text=req.question,
                expected_outcome=req.expected_answer,
                actual_outcome=answer_resp.answer[:220],
                matched_expected=matched,
                used_gemini=answer_resp.answer_mode == "gemini_grounded",
                timestamp=ns.updated_at,
            )
        )
        return DemoAskResponse(
            session_id=session_id,
            answer_response=answer_resp,
            matched_expected=matched,
        )
