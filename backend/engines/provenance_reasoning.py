"""Phase 4 provenance authority, corroboration, and same-source deduplication engine."""

from typing import Any

from backend.models.memory import MemoryRecordResponse, MemoryStatus
from backend.models.policy import ReasoningPolicyConfig
from backend.models.reasoning import ProvenanceAssessment
from backend.models.source import SourceResponse

_OPERATIONAL_CONTEXT_KEYS = {"environment", "region", "service", "cluster"}
_OPERATIONAL_PROPERTIES = {
    "database",
    "framework_version",
    "deployment_status",
    "cache_backend",
    "queue_backend",
    "eviction_policy",
    "backup_retention_days",
    "oncall_rotation",
}
_PERSONAL_PREFERENCE_PROPERTIES = {
    "preferred_editor",
    "timezone",
    "known_skill",
    "role",
}


class ProvenanceReasoningEngine:
    """Evaluates source reliability from server-side policy without trusting raw name keywords."""

    def __init__(self, policy_config: ReasoningPolicyConfig | None = None) -> None:
        self._policy = policy_config or ReasoningPolicyConfig()

    def base_reliability_for_source(self, source: SourceResponse | None) -> float:
        """Compute base provenance reliability strictly from policy category + verified flag."""
        policy_map = self._policy.source_reliability_policy
        if source is None:
            return float(policy_map.get("unknown", {}).get("unverified", 0.30))

        category_entry = policy_map.get(source.source_type)
        if category_entry is None:
            category_entry = policy_map.get("unknown", {"verified": 0.30, "unverified": 0.30})

        tier_key = "verified" if source.verified else "unverified"
        policy_score = float(category_entry.get(tier_key, 0.30))
        return round(max(0.0, min(1.0, policy_score)), 4)

    def adjust_authority_for_context(
        self,
        *,
        base_reliability: float,
        source: SourceResponse | None,
        entity_type: str,
        canonical_property: str,
        context: dict[str, Any] | None,
    ) -> tuple[float, list[str]]:
        """Adjust source authority for claim domain (operational infra vs user preference)."""
        score = base_reliability
        codes: list[str] = []
        source_type = source.source_type if source else "unknown"
        ctx_keys = {str(k).lower() for k in (context or {}).keys()}
        prop_lower = (canonical_property or "").lower()
        ent_lower = (entity_type or "").lower()

        is_operational = (
            prop_lower in _OPERATIONAL_PROPERTIES
            or bool(ctx_keys & _OPERATIONAL_CONTEXT_KEYS)
            or ent_lower in {"service", "database", "system", "infrastructure"}
        )
        is_personal_pref = prop_lower in _PERSONAL_PREFERENCE_PROPERTIES or ent_lower in {
            "person",
            "user",
            "developer",
        }

        if is_operational and source_type in {"User statement", "Unverified source"} and not (
            source and source.verified
        ):
            score = max(0.15, score - 0.08)
            codes.append("OPERATIONAL_CLAIM_LOW_USER_AUTHORITY")
        elif is_personal_pref and source_type in {"Authenticated user", "User statement"}:
            score = min(0.85, score + 0.08)
            codes.append("USER_PREFERENCE_FIRST_PARTY_CONTEXT")

        if source is not None and not source.verified:
            codes.append("UNVERIFIED_SOURCE_POLICY_TIER")
        elif source is None:
            codes.append("UNKNOWN_SOURCE_FALLBACK")
        else:
            codes.append("VERIFIED_SOURCE_POLICY_TIER")

        return round(score, 4), codes

    @staticmethod
    def _collect_source_ids(memories: list[MemoryRecordResponse]) -> set[str]:
        sources: set[str] = set()
        for mem in memories:
            if mem.source_id:
                sources.add(mem.source_id)
            sup = (mem.metadata or {}).get("supporting_source_ids")
            if isinstance(sup, list):
                for s in sup:
                    if s:
                        sources.add(str(s))
        return sources

    def evaluate(
        self,
        *,
        incoming_source_id: str,
        incoming_source: SourceResponse | None,
        entity_type: str,
        canonical_property: str,
        context: dict[str, Any] | None,
        supporting_memories: list[MemoryRecordResponse],
        contradicting_memories: list[MemoryRecordResponse],
        source_lookup: dict[str, SourceResponse] | None = None,
    ) -> ProvenanceAssessment:
        """Assess incoming source authority, independent corroboration, and competing sources."""
        base_rel = self.base_reliability_for_source(incoming_source)
        adjusted_auth, codes = self.adjust_authority_for_context(
            base_reliability=base_rel,
            source=incoming_source,
            entity_type=entity_type,
            canonical_property=canonical_property,
            context=context,
        )

        # Count distinct OTHER supporting sources; repeating from the same source_id yields 0 extra corroborators.
        supporting_source_ids = self._collect_source_ids(supporting_memories)
        same_source_repeats = sum(
            1
            for m in supporting_memories
            if m.source_id == incoming_source_id
            or incoming_source_id
            in [str(s) for s in ((m.metadata or {}).get("supporting_source_ids") or [])]
        )
        other_supporting_sources = supporting_source_ids - {incoming_source_id}
        independent_count = len(other_supporting_sources)

        if same_source_repeats > 0 and independent_count == 0:
            codes.append("SAME_SOURCE_REPEAT_NO_CORROBORATION_BOOST")
        elif independent_count > 0:
            codes.append("INDEPENDENT_SOURCE_CORROBORATION_PRESENT")

        contradicting_sources = {m.source_id for m in contradicting_memories if m.source_id}
        lookup = source_lookup or {}

        strongest_existing: float | None = None
        for mem in contradicting_memories:
            if mem.status in {MemoryStatus.HISTORICAL, MemoryStatus.ARCHIVED, MemoryStatus.REJECTED}:
                continue
            src = lookup.get(mem.source_id)
            if src is None:
                # Fall back cleanly without trusting raw display names
                src_auth = float(
                    self._policy.source_reliability_policy.get("unknown", {}).get(
                        "unverified", 0.30
                    )
                )
            else:
                src_base = self.base_reliability_for_source(src)
                src_auth, _ = self.adjust_authority_for_context(
                    base_reliability=src_base,
                    source=src,
                    entity_type=entity_type,
                    canonical_property=canonical_property,
                    context=mem.context,
                )
            if strongest_existing is None or src_auth > strongest_existing:
                strongest_existing = src_auth

        authority_margin = (
            round(adjusted_auth - strongest_existing, 4)
            if strongest_existing is not None
            else None
        )
        if authority_margin is not None:
            if authority_margin >= 0.25:
                codes.append("INCOMING_HIGHER_SOURCE_AUTHORITY")
            elif authority_margin <= -0.25:
                codes.append("EXISTING_HIGHER_SOURCE_AUTHORITY")
            else:
                codes.append("COMPARABLE_SOURCE_AUTHORITY")

        source_name = incoming_source.source_name if incoming_source else None
        source_type = incoming_source.source_type if incoming_source else "unknown"
        verified = bool(incoming_source.verified) if incoming_source else False

        summary_parts = [
            f"Source {incoming_source_id} ({source_type}, verified={verified}) policy authority={adjusted_auth:.2f}"
        ]
        if independent_count > 0:
            summary_parts.append(f"corroborated by {independent_count} independent source(s)")
        elif same_source_repeats > 0:
            summary_parts.append("repeated from same source_id (0 independent boost)")
        if strongest_existing is not None:
            summary_parts.append(
                f"vs strongest active contradicting source authority={strongest_existing:.2f} (margin={authority_margin:+.2f})"
            )

        return ProvenanceAssessment(
            source_id=incoming_source_id,
            source_name=source_name,
            source_type=source_type,
            source_verified=verified,
            base_reliability=base_rel,
            context_adjusted_authority=adjusted_auth,
            independent_supporting_sources=independent_count,
            same_source_repeat_count=same_source_repeats,
            contradicting_source_count=len(contradicting_sources),
            existing_strongest_authority=strongest_existing,
            authority_margin=authority_margin,
            reason_codes=codes,
            explanation="; ".join(summary_parts) + ".",
        )
