"""FastAPI entry point and application lifecycle for MemoryMesh."""

from contextlib import asynccontextmanager
from pathlib import Path
import sys

# Ensure the project root is importable whether Uvicorn starts from backend/ or repo root.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import Settings, load_settings
from backend.database.chroma_db import ChromaDatabase
from backend.database.neo4j_db import Neo4jDatabase
from backend.database.schema_init import initialize_neo4j_schema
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
from backend.repositories.conflict_repository import ConflictRepository
from backend.repositories.decision_repository import DecisionRepository
from backend.repositories.entity_repository import EntityRepository
from backend.repositories.graph_repository import GraphRepository
from backend.repositories.memory_repository import MemoryRepository
from backend.repositories.source_repository import SourceRepository
from backend.routes.analysis import router as analysis_router
from backend.routes.conflict import router as conflict_router
from backend.routes.conversations import router as conversations_router
from backend.routes.decisions import router as decisions_router
from backend.routes.demo import router as demo_router
from backend.routes.entity import router as entity_router
from backend.routes.evaluation import router as evaluation_router
from backend.routes.graph import router as graph_router
from backend.routes.health import router as health_router
from backend.routes.memory import router as memory_router
from backend.routes.query import router as query_router
from backend.routes.reasoning import router as reasoning_router
from backend.routes.search import router as search_router
from backend.routes.source import router as source_router
from backend.routes.timeline import router as timeline_router
from backend.services.answer_generation_service import AnswerGenerationService
from backend.services.audit_service import AuditService
from backend.services.citation_validation_service import CitationValidationService
from backend.services.context_assembly_service import ContextAssemblyService
from backend.services.conversation_service import ConversationService
from backend.services.decision_audit_service import DecisionAuditService
from backend.services.demo_service import DemoService
from backend.services.embedding_service import EmbeddingService
from backend.services.entity_service import EntityService
from backend.services.evaluation_service import EvaluationService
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
from backend.utils.exceptions import register_exception_handlers
from backend.utils.logger import configure_logging, get_logger


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the MemoryMesh FastAPI application instance."""
    active_settings = settings or load_settings()
    configure_logging(app_env=active_settings.app_env)
    logger = get_logger("app")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info(
            "Starting MemoryMesh backend",
            extra={
                "app_name": active_settings.app_name,
                "version": active_settings.app_version,
                "environment": active_settings.app_env,
                "phase": active_settings.app_phase,
            },
        )

        gemini_service = GeminiService(
            api_key=active_settings.gemini_api_key,
            model_name=active_settings.gemini_model,
        )
        neo4j_db = Neo4jDatabase(
            uri=active_settings.neo4j_uri,
            username=active_settings.neo4j_username,
            password=active_settings.neo4j_password,
            database=active_settings.neo4j_database,
        )
        chroma_db = ChromaDatabase(persist_directory=active_settings.chroma_path)
        embedding_service = EmbeddingService(
            model_name=active_settings.embedding_model,
            device=active_settings.embedding_device,
            batch_size=active_settings.embedding_batch_size,
        )

        gemini_service.initialize()
        neo4j_db.initialize()
        chroma_db.initialize()
        if active_settings.app_env != "test":
            embedding_service.initialize()
        schema_result = initialize_neo4j_schema(neo4j_db, raise_on_unavailable=False)

        entity_repo = EntityRepository(neo4j_db)
        source_repo = SourceRepository(neo4j_db)
        memory_repo = MemoryRepository(neo4j_db)
        conflict_repo = ConflictRepository(neo4j_db)
        decision_repo = DecisionRepository(neo4j_db)
        graph_repo = GraphRepository(neo4j_db)

        audit_service = AuditService(
            db=neo4j_db,
            memory_repo=memory_repo,
            graph_repo=graph_repo,
        )
        decision_audit_service = DecisionAuditService(
            audit_service=audit_service,
            neo4j_db=neo4j_db,
        )
        policy_service = PolicyService(active_settings)
        vector_index_service = VectorIndexService(
            chroma_db, embedding_service=embedding_service
        )
        entity_service = EntityService(entity_repo, audit_service=audit_service)
        source_service = SourceService(source_repo, memory_repo=memory_repo)
        property_engine = PropertyNormalizationEngine()
        context_engine = ContextExtractionEngine()
        temporal_engine = TemporalExtractionEngine(
            default_timezone=active_settings.app_timezone
        )
        memory_service = MemoryService(
            memory_repo=memory_repo,
            entity_service=entity_service,
            source_service=source_service,
            audit_service=audit_service,
            vector_service=vector_index_service,
            property_engine=property_engine,
        )
        graph_service = GraphService(
            graph_repo=graph_repo,
            conflict_repo=conflict_repo,
            memory_repo=memory_repo,
            entity_repo=entity_repo,
            audit_service=audit_service,
            vector_service=vector_index_service,
        )
        extraction_engine = ExtractionEngine(
            gemini_service=gemini_service,
            property_engine=property_engine,
            context_engine=context_engine,
            temporal_engine=temporal_engine,
            max_input_chars=active_settings.max_extraction_input_chars,
            max_facts=active_settings.max_extracted_facts,
        )
        entity_resolution_engine = EntityResolutionEngine(
            entity_repo=entity_repo,
            embedding_service=embedding_service,
        )
        semantic_matching_engine = SemanticMatchingEngine(
            property_engine=property_engine,
            context_engine=context_engine,
            related_threshold=active_settings.semantic_related_threshold,
            strong_threshold=active_settings.semantic_strong_threshold,
        )
        semantic_search_service = SemanticSearchService(
            chroma_db=chroma_db,
            memory_repo=memory_repo,
            embedding_service=embedding_service,
            matching_engine=semantic_matching_engine,
            property_engine=property_engine,
            context_engine=context_engine,
            default_top_k=active_settings.semantic_top_k,
            related_threshold=active_settings.semantic_related_threshold,
            strong_threshold=active_settings.semantic_strong_threshold,
        )
        reasoning_service = ReasoningService(
            policy_service=policy_service,
            memory_repo=memory_repo,
            entity_repo=entity_repo,
            source_repo=source_repo,
            conflict_repo=conflict_repo,
            decision_repo=decision_repo,
            entity_resolver=entity_resolution_engine,
            semantic_search_service=semantic_search_service,
            property_engine=property_engine,
            decision_audit_service=decision_audit_service,
        )
        resolution_service = ResolutionService(
            memory_service=memory_service,
            entity_service=entity_service,
            source_service=source_service,
            graph_service=graph_service,
            memory_repo=memory_repo,
            conflict_repo=conflict_repo,
            decision_repo=decision_repo,
            reasoning_service=reasoning_service,
            vector_service=vector_index_service,
            audit_service=audit_service,
            decision_audit_service=decision_audit_service,
        )
        graph_service.set_reasoning_service(reasoning_service)
        memory_analysis_service = MemoryAnalysisService(
            extraction_engine=extraction_engine,
            entity_resolution_engine=entity_resolution_engine,
            semantic_search_service=semantic_search_service,
            memory_service=memory_service,
            entity_service=entity_service,
            source_service=source_service,
            vector_index_service=vector_index_service,
            memory_repo=memory_repo,
            reasoning_service=reasoning_service if active_settings.reasoning_enabled else None,
            resolution_service=resolution_service if active_settings.reasoning_enabled else None,
        )

        # Phase 5 Retrieval, Grounded Answering & Multi-Turn Conversations
        policy_cfg = policy_service.get_policy()
        context_reasoning_engine = ContextReasoningEngine()
        provenance_reasoning_engine = ProvenanceReasoningEngine(policy_cfg)
        confidence_scoring_engine = ConfidenceScoringEngine(
            policy_config=policy_cfg,
            context_reasoning=context_reasoning_engine,
        )
        query_understanding_engine = QueryUnderstandingEngine(
            entity_repo=entity_repo,
            property_engine=property_engine,
            context_engine=context_engine,
            temporal_engine=temporal_engine,
            gemini_service=gemini_service,
            embedding_service=embedding_service,
        )
        graph_retrieval_engine = GraphRetrievalEngine(
            memory_repo=memory_repo,
            entity_repo=entity_repo,
            source_repo=source_repo,
            conflict_repo=conflict_repo,
            decision_repo=decision_repo,
            property_engine=property_engine,
            max_depth=active_settings.retrieval_graph_max_depth,
        )
        hybrid_retrieval_engine = HybridRetrievalEngine(
            graph_retrieval=graph_retrieval_engine,
            chroma_db=chroma_db,
            memory_repo=memory_repo,
            source_repo=source_repo,
            embedding_service=embedding_service,
            property_engine=property_engine,
            context_engine=context_engine,
        )
        temporal_retrieval_filter = TemporalRetrievalFilter(temporal_engine)
        context_retrieval_filter = ContextRetrievalFilter(context_reasoning_engine)
        conflict_aware_filter = ConflictAwareRetrievalFilter(
            property_engine=property_engine,
            context_reasoning=context_reasoning_engine,
        )
        memory_ranking_engine = MemoryRankingEngine(
            weights=RankingWeights(
                semantic=active_settings.rank_semantic_weight,
                entity=active_settings.rank_entity_weight,
                property=active_settings.rank_property_weight,
                context=active_settings.rank_context_weight,
                temporal=active_settings.rank_temporal_weight,
                evidence=active_settings.rank_evidence_weight,
            ),
            property_engine=property_engine,
            context_reasoning=context_reasoning_engine,
            provenance_engine=provenance_reasoning_engine,
            confidence_engine=confidence_scoring_engine,
        )
        retrieval_trace_service = RetrievalTraceService()
        context_assembly_service = ContextAssemblyService(
            max_context_memories=active_settings.max_context_memories
        )
        retrieval_service = RetrievalService(
            query_understanding=query_understanding_engine,
            hybrid_retrieval=hybrid_retrieval_engine,
            graph_retrieval=graph_retrieval_engine,
            temporal_filter=temporal_retrieval_filter,
            context_filter=context_retrieval_filter,
            conflict_filter=conflict_aware_filter,
            ranking_engine=memory_ranking_engine,
            context_assembler=context_assembly_service,
            trace_service=retrieval_trace_service,
            policy_service=policy_service,
            memory_repo=memory_repo,
            source_repo=source_repo,
            conflict_repo=conflict_repo,
            decision_repo=decision_repo,
            reasoning_service=reasoning_service,
            property_engine=property_engine,
            default_top_k=active_settings.query_top_k,
        )
        citation_validation_service = CitationValidationService()
        answer_generation_service = AnswerGenerationService(
            gemini_service=gemini_service,
            citation_validator=citation_validation_service,
            trace_service=retrieval_trace_service,
            answer_generation_enabled=active_settings.answer_generation_enabled,
            allow_general_knowledge_fallback=active_settings.allow_general_knowledge_fallback,
        )
        conversation_service = ConversationService(
            max_messages_per_conversation=active_settings.max_conversation_messages
        )
        eval_dir = (
            None
            if active_settings.app_env == "test"
            else (_PROJECT_ROOT / "evaluation" / "results")
        )
        evaluation_service = EvaluationService(results_dir=eval_dir)
        demo_service = DemoService(
            settings=active_settings,
            embedding_service=embedding_service,
            gemini_service=gemini_service,
        )

        app.state.settings = active_settings
        app.state.gemini_service = gemini_service
        app.state.neo4j_db = neo4j_db
        app.state.chroma_db = chroma_db
        app.state.embedding_service = embedding_service
        app.state.schema_status = schema_result

        app.state.entity_repository = entity_repo
        app.state.source_repository = source_repo
        app.state.memory_repository = memory_repo
        app.state.conflict_repository = conflict_repo
        app.state.decision_repository = decision_repo
        app.state.graph_repository = graph_repo

        app.state.audit_service = audit_service
        app.state.decision_audit_service = decision_audit_service
        app.state.policy_service = policy_service
        app.state.vector_index_service = vector_index_service
        app.state.entity_service = entity_service
        app.state.source_service = source_service
        app.state.memory_service = memory_service
        app.state.graph_service = graph_service

        app.state.property_normalization_engine = property_engine
        app.state.context_extraction_engine = context_engine
        app.state.temporal_extraction_engine = temporal_engine
        app.state.extraction_engine = extraction_engine
        app.state.entity_resolution_engine = entity_resolution_engine
        app.state.semantic_matching_engine = semantic_matching_engine
        app.state.semantic_search_service = semantic_search_service
        app.state.reasoning_service = reasoning_service
        app.state.resolution_service = resolution_service
        app.state.memory_analysis_service = memory_analysis_service
        app.state.query_understanding_engine = query_understanding_engine
        app.state.hybrid_retrieval_engine = hybrid_retrieval_engine
        app.state.retrieval_trace_service = retrieval_trace_service
        app.state.retrieval_service = retrieval_service
        app.state.answer_generation_service = answer_generation_service
        app.state.conversation_service = conversation_service
        app.state.evaluation_service = evaluation_service
        app.state.demo_service = demo_service

        try:
            yield
        finally:
            logger.info("Shutting down MemoryMesh backend")
            neo4j_db.close()
            chroma_db.close()

    app = FastAPI(
        title=active_settings.app_name,
        version=active_settings.app_version,
        description=(
            "MemoryMesh — Conflict-Aware Long-Term AI Memory (Phase 8: "
            "Final Deployment, Live Demo Lab, Evaluation Analytics & Verification)."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=active_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(analysis_router)
    app.include_router(search_router)
    app.include_router(memory_router)
    app.include_router(entity_router)
    app.include_router(source_router)
    app.include_router(conflict_router)
    app.include_router(reasoning_router)
    app.include_router(decisions_router)
    app.include_router(query_router)
    app.include_router(conversations_router)
    app.include_router(graph_router)
    app.include_router(timeline_router)
    app.include_router(demo_router)
    app.include_router(evaluation_router)

    @app.get("/", tags=["Root"])
    async def read_root() -> dict[str, str]:
        return {
            "app_name": active_settings.app_name,
            "version": active_settings.app_version,
            "phase": active_settings.app_phase,
            "docs": "/docs",
            "health": "/api/health",
            "status": "/api/status",
            "dashboard": "/api/dashboard",
            "analyze": "/api/memory/analyze",
            "semantic_search": "/api/search/semantic",
            "ask_query": "/api/query",
            "conversations": "/api/conversations",
            "demo_sessions": "/api/demo/sessions",
            "evaluation_latest": "/api/evaluation/latest",
        }

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    runtime_settings = load_settings()
    uvicorn.run(
        "backend.main:app",
        host=runtime_settings.host,
        port=runtime_settings.port,
        reload=runtime_settings.app_env == "development",
    )
