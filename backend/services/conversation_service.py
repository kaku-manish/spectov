"""Phase 5 multi-turn conversation state manager (strictly separated from factual Neo4j memory)."""

import threading
from typing import Any
from uuid import uuid4

from backend.models.answer import QueryAnswerResponse
from backend.models.conversation import (
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationMessage,
    ConversationSummary,
)
from backend.utils.exceptions import NotFoundError
from backend.utils.status_helpers import utc_now_iso


class ConversationService:
    """Manages isolated local development conversation sessions without mutating authoritative facts."""

    def __init__(self, max_messages_per_conversation: int = 12) -> None:
        self._lock = threading.Lock()
        self._max_messages = max(2, max_messages_per_conversation)
        self._conversations: dict[str, dict[str, Any]] = {}

    @staticmethod
    def _new_conversation_id() -> str:
        return f"CNV-{uuid4().hex[:12].upper()}"

    @staticmethod
    def _new_message_id() -> str:
        return f"MSG-{uuid4().hex[:12].upper()}"

    def create_conversation(self, title: str | None = None) -> ConversationDetailResponse:
        now = utc_now_iso()
        cid = self._new_conversation_id()
        clean_title = (title or "").strip() or f"Conversation {cid[-6:]}"
        session = {
            "conversation_id": cid,
            "title": clean_title,
            "messages": [],
            "active_entities": [],
            "active_properties": [],
            "active_context": {},
            "created_at": now,
            "updated_at": now,
        }
        with self._lock:
            self._conversations[cid] = session
        return ConversationDetailResponse(**session)

    def ensure_conversation(
        self, conversation_id: str | None, *, first_question: str | None = None
    ) -> ConversationDetailResponse:
        if not conversation_id:
            default_title = (first_question or "").strip()[:60] or None
            return self.create_conversation(title=default_title)
        with self._lock:
            existing = self._conversations.get(conversation_id)
            if existing is not None:
                return ConversationDetailResponse(**existing)
            # Allow client-supplied or previously absent IDs only by raising 404 when explicit GET/POST on missing ID,
            # or creating cleanly when passed optionally to /api/query if nonexistent? Wait: if explicit nonexistent ID, create or 404?
            # Safer isolation: raise NotFoundError when calling conversation endpoints, auto-create if /api/query gets None.
        raise NotFoundError(f"Conversation '{conversation_id}' not found.")

    def list_conversations(self) -> ConversationListResponse:
        with self._lock:
            sessions = sorted(
                self._conversations.values(),
                key=lambda s: s["updated_at"],
                reverse=True,
            )
            items = [
                ConversationSummary(
                    conversation_id=s["conversation_id"],
                    title=s["title"],
                    message_count=len(s["messages"]),
                    last_question=next(
                        (m.content for m in reversed(s["messages"]) if m.role == "user"),
                        None,
                    ),
                    active_entities=list(s["active_entities"]),
                    created_at=s["created_at"],
                    updated_at=s["updated_at"],
                )
                for s in sessions
            ]
        return ConversationListResponse(items=items, total=len(items))

    def get_conversation(self, conversation_id: str) -> ConversationDetailResponse:
        with self._lock:
            session = self._conversations.get(conversation_id)
            if session is None:
                raise NotFoundError(f"Conversation '{conversation_id}' not found.")
            return ConversationDetailResponse(**session)

    def record_qa_exchange(
        self,
        *,
        conversation_id: str,
        question: str,
        response: QueryAnswerResponse,
    ) -> ConversationDetailResponse:
        now = utc_now_iso()
        sq = response.structured_query
        user_msg = ConversationMessage(
            message_id=self._new_message_id(),
            conversation_id=conversation_id,
            role="user",
            content=question,
            query_id=response.query_id,
            intent=sq.query_intent,
            resolved_entities=list(sq.entities),
            resolved_entity_ids=list(sq.resolved_entity_ids),
            resolved_properties=list(sq.properties),
            context=dict(sq.context),
            temporal_scope=sq.temporal_scope,
            timestamp=now,
        )
        asst_msg = ConversationMessage(
            message_id=self._new_message_id(),
            conversation_id=conversation_id,
            role="assistant",
            content=response.answer,
            query_id=response.query_id,
            intent=sq.query_intent,
            resolved_entities=list(sq.entities),
            resolved_entity_ids=list(sq.resolved_entity_ids),
            resolved_properties=list(sq.properties),
            context=dict(sq.context),
            temporal_scope=sq.temporal_scope,
            cited_memory_ids=[c.memory_id for c in response.citations],
            answer_summary={
                "answer_mode": response.answer_mode,
                "insufficient_evidence": response.insufficient_evidence,
                "clarification_needed": response.clarification_needed,
                "processing_time_ms": response.processing_time_ms,
                "response": response.model_dump(),
            },
            timestamp=now,
        )

        with self._lock:
            session = self._conversations.get(conversation_id)
            if session is None:
                raise NotFoundError(f"Conversation '{conversation_id}' not found.")
            session["messages"].extend([user_msg, asst_msg])
            if len(session["messages"]) > self._max_messages:
                session["messages"] = session["messages"][-self._max_messages :]
            if sq.entities:
                session["active_entities"] = list(sq.entities)
            if sq.properties:
                session["active_properties"] = list(sq.properties)
            if sq.context:
                session["active_context"] = dict(sq.context)
            session["updated_at"] = now
            return ConversationDetailResponse(**session)

    def delete_conversation(self, conversation_id: str) -> dict[str, str]:
        with self._lock:
            removed = self._conversations.pop(conversation_id, None)
            if removed is None:
                raise NotFoundError(f"Conversation '{conversation_id}' not found.")
        return {"deleted": conversation_id}
