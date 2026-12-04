"""Evaluation-only Conventional Vector-Search RAG Baseline (ChromaDB top-k without graph/temporal/context filters)."""

from __future__ import annotations

import json
import re
import time
from typing import Any

from backend.database.chroma_db import ChromaDatabase
from backend.services.embedding_service import EmbeddingService
from backend.services.gemini_service import GeminiService
from backend.utils.status_helpers import elapsed_ms

_CITATION_RE = re.compile(r"\[([A-Za-z0-9_-]+)\]")


class BaselineVectorRAG:
    """Standard vector RAG over ChromaDB top-k snippets sharing the same embedding model, corpus, and LLM."""

    def __init__(
        self,
        *,
        chroma_db: ChromaDatabase,
        embedding_service: EmbeddingService,
        gemini_service: GeminiService | None = None,
        top_k: int = 5,
        use_live_gemini: bool = False,
    ) -> None:
        self._chroma = chroma_db
        self._embeddings = embedding_service
        self._gemini = gemini_service
        self._top_k = top_k
        self._use_live_gemini = use_live_gemini

    def evaluate_query(self, question: str) -> dict[str, Any]:
        t0 = time.perf_counter()
        vec = self._embeddings.embed_text(question)
        hits = self._chroma.query_similar(embedding=vec, top_k=self._top_k)
        ret_ms = elapsed_ms(t0)

        retrieved_ids = [str(h["memory_id"]) for h in hits]
        snippets: list[str] = []
        citations: list[str] = []
        top_values: list[str] = []

        for h in hits:
            mid = str(h["memory_id"])
            meta = h.get("metadata") or {}
            doc = str(h.get("document") or "")
            snippets.append(f"[{mid}] {doc}")
            citations.append(mid)
            if meta.get("value"):
                top_values.append(str(meta["value"]))

        t_gen = time.perf_counter()
        answer_mode = "deterministic_baseline"
        if self._use_live_gemini and self._gemini is not None and self._gemini.is_configured:
            sys_prompt = (
                "You are a concise QA assistant answering solely from the retrieved memory snippets below. "
                "Cite snippet IDs in [ID] format. If the snippets do not contain the answer, say there is insufficient evidence."
            )
            user_prompt = (
                "Retrieved Memory Snippets:\n"
                + ("\n".join(snippets) if snippets else "(none)")
                + f"\n\nQuestion: {question}\n"
                + 'Return JSON: {"answer": "...", "cited_ids": ["..."], "insufficient_evidence": false}'
            )
            try:
                raw_json = self._gemini.extract_structured_json(
                    system_instruction=sys_prompt,
                    user_content=user_prompt,
                    max_retries=1,
                )
                parsed = json.loads(raw_json)
                answer = str(parsed.get("answer") or "").strip()
                insufficient = bool(parsed.get("insufficient_evidence", False))
                found_cites = _CITATION_RE.findall(answer)
                raw_cites = [str(c) for c in (parsed.get("cited_ids") or [])]
                citations = list(dict.fromkeys(c for c in raw_cites + found_cites if c in retrieved_ids))
                answer_mode = "gemini_baseline"
                if not answer:
                    answer = f"Based on top vector matches: {' | '.join(snippets[:3])}."
            except Exception:
                # Fair fallback if transient LLM JSON parse fails
                answer = (
                    f"Based on top vector matches ({', '.join(f'[{c}]' for c in citations[:3])}): "
                    + "; ".join(top_values[:3])
                )
                insufficient = len(hits) == 0
        else:
            if not snippets:
                answer = "No relevant vectors found in ChromaDB."
                insufficient = True
            else:
                answer = (
                    f"Top retrieved records indicate: {' ; '.join(snippets[:3])}. "
                    + (f"Candidate values: {', '.join(top_values[:3])}." if top_values else "")
                )
                insufficient = False

        gen_ms = elapsed_ms(t_gen)
        return {
            "question": question,
            "retrieved_ids": retrieved_ids,
            "citations": citations,
            "cited_ids": citations,
            "answer": answer,
            "insufficient_evidence": insufficient,
            "answer_mode": answer_mode,
            "retrieval_latency_ms": round(ret_ms, 3),
            "generation_latency_ms": round(gen_ms, 3),
            "end_to_end_latency_ms": round(ret_ms + gen_ms, 3),
            "total_latency_ms": round(ret_ms + gen_ms, 3),
        }
