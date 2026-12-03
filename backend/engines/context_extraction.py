"""Context extraction and deterministic context normalization engine."""

import re
from typing import Any

from backend.models.context import normalize_context_dict

_KEY_ALIASES: dict[str, str] = {
    "env": "environment",
    "environment": "environment",
    "dept": "department",
    "department": "department",
    "proj": "project",
    "project": "project",
    "domain": "domain",
    "field": "domain",
    "area": "domain",
    "region": "region",
    "platform": "domain",
}

_ENVIRONMENT_VALUE_ALIASES: dict[str, str] = {
    "prod": "production",
    "production": "production",
    "dev": "development",
    "development": "development",
    "stage": "staging",
    "staging": "staging",
    "qa": "qa",
    "test": "testing",
    "testing": "testing",
}


def _normalize_context_value(key: str, val: Any) -> Any:
    if not isinstance(val, str):
        return val
    cleaned = val.strip()
    if not cleaned:
        return ""
    lowered = re.sub(r"\s+", " ", cleaned.lower())
    if key == "environment":
        return _ENVIRONMENT_VALUE_ALIASES.get(lowered, lowered.replace(" ", "_"))
    if key in {"domain", "department", "project"}:
        return re.sub(r"[\s-]+", "_", lowered)
    return cleaned


class ContextExtractionEngine:
    """Normalizes explicitly stated contexts without inventing unspecified environments."""

    def normalize_context(
        self,
        extracted_context: dict[str, Any] | None,
        *,
        explicit_fallback: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Normalize extracted context; only fall back when user explicitly supplied context."""
        source = extracted_context if extracted_context else {}
        if not source and explicit_fallback:
            source = explicit_fallback

        normalized: dict[str, Any] = {}
        for raw_key, raw_val in source.items():
            clean_key = str(raw_key).strip().lower().replace(" ", "_")
            if not clean_key:
                continue
            canonical_key = _KEY_ALIASES.get(clean_key, clean_key)
            norm_val = _normalize_context_value(canonical_key, raw_val)
            if norm_val == "" or norm_val is None:
                continue
            normalized[canonical_key] = norm_val

        return normalize_context_dict(normalized)

    @staticmethod
    def has_context(context: dict[str, Any] | None) -> bool:
        """Return True if at least one explicit context attribute is specified."""
        return bool(context and len(context) > 0)

    @classmethod
    def contexts_match(
        cls,
        incoming_ctx: dict[str, Any] | None,
        existing_ctx: dict[str, Any] | None,
    ) -> bool:
        """Compare two canonical contexts, distinguishing missing '{}' from explicit context."""
        normalizer = cls()
        return normalizer.normalize_context(incoming_ctx) == normalizer.normalize_context(existing_ctx)
