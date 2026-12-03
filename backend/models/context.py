"""Context Pydantic models and deterministic context normalization helpers."""

import hashlib
import json
from typing import Any

from pydantic import BaseModel, Field


def normalize_context_dict(raw_context: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize context keys/values deterministically without dropping structural meaning."""
    if not raw_context:
        return {}
    normalized: dict[str, Any] = {}
    for key in sorted(raw_context.keys(), key=lambda k: str(k).strip().lower()):
        clean_key = str(key).strip().lower()
        if not clean_key:
            continue
        val = raw_context[key]
        if isinstance(val, str):
            normalized[clean_key] = val.strip()
        else:
            normalized[clean_key] = val
    return normalized


def build_context_identity(context: dict[str, Any] | None) -> tuple[str, str, str, str]:
    """Return deterministic (context_id, context_name, context_type, normalized_key)."""
    normalized = normalize_context_dict(context)
    if not normalized:
        return ("CTX-GLOBAL", "global", "global", "global")

    canonical_json = json.dumps(normalized, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()[:12]
    context_id = f"CTX-{digest}"

    key_parts = [f"{k}={str(v).lower()}" for k, v in normalized.items()]
    normalized_key = "|".join(key_parts)

    if "environment" in normalized and len(normalized) == 1:
        context_name = str(normalized["environment"])
        context_type = "environment"
    else:
        context_name = ", ".join(f"{k}: {v}" for k, v in normalized.items())
        context_type = "composite" if len(normalized) > 1 else next(iter(normalized.keys()))

    return (context_id, context_name, context_type, normalized_key)


class ContextResponse(BaseModel):
    """Normalized Context node representation."""

    context_id: str
    context_name: str
    context_type: str
    normalized_key: str
    context_data: dict[str, Any] = Field(default_factory=dict)
    description: str | None = None
