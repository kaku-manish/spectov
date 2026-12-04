"""Application configuration loading and Pydantic validation."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from backend.utils.exceptions import ConfigurationError

BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_ENV_PATH = BACKEND_DIR / ".env"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def _clean_optional_str(value: object) -> str | None:
    """Normalize empty or whitespace-only strings to None."""
    if value is None:
        return None
    text = str(value).strip()
    return text if text else None


class Settings(BaseModel):
    """Validated runtime settings for MemoryMesh."""

    app_name: str = Field(default="MemoryMesh", min_length=1)
    app_version: str = Field(default="0.1.0", min_length=1)
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_phase: str = Field(
        default="Phase 8 — Deployment & Hackathon Submission",
        min_length=1,
    )

    host: str = Field(default="127.0.0.1", min_length=1)
    port: int = Field(default=8000, ge=1, le=65535)

    gemini_api_key: str | None = None
    gemini_model: str = Field(default=DEFAULT_GEMINI_MODEL, min_length=1)

    neo4j_uri: str | None = None
    neo4j_username: str = Field(default="neo4j", min_length=1)
    neo4j_password: str | None = None
    neo4j_database: str | None = None

    chroma_path: Path = Field(default_factory=lambda: BACKEND_DIR / "storage" / "chroma")
    frontend_url: str = Field(default="http://localhost:5173", min_length=1)

    # Phase 3 embedding & semantic search settings
    embedding_model: str = Field(default=DEFAULT_EMBEDDING_MODEL, min_length=1)
    embedding_device: str = Field(default="cpu", min_length=1)
    embedding_batch_size: int = Field(default=32, ge=1, le=256)
    semantic_top_k: int = Field(default=5, ge=1, le=50)
    semantic_related_threshold: float = Field(default=0.65, ge=0.0, le=1.0)
    semantic_strong_threshold: float = Field(default=0.85, ge=0.0, le=1.0)
    app_timezone: str = Field(default="Asia/Kolkata", min_length=1)
    max_extraction_input_chars: int = Field(default=4000, ge=100, le=20000)
    max_extracted_facts: int = Field(default=15, ge=1, le=50)

    # Phase 4 conflict detection, confidence scoring & decision policy settings
    reasoning_enabled: bool = True
    auto_apply_decisions: bool = False
    confidence_high_threshold: float = Field(default=0.80, ge=0.0, le=1.0)
    confidence_medium_threshold: float = Field(default=0.50, ge=0.0, le=1.0)
    source_reliability_weight: float = Field(default=0.35, ge=0.0, le=1.0)
    corroboration_weight: float = Field(default=0.25, ge=0.0, le=1.0)
    temporal_quality_weight: float = Field(default=0.15, ge=0.0, le=1.0)
    context_quality_weight: float = Field(default=0.15, ge=0.0, le=1.0)
    evidence_consistency_weight: float = Field(default=0.10, ge=0.0, le=1.0)
    dependency_max_depth: int = Field(default=3, ge=1, le=5)
    reasoning_policy_version: str = Field(default="1.0", min_length=1)

    # Phase 5 context-aware retrieval, ranking & Ask MemoryMesh settings
    query_top_k: int = Field(default=10, ge=1, le=50)
    max_context_memories: int = Field(default=12, ge=1, le=50)
    max_conversation_messages: int = Field(default=12, ge=2, le=100)
    retrieval_graph_max_depth: int = Field(default=3, ge=1, le=5)
    query_timeout_seconds: float = Field(default=30.0, ge=1.0, le=120.0)
    answer_generation_enabled: bool = True
    retrieval_trace_enabled: bool = True
    allow_general_knowledge_fallback: bool = False
    rank_semantic_weight: float = Field(default=0.25, ge=0.0, le=1.0)
    rank_entity_weight: float = Field(default=0.20, ge=0.0, le=1.0)
    rank_property_weight: float = Field(default=0.15, ge=0.0, le=1.0)
    rank_context_weight: float = Field(default=0.15, ge=0.0, le=1.0)
    rank_temporal_weight: float = Field(default=0.15, ge=0.0, le=1.0)
    rank_evidence_weight: float = Field(default=0.10, ge=0.0, le=1.0)

    @field_validator("gemini_api_key", "neo4j_uri", "neo4j_password", "neo4j_database", mode="before")
    @classmethod
    def normalize_optional_secrets(cls, value: object) -> str | None:
        return _clean_optional_str(value)

    @field_validator("app_env", mode="before")
    @classmethod
    def normalize_app_env(cls, value: object) -> str:
        cleaned = _clean_optional_str(value)
        return (cleaned or "development").lower()

    @field_validator("app_timezone", mode="before")
    @classmethod
    def validate_timezone(cls, value: object) -> str:
        cleaned = _clean_optional_str(value) or "Asia/Kolkata"
        try:
            ZoneInfo(cleaned)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Unsupported APP_TIMEZONE: {cleaned}") from exc
        return cleaned

    @field_validator(
        "app_name",
        "app_version",
        "app_phase",
        "host",
        "gemini_model",
        "neo4j_username",
        "frontend_url",
        "embedding_model",
        "embedding_device",
        mode="before",
    )
    @classmethod
    def fallback_non_empty_defaults(cls, value: object, info: object) -> str:
        cleaned = _clean_optional_str(value)
        if cleaned is not None:
            return cleaned
        field_name = getattr(info, "field_name", "")
        defaults = {
            "app_name": "MemoryMesh",
            "app_version": "0.1.0",
            "app_phase": "Phase 8 — Deployment & Hackathon Submission",
            "host": "127.0.0.1",
            "gemini_model": DEFAULT_GEMINI_MODEL,
            "neo4j_username": "neo4j",
            "frontend_url": "http://localhost:5173",
            "embedding_model": DEFAULT_EMBEDDING_MODEL,
            "embedding_device": "cpu",
        }
        return defaults.get(field_name, "")

    @field_validator("chroma_path", mode="before")
    @classmethod
    def parse_chroma_path(cls, value: object) -> Path:
        cleaned = _clean_optional_str(value)
        raw_path = Path(cleaned) if cleaned else Path("./storage/chroma")
        if not raw_path.is_absolute():
            return (BACKEND_DIR / raw_path).resolve()
        return raw_path.resolve()

    @model_validator(mode="after")
    def validate_semantic_thresholds(self) -> "Settings":
        if self.semantic_strong_threshold < self.semantic_related_threshold:
            raise ValueError(
                "SEMANTIC_STRONG_THRESHOLD must be >= SEMANTIC_RELATED_THRESHOLD."
            )
        if self.confidence_high_threshold < self.confidence_medium_threshold:
            raise ValueError(
                "CONFIDENCE_HIGH_THRESHOLD must be >= CONFIDENCE_MEDIUM_THRESHOLD."
            )
        weight_sum = (
            self.source_reliability_weight
            + self.corroboration_weight
            + self.temporal_quality_weight
            + self.context_quality_weight
            + self.evidence_consistency_weight
        )
        if abs(weight_sum - 1.0) > 1e-4:
            raise ValueError(
                f"Phase 4 confidence weights must sum to 1.0 (got {weight_sum:.4f})."
            )
        rank_sum = (
            self.rank_semantic_weight
            + self.rank_entity_weight
            + self.rank_property_weight
            + self.rank_context_weight
            + self.rank_temporal_weight
            + self.rank_evidence_weight
        )
        if abs(rank_sum - 1.0) > 1e-4:
            raise ValueError(
                f"Phase 5 ranking weights must sum to 1.0 (got {rank_sum:.4f})."
            )
        return self

    @property
    def is_gemini_configured(self) -> bool:
        """Return True when a Gemini API key is present."""
        return bool(self.gemini_api_key)

    @property
    def is_neo4j_configured(self) -> bool:
        """Return True when Neo4j connection URI, username, and password are present."""
        return bool(self.neo4j_uri and self.neo4j_username and self.neo4j_password)

    @property
    def cors_origins(self) -> list[str]:
        """Build deduplicated CORS origins for local frontend development."""
        origins: list[str] = []
        for raw_origin in self.frontend_url.split(","):
            origin = raw_origin.strip().rstrip("/")
            if not origin:
                continue
            if origin not in origins:
                origins.append(origin)
            parsed = urlparse(origin)
            if parsed.hostname in {"localhost", "127.0.0.1"} and parsed.scheme:
                sibling_host = "127.0.0.1" if parsed.hostname == "localhost" else "localhost"
                port_part = f":{parsed.port}" if parsed.port else ""
                sibling = f"{parsed.scheme}://{sibling_host}{port_part}"
                if sibling not in origins:
                    origins.append(sibling)
        return origins


def load_settings(
    env_path: Path | str | None = None,
    *,
    load_env_file: bool = True,
) -> Settings:
    """Load environment variables (optionally from .env) and validate Settings."""
    if load_env_file:
        target_env = Path(env_path) if env_path is not None else DEFAULT_ENV_PATH
        if target_env.exists():
            load_dotenv(dotenv_path=target_env, override=False)

    raw_values: dict[str, object] = {
        "app_name": os.getenv("APP_NAME"),
        "app_version": os.getenv("APP_VERSION"),
        "app_env": os.getenv("APP_ENV"),
        "app_phase": os.getenv("APP_PHASE"),
        "host": os.getenv("HOST"),
        "port": os.getenv("PORT") or 8000,
        "gemini_api_key": os.getenv("GEMINI_API_KEY"),
        "gemini_model": os.getenv("GEMINI_MODEL"),
        "neo4j_uri": os.getenv("NEO4J_URI"),
        "neo4j_username": os.getenv("NEO4J_USERNAME"),
        "neo4j_password": os.getenv("NEO4J_PASSWORD"),
        "neo4j_database": os.getenv("NEO4J_DATABASE"),
        "chroma_path": os.getenv("CHROMA_PATH"),
        "frontend_url": os.getenv("FRONTEND_URL"),
        "embedding_model": os.getenv("EMBEDDING_MODEL"),
        "embedding_device": os.getenv("EMBEDDING_DEVICE"),
        "embedding_batch_size": os.getenv("EMBEDDING_BATCH_SIZE") or 32,
        "semantic_top_k": os.getenv("SEMANTIC_TOP_K") or 5,
        "semantic_related_threshold": os.getenv("SEMANTIC_RELATED_THRESHOLD") or 0.65,
        "semantic_strong_threshold": os.getenv("SEMANTIC_STRONG_THRESHOLD") or 0.85,
        "app_timezone": os.getenv("APP_TIMEZONE"),
        "max_extraction_input_chars": os.getenv("MAX_EXTRACTION_INPUT_CHARS") or 4000,
        "max_extracted_facts": os.getenv("MAX_EXTRACTED_FACTS") or 15,
        "reasoning_enabled": os.getenv("REASONING_ENABLED") if os.getenv("REASONING_ENABLED") not in (None, "") else True,
        "auto_apply_decisions": os.getenv("AUTO_APPLY_DECISIONS") if os.getenv("AUTO_APPLY_DECISIONS") not in (None, "") else False,
        "confidence_high_threshold": os.getenv("CONFIDENCE_HIGH_THRESHOLD") or 0.80,
        "confidence_medium_threshold": os.getenv("CONFIDENCE_MEDIUM_THRESHOLD") or 0.50,
        "source_reliability_weight": os.getenv("SOURCE_RELIABILITY_WEIGHT") or 0.35,
        "corroboration_weight": os.getenv("CORROBORATION_WEIGHT") or 0.25,
        "temporal_quality_weight": os.getenv("TEMPORAL_QUALITY_WEIGHT") or 0.15,
        "context_quality_weight": os.getenv("CONTEXT_QUALITY_WEIGHT") or 0.15,
        "evidence_consistency_weight": os.getenv("EVIDENCE_CONSISTENCY_WEIGHT") or 0.10,
        "dependency_max_depth": os.getenv("DEPENDENCY_MAX_DEPTH") or 3,
        "reasoning_policy_version": _clean_optional_str(os.getenv("REASONING_POLICY_VERSION")) or "1.0",
        "query_top_k": os.getenv("QUERY_TOP_K") or 10,
        "max_context_memories": os.getenv("MAX_CONTEXT_MEMORIES") or 12,
        "max_conversation_messages": os.getenv("MAX_CONVERSATION_MESSAGES") or 12,
        "retrieval_graph_max_depth": os.getenv("RETRIEVAL_GRAPH_MAX_DEPTH") or 3,
        "query_timeout_seconds": os.getenv("QUERY_TIMEOUT_SECONDS") or 30.0,
        "answer_generation_enabled": os.getenv("ANSWER_GENERATION_ENABLED") if os.getenv("ANSWER_GENERATION_ENABLED") not in (None, "") else True,
        "retrieval_trace_enabled": os.getenv("RETRIEVAL_TRACE_ENABLED") if os.getenv("RETRIEVAL_TRACE_ENABLED") not in (None, "") else True,
        "allow_general_knowledge_fallback": os.getenv("ALLOW_GENERAL_KNOWLEDGE_FALLBACK") if os.getenv("ALLOW_GENERAL_KNOWLEDGE_FALLBACK") not in (None, "") else False,
        "rank_semantic_weight": os.getenv("RANK_SEMANTIC_WEIGHT") or 0.25,
        "rank_entity_weight": os.getenv("RANK_ENTITY_WEIGHT") or 0.20,
        "rank_property_weight": os.getenv("RANK_PROPERTY_WEIGHT") or 0.15,
        "rank_context_weight": os.getenv("RANK_CONTEXT_WEIGHT") or 0.15,
        "rank_temporal_weight": os.getenv("RANK_TEMPORAL_WEIGHT") or 0.15,
        "rank_evidence_weight": os.getenv("RANK_EVIDENCE_WEIGHT") or 0.10,
    }

    try:
        return Settings(**raw_values)
    except ValidationError as exc:
        raise ConfigurationError(f"Invalid environment configuration: {exc}") from exc


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached validated application settings."""
    return load_settings()
