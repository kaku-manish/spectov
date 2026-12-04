"""Phase 5 grounded Gemini + deterministic fallback answer generation service."""

import json
from pathlib import Path
import re
import time
from typing import Any

from backend.models.answer import (
    CitationItem,
    CitationValidationSummary,
    GeminiAnswerPayload,
    QueryAnswerResponse,
)
from backend.models.query import QueryIntent
from backend.models.retrieval import RetrievalResult, RetrievedMemoryItem
from backend.services.citation_validation_service import CitationValidationService
from backend.services.gemini_service import GeminiService
from backend.services.retrieval_trace_service import RetrievalTraceService
from backend.utils.exceptions import ServiceUnavailableError
from backend.utils.status_helpers import elapsed_ms

_ANSWER_PROMPT_PATH = (
    Path(__file__).resolve().parent.parent / "prompts" / "answer_generation.txt"
)


class AnswerGenerationService:
    """Produces verifiable, strictly evidence-grounded answers using Gemini or deterministic synthesis."""

    def __init__(
        self,
        *,
        gemini_service: GeminiService | None = None,
        citation_validator: CitationValidationService | None = None,
        trace_service: RetrievalTraceService | None = None,
        answer_generation_enabled: bool = True,
        allow_general_knowledge_fallback: bool = False,
    ) -> None:
        self._gemini = gemini_service
        self._validator = citation_validator or CitationValidationService()
        self._traces = trace_service
        self._enabled = answer_generation_enabled
        # Must remain False in strict memory-grounded mode
        self._allow_general_knowledge = allow_general_knowledge_fallback

    @staticmethod
    def _build_citation(item: RetrievedMemoryItem) -> CitationItem:
        return CitationItem(
            memory_id=item.memory_id,
            entity=item.entity,
            entity_id=item.entity_id,
            property=item.property,
            value=item.value,
            status=item.status,
            source_id=item.source_id,
            source_name=item.source_name,
            source_type=item.source_type,
            source_verified=item.source_verified,
            valid_from=item.valid_from,
            valid_until=item.valid_until,
            recorded_at=item.recorded_at,
            context=item.context,
            raw_text=item.raw_text,
            confidence_score=item.confidence_score,
        )

    @staticmethod
    def _strip_json_fences(raw_text: str) -> str:
        text = raw_text.strip()
        m = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL | re.IGNORECASE)
        return m.group(1).strip() if m else text

    @staticmethod
    def _format_ctx(ctx: dict[str, Any]) -> str:
        if not ctx:
            return "unspecified/global context"
        return ", ".join(f"{k}={v}" for k, v in sorted(ctx.items()))

    def _deterministic_answer(self, retrieval: RetrievalResult) -> GeminiAnswerPayload:
        """Synthesize a completely accurate grounded answer directly from retrieved evidence."""
        sq = retrieval.structured_query
        ctx = retrieval.evidence_context
        sel = retrieval.selected_memories
        conf = retrieval.conflicting_memories
        sched = retrieval.scheduled_memories
        deps = retrieval.dependency_paths
        decs = retrieval.decision_explanations
        intent = sq.query_intent

        # 1. Insufficient evidence abstention
        if ctx.insufficient_evidence:
            entity_desc = ", ".join(sq.entities) if sq.entities else "the requested subject"
            prop_desc = f" ({', '.join(sq.properties)})" if sq.properties else ""
            return GeminiAnswerPayload(
                answer=(
                    f"Insufficient stored evidence: no reliable memory about {entity_desc}{prop_desc} "
                    "was found in MemoryMesh."
                ),
                cited_memory_ids=[],
                limitations=[
                    "No matching authoritative, historical, or dependency records exist for the requested query."
                ],
                conflict_notes=[],
                suggested_clarification=ctx.clarification_prompt
                or "Verify the entity name, property, or ingest verified facts before querying.",
            )

        # 2. Only unverified/pending/disputed claims exist (Scenario 20)
        if not sel and conf and intent not in {QueryIntent.DEPENDENCY_IMPACT}:
            lines = [
                f"No established authoritative fact exists yet, though unverified or conflicting claim(s) are recorded:"
            ]
            cids: list[str] = []
            for item in conf[:4]:
                cids.append(item.memory_id)
                lines.append(
                    f"- [{item.memory_id}] {item.entity}.{item.property} = {item.value} "
                    f"(status: {item.status}, context: {self._format_ctx(item.context)}, "
                    f"source: {item.source_name or item.source_id}, verified={bool(item.source_verified)})."
                )
            return GeminiAnswerPayload(
                answer=" ".join(lines),
                cited_memory_ids=cids,
                limitations=[
                    "Retrieved records are unverified, pending review, or disputed and cannot be treated as settled truth."
                ],
                conflict_notes=ctx.retrieval_warnings,
            )

        # 3. Dependency impact answer (Scenario 11)
        if intent == QueryIntent.DEPENDENCY_IMPACT:
            if not deps:
                entity_label = ", ".join(sq.entities) if sq.entities else "the target entity"
                return GeminiAnswerPayload(
                    answer=f"No registered dependent systems or applications rely on {entity_label} within the bounded traversal depth.",
                    cited_memory_ids=[m.memory_id for m in sel[:3]],
                    limitations=["No incoming DEPENDS_ON edges recorded in the knowledge graph."],
                    conflict_notes=[],
                )
            direct = [d for d in deps if d.depth == 1]
            indirect = [d for d in deps if d.depth > 1]
            parts: list[str] = []
            if direct:
                parts.append(
                    "Direct dependencies: "
                    + ", ".join(f"{d.canonical_name} ({d.impact_note})" for d in direct)
                )
            if indirect:
                parts.append(
                    "Potentially affected indirect dependencies: "
                    + ", ".join(f"{d.canonical_name} (depth {d.depth}; {d.impact_note})" for d in indirect)
                )
            parts.append("These are potential dependency impacts; compatibility is not assumed to fail without runtime verification.")
            return GeminiAnswerPayload(
                answer=" ".join(parts),
                cited_memory_ids=[m.memory_id for m in sel[:3]],
                limitations=[],
                conflict_notes=[],
            )

        # 4. Unspecified context ambiguity with multiple active contexts (Scenario 5)
        if ctx.clarification_needed and len(sel) >= 2:
            ctx_parts = [
                f"{m.entity} uses {m.value} for {m.property} in {self._format_ctx(m.context)} [{m.memory_id}]"
                for m in sel[:6]
            ]
            return GeminiAnswerPayload(
                answer=(
                    "Multiple contextual values exist: "
                    + "; ".join(ctx_parts)
                    + ". Specify a context to narrow this answer."
                ),
                cited_memory_ids=[m.memory_id for m in sel[:6]],
                limitations=[],
                conflict_notes=ctx.retrieval_warnings,
                suggested_clarification=ctx.clarification_prompt,
            )

        # 5. Unresolved contradiction between comparably credible sources (Scenario 14)
        if ctx.unresolved_conflict and intent not in {
            QueryIntent.MEMORY_HISTORY,
            QueryIntent.TEMPORAL_RANGE,
            QueryIntent.CONFIDENCE_EXPLANATION,
            QueryIntent.DECISION_EXPLANATION,
            QueryIntent.SOURCE_PROVENANCE,
            QueryIntent.CONFLICT_INSPECTION,
        }:
            if sel and conf and any(not c.source_verified for c in conf) and any(s.source_verified for s in sel):
                # Authoritative verified fact vs unverified conflicting claim (Scenario 6 / 10/section)
                lead = sel[0]
                src_label = lead.source_name or lead.source_id
                ans = (
                    f"According to verified {src_label}, {lead.entity} ({lead.property}) "
                    f"is {lead.value} in {self._format_ctx(lead.context)} [{lead.memory_id}]."
                )
                cids = [lead.memory_id]
                for c in conf[:3]:
                    cids.append(c.memory_id)
                if sched:
                    s_first = sched[0]
                    cids.append(s_first.memory_id)
                    ans += (
                        f" Note: a future change to {s_first.value} is scheduled for "
                        f"{s_first.valid_from or 'a later date'} [{s_first.memory_id}]."
                    )
                note = (
                    "Conflicting unverified/disputed claim(s): "
                    + "; ".join(
                        f"{c.value} ({c.status}, source={c.source_name or c.source_id}) [{c.memory_id}]"
                        for c in conf[:3]
                    )
                )
                return GeminiAnswerPayload(
                    answer=ans + " " + note,
                    cited_memory_ids=list(dict.fromkeys(cids)),
                    limitations=[],
                    conflict_notes=ctx.retrieval_warnings or [note],
                )
            all_comp = (sel + conf)[:5]
            summary = "; ".join(
                f"{m.value} (status={m.status}, source={m.source_name or m.source_id}, verified={bool(m.source_verified)}) [{m.memory_id}]"
                for m in all_comp
            )
            return GeminiAnswerPayload(
                answer=f"Evidence remains unresolved and contradictory across stored memories: {summary}.",
                cited_memory_ids=[m.memory_id for m in all_comp],
                limitations=["An unresolved contradiction prevents selecting a single authoritative value."],
                conflict_notes=ctx.retrieval_warnings,
            )

        # 6. Decision explanation / Confidence / Provenance / History / Standard Fact
        cids: list[str] = []
        fragments: list[str] = []

        if intent == QueryIntent.MEMORY_HISTORY or intent == QueryIntent.TEMPORAL_RANGE:
            for item in sel[:8]:
                cids.append(item.memory_id)
                win = f"{item.valid_from or 'unspecified'} -> {item.valid_until or 'present'}"
                fragments.append(
                    f"[{item.memory_id}] {item.value} ({item.status}, context={self._format_ctx(item.context)}, window={win})"
                )
            ans = "Recorded timeline: " + "; ".join(fragments) + "."
            if sched:
                for s in sched[:2]:
                    cids.append(s.memory_id)
                ans += " Scheduled future change: " + "; ".join(
                    f"[{s.memory_id}] {s.value} (effective {s.valid_from or 'TBD'})"
                    for s in sched[:2]
                )
            return GeminiAnswerPayload(
                answer=ans,
                cited_memory_ids=list(dict.fromkeys(cids)),
                limitations=[],
                conflict_notes=ctx.retrieval_warnings,
            )

        if intent == QueryIntent.CONFLICT_INSPECTION and (sel or conf or ctx.relevant_conflicts):
            all_items = (sel + conf)[:6]
            details = "; ".join(
                f"[{m.memory_id}] {m.entity}.{m.property}={m.value} "
                f"(status={m.status}, source={m.source_name or m.source_id}, verified={bool(m.source_verified)})"
                for m in all_items
            )
            notes = list(ctx.retrieval_warnings)
            for cf in ctx.relevant_conflicts[:3]:
                msg = f"Conflict {cf.get('conflict_id')} ({cf.get('status')}): {cf.get('description')}"
                if msg not in notes:
                    notes.append(msg)
            return GeminiAnswerPayload(
                answer=f"Recorded conflict inspection evidence: {details}.",
                cited_memory_ids=[m.memory_id for m in all_items],
                limitations=[],
                conflict_notes=notes or ["Conflicts or disputed claims detected across stored memories."],
            )

        if intent == QueryIntent.DECISION_EXPLANATION and decs:
            d0 = decs[0]
            rel_ids = [m.memory_id for m in (sel + conf)[:5]]
            ans = (
                f"Decision {d0['decision_id']} ({d0.get('selected_action') or d0['recommended_action']}, "
                f"conflict_type={d0['conflict_type']}): {d0['explanation']}"
            )
            return GeminiAnswerPayload(
                answer=ans,
                cited_memory_ids=rel_ids,
                limitations=[],
                conflict_notes=ctx.retrieval_warnings,
            )

        if intent == QueryIntent.CONFIDENCE_EXPLANATION and sel:
            lead = sel[0]
            bd = lead.confidence_breakdown
            if bd is not None:
                f = bd.factors
                ans = (
                    f"Memory [{lead.memory_id}] ({lead.entity}.{lead.property}={lead.value}) has heuristic evidence strength "
                    f"{round(bd.confidence_score * 100)}% ({bd.strength_band}): "
                    f"source_reliability={f.source_reliability:.2f}, corroboration={f.independent_corroboration:.2f}, "
                    f"temporal_quality={f.temporal_quality:.2f}, context_quality={f.context_quality:.2f}, "
                    f"evidence_consistency={f.evidence_consistency:.2f} (not a statistical probability)."
                )
            else:
                ans = f"Memory [{lead.memory_id}] is backed by source {lead.source_name or lead.source_id} (verified={bool(lead.source_verified)})."
            return GeminiAnswerPayload(
                answer=ans,
                cited_memory_ids=[lead.memory_id],
                limitations=[],
                conflict_notes=ctx.retrieval_warnings,
            )

        # Standard Current / Historical / Context / Provenance fact
        if sel:
            lead = sel[0]
            cids.append(lead.memory_id)
            src_txt = f"{lead.source_name or lead.source_id} ({'verified' if lead.source_verified else 'unverified'})"
            if intent == QueryIntent.SOURCE_PROVENANCE:
                ans = (
                    f"Memory [{lead.memory_id}] ({lead.entity}.{lead.property}={lead.value}) originated from "
                    f"{src_txt}, recorded {lead.recorded_at}, valid from {lead.valid_from or 'unspecified'}."
                )
            elif sq.temporal_scope.type == "historical_point":
                ans = (
                    f"As of {sq.temporal_scope.as_of}, {lead.entity} ({lead.property}) was {lead.value} "
                    f"in {self._format_ctx(lead.context)} (valid {lead.valid_from or '?'} -> {lead.valid_until or 'present'}) [{lead.memory_id}]."
                )
            else:
                ans = (
                    f"According to {src_txt}, {lead.entity} ({lead.property}) is {lead.value} "
                    f"in {self._format_ctx(lead.context)} [{lead.memory_id}]."
                )

            # Include additional multi-valued or distinct items if multiple clean answers exist
            extras = [
                m
                for m in sel[1:4]
                if m.entity_id == lead.entity_id and m.property == lead.property
            ]
            if extras:
                extra_txt = ", ".join(f"{e.value} [{e.memory_id}]" for e in extras)
                ans += f" Additional active record(s): {extra_txt}."
                cids.extend(e.memory_id for e in extras)

            if sched:
                for s in sched[:2]:
                    cids.append(s.memory_id)
                ans += " Future scheduled transition(s): " + "; ".join(
                    f"{s.value} effective {s.valid_from or 'TBD'} [{s.memory_id}]"
                    for s in sched[:2]
                ) + "."

            if conf:
                for c in conf[:2]:
                    cids.append(c.memory_id)
                ans += " Competing conflicting/unverified claim(s): " + "; ".join(
                    f"{c.value} ({c.status}, source={c.source_name or c.source_id}) [{c.memory_id}]"
                    for c in conf[:2]
                ) + "."

            return GeminiAnswerPayload(
                answer=ans,
                cited_memory_ids=list(dict.fromkeys(cids)),
                limitations=ctx.retrieval_warnings if not (conf or ctx.unresolved_conflict) else [],
                conflict_notes=ctx.retrieval_warnings if (conf or ctx.unresolved_conflict or ctx.relevant_conflicts) else [],
            )

        return GeminiAnswerPayload(
            answer="Insufficient stored evidence to answer this question reliably.",
            cited_memory_ids=[],
            limitations=ctx.retrieval_warnings,
            conflict_notes=[],
        )

    def _call_gemini(
        self,
        retrieval: RetrievalResult,
        *,
        correction_hint: str | None = None,
    ) -> GeminiAnswerPayload | None:
        if (
            not self._enabled
            or self._gemini is None
            or not self._gemini.is_configured
            or not _ANSWER_PROMPT_PATH.exists()
        ):
            return None

        try:
            sys_prompt = _ANSWER_PROMPT_PATH.read_text(encoding="utf-8")
            ev_dict = retrieval.evidence_context.model_dump()
            # Ensure embedded strings inside evidence cannot break out of XML-style data tags
            raw_json = json.dumps(ev_dict, default=str).replace("<", "\\u003c").replace(">", "\\u003e")
            user_content = f"<EVIDENCE_CONTEXT_JSON>\n{raw_json}\n</EVIDENCE_CONTEXT_JSON>"
            if correction_hint:
                user_content += f"\n\nValidation reminder: {correction_hint}"

            raw_out = self._gemini.extract_structured_json(
                system_instruction=sys_prompt,
                user_content=user_content,
                max_retries=1,
            )
            cleaned = self._strip_json_fences(raw_out)
            parsed = json.loads(cleaned)
            if not isinstance(parsed, dict):
                return None
            return GeminiAnswerPayload(**parsed)
        except (ServiceUnavailableError, Exception):
            return None

    def generate_answer(
        self,
        *,
        retrieval: RetrievalResult,
        conversation_id: str,
        include_sources: bool = True,
        include_retrieval_trace: bool = True,
    ) -> QueryAnswerResponse:
        """Produce a strictly cited, validated QueryAnswerResponse using Gemini + safe fallback."""
        started = time.perf_counter()
        ctx = retrieval.evidence_context
        sq = retrieval.structured_query
        permitted_ids = ctx.permitted_memory_ids

        # Index retrieved items by ID for fast citation hydration
        item_by_id: dict[str, RetrievedMemoryItem] = {
            m.memory_id: m
            for m in (
                retrieval.selected_memories
                + retrieval.conflicting_memories
                + retrieval.scheduled_memories
            )
        }

        answer_mode = "abstention"
        validation_summary = CitationValidationSummary()
        chosen_payload: GeminiAnswerPayload

        if ctx.insufficient_evidence:
            chosen_payload = self._deterministic_answer(retrieval)
            answer_mode = "abstention"
        else:
            gem_payload = self._call_gemini(retrieval)
            if gem_payload is not None:
                validated, val_sum = self._validator.validate(
                    gem_payload, permitted_memory_ids=permitted_ids
                )
                if not val_sum.valid:
                    # Retry once warning about invalid IDs, else deterministically synthesize
                    retry_payload = self._call_gemini(
                        retrieval,
                        correction_hint=(
                            f"You cited invalid memory ID(s) {val_sum.rejected_invalid_ids}. "
                            f"Cite ONLY from {permitted_ids}."
                        ),
                    )
                    if retry_payload is not None:
                        validated2, val_sum2 = self._validator.validate(
                            retry_payload, permitted_memory_ids=permitted_ids
                        )
                        if val_sum2.valid:
                            chosen_payload = validated2
                            validation_summary = val_sum2
                            answer_mode = "gemini_grounded"
                        else:
                            chosen_payload = self._deterministic_answer(retrieval)
                            validation_summary = val_sum2.model_copy(
                                update={"fallback_triggered": True}
                            )
                            answer_mode = "deterministic_fallback"
                    else:
                        chosen_payload = self._deterministic_answer(retrieval)
                        validation_summary = val_sum.model_copy(
                            update={"fallback_triggered": True}
                        )
                        answer_mode = "deterministic_fallback"
                else:
                    chosen_payload = validated
                    validation_summary = val_sum
                    answer_mode = "gemini_grounded"
            else:
                chosen_payload = self._deterministic_answer(retrieval)
                answer_mode = "deterministic_fallback"

        # Hydrate CitationItem list exclusively from retrieved Neo4j records
        citations: list[CitationItem] = []
        if include_sources:
            for mid in chosen_payload.cited_memory_ids:
                item = item_by_id.get(mid)
                if item is not None:
                    citations.append(self._build_citation(item))

        gen_latency = elapsed_ms(started)
        total_latency = round(retrieval.retrieval_latency_ms + gen_latency, 2)

        if self._traces is not None:
            self._traces.record_query_outcome(
                query_id=retrieval.query_id,
                question=sq.original_question,
                intent=sq.query_intent.value,
                has_context=bool(sq.context),
                insufficient_evidence=ctx.insufficient_evidence,
                has_conflict_awareness=bool(retrieval.conflicting_memories or retrieval.relevant_conflicts or ctx.unresolved_conflict),
                retrieval_latency_ms=retrieval.retrieval_latency_ms,
                generation_latency_ms=gen_latency,
            )

        return QueryAnswerResponse(
            query_id=retrieval.query_id,
            conversation_id=conversation_id,
            question=sq.original_question,
            answer=chosen_payload.answer,
            intent=sq.query_intent.value,
            structured_query=sq,
            citations=citations,
            selected_memories=retrieval.selected_memories,
            conflicting_memories=retrieval.conflicting_memories,
            scheduled_memories=retrieval.scheduled_memories,
            dependency_paths=[d.model_dump() for d in retrieval.dependency_paths],
            decision_explanations=retrieval.decision_explanations,
            conflict_notes=list(dict.fromkeys(chosen_payload.conflict_notes + ctx.retrieval_warnings))
            if (retrieval.conflicting_memories or ctx.unresolved_conflict)
            else chosen_payload.conflict_notes,
            limitations=chosen_payload.limitations,
            clarification_needed=ctx.clarification_needed or bool(chosen_payload.suggested_clarification),
            suggested_clarification=chosen_payload.suggested_clarification or ctx.clarification_prompt,
            insufficient_evidence=ctx.insufficient_evidence,
            answer_mode=answer_mode,
            citation_validation=validation_summary,
            retrieval_trace=retrieval.trace if include_retrieval_trace else None,
            retrieval_latency_ms=retrieval.retrieval_latency_ms,
            generation_latency_ms=gen_latency,
            processing_time_ms=total_latency,
        )
