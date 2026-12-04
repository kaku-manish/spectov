"""Phase 5 server-side citation verification rejecting hallucinated memory IDs."""

import re

from backend.models.answer import CitationValidationSummary, GeminiAnswerPayload

_BRACKET_ID_RE = re.compile(r"\[([A-Za-z0-9_-]{3,40})\]")


class CitationValidationService:
    """Validates generated answer citations strictly against retrieved permitted memory IDs."""

    def validate(
        self,
        payload: GeminiAnswerPayload,
        *,
        permitted_memory_ids: list[str],
    ) -> tuple[GeminiAnswerPayload, CitationValidationSummary]:
        """Strip or reject citations that do not exist in the retrieved evidence set."""
        permitted = set(permitted_memory_ids)
        inline_ids = _BRACKET_ID_RE.findall(payload.answer or "")
        all_requested = list(dict.fromkeys(list(payload.cited_memory_ids) + inline_ids))

        verified: list[str] = [mid for mid in all_requested if mid in permitted]
        rejected: list[str] = [mid for mid in all_requested if mid not in permitted]

        if rejected:
            return (
                payload,
                CitationValidationSummary(
                    valid=False,
                    requested_ids=all_requested,
                    verified_ids=verified,
                    rejected_invalid_ids=rejected,
                    fallback_triggered=True,
                ),
            )

        clean_payload = payload.model_copy(update={"cited_memory_ids": verified})
        return (
            clean_payload,
            CitationValidationSummary(
                valid=True,
                requested_ids=all_requested,
                verified_ids=verified,
                rejected_invalid_ids=[],
                fallback_triggered=False,
            ),
        )
