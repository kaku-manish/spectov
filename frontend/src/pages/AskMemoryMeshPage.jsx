import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  Calendar,
  ChevronDown,
  ChevronUp,
  GitBranch,
  Layers,
  Loader2,
  Plus,
  Send,
  ShieldAlert,
  SlidersHorizontal,
  Sparkles,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import CitationEvidenceModal from '../components/CitationEvidenceModal';
import MemoryStatusBadge from '../components/MemoryStatusBadge';
import PageHeader from '../components/PageHeader';
import { fetchEntities } from '../services/memoryService';
import {
  askQuestion,
  createConversation,
  fetchConversation,
  listConversations,
  sendConversationMessage,
} from '../services/queryService';
import {
  formatContextSummary,
  formatPropertyLabel,
  sanitizeClientError,
} from '../utils/formatters';

const CONTEXT_OPTIONS = [
  { label: 'Auto-detect context', value: '' },
  { label: 'Production', value: 'production' },
  { label: 'Staging', value: 'staging' },
  { label: 'Development', value: 'development' },
];

function buildSuggestedQuestions(entities = []) {
  const names = entities.map((e) => e.canonical_name).filter(Boolean);
  const serverDemo = names.find((n) => n.toLowerCase().includes('server demo'));
  const serverA = names.find((n) => n.toLowerCase() === 'server a');
  const primary = serverDemo || serverA || names[0] || 'Server A';
  const secondary =
    names.find((n) => n !== primary && n.toLowerCase().includes('postgres')) ||
    names.find((n) => n !== primary) ||
    'Postgres Primary';

  return [
    {
      label: 'Current information',
      question: `What Python version does ${primary} currently use in production?`,
      as_of_date: '',
      context_override: '',
    },
    {
      label: 'Historical information',
      question: `What Python version did ${primary} use before the upgrade?`,
      as_of_date: '2024-06-01',
      context_override: '',
    },
    {
      label: 'Context-specific',
      question: `What Python version is used in development or staging for ${primary}?`,
      as_of_date: '',
      context_override: '',
    },
    {
      label: 'Unresolved conflicts',
      question: `Are there any unresolved conflicts or disputed claims for ${primary}?`,
      as_of_date: '',
      context_override: '',
    },
    {
      label: 'Dependency relationships',
      question: `Which systems or applications depend on ${primary} or ${secondary}?`,
      as_of_date: '',
      context_override: '',
    },
    {
      label: 'Information unavailable in memory',
      question: 'What is the nuclear fusion reactor output of Mars Base Alpha?',
      as_of_date: '',
      context_override: '',
    },
  ];
}

function AnswerWithClickableCitations({ text, citations = [], onSelectCitation }) {
  const citationMap = useMemo(() => {
    const map = {};
    for (const c of citations) {
      if (c?.memory_id) map[c.memory_id] = c;
    }
    return map;
  }, [citations]);

  const parts = String(text || '').split(/(\[[A-Za-z0-9_-]+\])/g);

  return (
    <p className="whitespace-pre-wrap text-sm leading-relaxed text-[#1C201C]">
      {parts.map((part, idx) => {
        const match = part.match(/^\[([A-Za-z0-9_-]+)\]$/);
        if (match && citationMap[match[1]]) {
          const memId = match[1];
          return (
            <button
              key={`${memId}-${idx}`}
              type="button"
              onClick={() => onSelectCitation(memId)}
              title={`Inspect source evidence for ${memId}`}
              className="mx-0.5 inline-flex items-center rounded-md border border-[#625BF6]/30 bg-[#625BF6]/10 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#4338CA] transition hover:bg-[#625BF6] hover:text-white"
            >
              [{memId}]
            </button>
          );
        }
        return <Fragment key={idx}>{part}</Fragment>;
      })}
    </p>
  );
}

function getAnswerStatusLabel(res) {
  if (!res) return null;
  if (res.insufficient_evidence) {
    return {
      text: 'Insufficient Evidence',
      cls: 'border-[#E76F51]/40 bg-orange-50 text-[#9F361C]',
    };
  }
  if (res.conflict_notes?.length > 0 || res.conflicting_memories?.length > 0) {
    return {
      text: 'Unresolved Conflict Disclosed',
      cls: 'border-[#E76F51]/40 bg-orange-50 text-[#9F361C]',
    };
  }
  const temporalType = res.retrieval_trace?.temporal_scope?.type;
  if (temporalType === 'as_of' || temporalType === 'historical') {
    return {
      text: 'Historical Point-in-Time',
      cls: 'border-slate-200 bg-slate-100 text-slate-700',
    };
  }
  return {
    text: 'Grounded Current Evidence',
    cls: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  };
}

export default function AskMemoryMeshPage() {
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState('');
  const [thread, setThread] = useState([]);
  const [responseMap, setResponseMap] = useState({});
  const [expandedWhyMap, setExpandedWhyMap] = useState({});

  const [entities, setEntities] = useState([]);
  const [question, setQuestion] = useState('');
  const [showFilters, setShowFilters] = useState(false);
  const [asOfDate, setAsOfDate] = useState('');
  const [contextEnv, setContextEnv] = useState('');

  const [asking, setAsking] = useState(false);
  const [lastFailedPayload, setLastFailedPayload] = useState(null);
  const [error, setError] = useState(null);
  const [modalMemoryId, setModalMemoryId] = useState('');

  const threadEndRef = useRef(null);

  const suggestedQuestions = useMemo(
    () => buildSuggestedQuestions(entities),
    [entities]
  );

  async function refreshConversations() {
    try {
      const res = await listConversations();
      setConversations(res.items || []);
    } catch {
      // Optional session history
    }
  }

  useEffect(() => {
    refreshConversations();
    fetchEntities({ limit: 30 })
      .then((res) => setEntities(res.items || []))
      .catch(() => setEntities([]));
  }, []);

  useEffect(() => {
    threadEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [thread.length, asking]);

  async function handleSelectConversation(convId) {
    setError(null);
    setActiveConversationId(convId);
    if (!convId) {
      setThread([]);
      return;
    }
    try {
      const detail = await fetchConversation(convId);
      setThread(detail.messages || []);
    } catch (err) {
      setError(sanitizeClientError(err, 'Unable to load conversation.'));
    }
  }

  async function handleNewChat() {
    setError(null);
    setExpandedWhyMap({});
    try {
      const detail = await createConversation();
      await refreshConversations();
      setActiveConversationId(detail.conversation_id);
      setThread(detail.messages || []);
    } catch {
      setActiveConversationId('');
      setThread([]);
    }
  }

  async function submitQuestion(rawQuestion, overrides = {}) {
    const trimmed = String(rawQuestion || '').trim();
    if (!trimmed || asking) return;

    const effectiveAsOf =
      overrides.as_of_date !== undefined ? overrides.as_of_date : asOfDate.trim();
    const effectiveCtx =
      overrides.context_override !== undefined ? overrides.context_override : contextEnv;

    const payload = {
      question: trimmed,
      conversation_id: activeConversationId || null,
      as_of_date: effectiveAsOf || null,
      context_override: effectiveCtx ? { environment: effectiveCtx } : null,
      include_sources: true,
      include_retrieval_trace: true,
    };

    const tempUserMsgId = `local-user-${Date.now()}`;
    const userTurn = {
      message_id: tempUserMsgId,
      role: 'user',
      content: trimmed,
      as_of_date: effectiveAsOf || null,
      context_override: effectiveCtx || null,
      timestamp: new Date().toISOString(),
    };

    setAsking(true);
    setError(null);
    setLastFailedPayload(null);
    setThread((prev) => [...prev, userTurn]);
    setQuestion('');

    try {
      const res = activeConversationId
        ? await sendConversationMessage(activeConversationId, payload)
        : await askQuestion(payload);

      setActiveConversationId(res.conversation_id);
      setResponseMap((prev) => ({ ...prev, [res.query_id]: res }));

      const assistantTurn = {
        message_id: `assistant-${res.query_id}`,
        role: 'assistant',
        content: res.answer,
        query_id: res.query_id,
        intent: res.intent,
        response: res,
        timestamp: new Date().toISOString(),
      };
      setThread((prev) => [...prev, assistantTurn]);
      await refreshConversations();
    } catch (err) {
      setError(
        sanitizeClientError(
          err,
          'Unable to retrieve an answer. Check backend and database connectivity, then retry.'
        )
      );
      setLastFailedPayload({ trimmed, overrides });
      setThread((prev) => prev.filter((m) => m.message_id !== tempUserMsgId));
    } finally {
      setAsking(false);
    }
  }

  function handleFormSubmit(e) {
    e.preventDefault();
    submitQuestion(question);
  }

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <PageHeader
        title="Ask MemoryMesh"
        subtitle="Ask questions about stored knowledge. Answers are grounded strictly in verified memories with source citations."
        actions={
          <div className="flex items-center gap-2">
            {conversations.length > 0 && (
              <select
                value={activeConversationId}
                onChange={(e) => handleSelectConversation(e.target.value)}
                aria-label="Recent conversations"
                className="max-w-[180px] rounded-xl border border-[#1C201C]/15 bg-white px-3 py-2 text-xs font-medium text-[#1C201C]"
              >
                <option value="">Recent Chats...</option>
                {conversations.map((c) => (
                  <option key={c.conversation_id} value={c.conversation_id}>
                    {c.title}
                  </option>
                ))}
              </select>
            )}
            <button
              type="button"
              onClick={handleNewChat}
              className="mm-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold"
            >
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
              New Chat
            </button>
          </div>
        }
      />

      {/* Main Conversational Panel */}
      <section className="mm-card-elevated flex flex-col overflow-hidden">
        {/* Compact Optional Filters Bar */}
        <div className="border-b border-[#1C201C]/10 bg-[#F8F8F5] px-4 py-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <button
              type="button"
              onClick={() => setShowFilters((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs font-medium text-[#4B524B] hover:bg-white hover:text-[#1C201C]"
            >
              <SlidersHorizontal className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
              <span>Optional Filters</span>
              {(asOfDate || contextEnv) && (
                <span className="rounded-full bg-[#625BF6]/12 px-2 py-0.5 text-[11px] font-semibold text-[#625BF6]">
                  Active
                </span>
              )}
            </button>

            <span className="text-[11px] text-[#6B726B]">
              Read-only retrieval · Cited answers only
            </span>
          </div>

          {showFilters && (
            <div className="mt-2.5 flex flex-wrap items-center gap-3 border-t border-[#1C201C]/10 pt-2.5 text-xs">
              <label className="inline-flex items-center gap-1.5 text-[#4B524B]">
                <Calendar className="h-3.5 w-3.5 text-[#625BF6]" />
                <span>As-of Date:</span>
                <input
                  type="text"
                  value={asOfDate}
                  onChange={(e) => setAsOfDate(e.target.value)}
                  placeholder="YYYY-MM-DD"
                  aria-label="As-of date filter"
                  className="w-28 rounded-lg border border-[#1C201C]/15 bg-white px-2.5 py-1 font-mono text-xs text-[#1C201C] focus:border-[#625BF6] focus:outline-none"
                />
              </label>

              <label className="inline-flex items-center gap-1.5 text-[#4B524B]">
                <Layers className="h-3.5 w-3.5 text-[#625BF6]" />
                <span>Context:</span>
                <select
                  value={contextEnv}
                  onChange={(e) => setContextEnv(e.target.value)}
                  aria-label="Context environment override"
                  className="rounded-lg border border-[#1C201C]/15 bg-white px-2.5 py-1 text-xs font-medium text-[#1C201C] focus:border-[#625BF6] focus:outline-none"
                >
                  {CONTEXT_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </label>

              {(asOfDate || contextEnv) && (
                <button
                  type="button"
                  onClick={() => {
                    setAsOfDate('');
                    setContextEnv('');
                  }}
                  className="text-xs font-medium text-[#625BF6] hover:underline"
                >
                  Clear filters
                </button>
              )}
            </div>
          )}
        </div>

        {/* Conversation Area */}
        <div className="min-h-[400px] max-h-[580px] flex-1 space-y-4 overflow-y-auto p-5">
          {thread.length === 0 ? (
            <div className="space-y-5 py-2">
              <div className="rounded-2xl bg-[#F8F8F5] p-6 text-center">
                <Sparkles className="mx-auto h-6 w-6 text-[#625BF6]" aria-hidden="true" />
                <h2 className="mt-2.5 font-heading text-base font-bold text-[#1C201C]">
                  Ask anything stored in MemoryMesh
                </h2>
                <p className="mx-auto mt-1 max-w-lg text-xs text-[#4B524B]">
                  Try a suggested question below to see current facts, historical timelines,
                  context isolation, conflict disclosures, or safe abstention.
                </p>
              </div>

              <div>
                <p className="mb-2.5 text-xs font-semibold uppercase tracking-wider text-[#6B726B]">
                  Suggested Questions
                </p>
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  {suggestedQuestions.map((s) => (
                    <button
                      key={s.label}
                      type="button"
                      disabled={asking}
                      onClick={() => {
                        setAsOfDate(s.as_of_date || '');
                        submitQuestion(s.question, {
                          as_of_date: s.as_of_date,
                          context_override: s.context_override,
                        });
                      }}
                      className="flex flex-col items-start rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3.5 text-left transition hover:border-[#625BF6]/40 hover:bg-[#625BF6]/5"
                    >
                      <span className="text-[11px] font-semibold text-[#625BF6]">{s.label}</span>
                      <span className="mt-1 text-xs font-medium text-[#1C201C]">{s.question}</span>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            thread.map((msg) => {
              if (msg.role === 'user') {
                return (
                  <div key={msg.message_id} className="flex justify-end">
                    <div className="max-w-xl rounded-2xl bg-[#1C201C] px-4 py-3 text-sm text-white">
                      <p>{msg.content}</p>
                      {(msg.as_of_date || msg.context_override) && (
                        <div className="mt-1.5 flex flex-wrap gap-2 text-[11px] text-[#D5F24B]">
                          {msg.as_of_date && <span>As of: {msg.as_of_date}</span>}
                          {msg.context_override && <span>Context: {msg.context_override}</span>}
                        </div>
                      )}
                    </div>
                  </div>
                );
              }

              const res = msg.response || (msg.query_id && responseMap[msg.query_id]);
              const statusBadge = getAnswerStatusLabel(res);
              const citations = res?.citations || [];
              const conflictNotes = res?.conflict_notes || [];
              const limitations = res?.limitations || [];
              const whyOpen = Boolean(expandedWhyMap[msg.message_id]);

              return (
                <div key={msg.message_id} className="flex justify-start">
                  <div className="w-full max-w-3xl space-y-3 rounded-2xl border border-[#1C201C]/10 bg-[#F8F8F5] p-4">
                    {statusBadge && (
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span
                          className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${statusBadge.cls}`}
                        >
                          {statusBadge.text}
                        </span>
                        {res?.retrieval_trace?.context &&
                          Object.keys(res.retrieval_trace.context).length > 0 && (
                            <span className="rounded-md bg-white px-2 py-0.5 text-[11px] font-medium text-[#4338CA] ring-1 ring-[#1C201C]/10">
                              Context: {formatContextSummary(res.retrieval_trace.context)}
                            </span>
                          )}
                      </div>
                    )}

                    <AnswerWithClickableCitations
                      text={msg.content}
                      citations={citations}
                      onSelectCitation={(id) => setModalMemoryId(id)}
                    />

                    {/* Source Citations */}
                    {citations.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5 border-t border-[#1C201C]/10 pt-2.5">
                        <span className="text-[11px] font-medium text-[#6B726B]">Sources:</span>
                        {citations.map((c) => (
                          <button
                            key={c.memory_id}
                            type="button"
                            onClick={() => setModalMemoryId(c.memory_id)}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-[#1C201C]/12 bg-white px-2.5 py-1 text-[11px] text-[#1C201C] transition hover:border-[#625BF6]/40 hover:bg-[#625BF6]/5"
                          >
                            <span className="font-mono font-semibold text-[#625BF6]">
                              [{c.memory_id}]
                            </span>
                            <span className="max-w-[220px] truncate">
                              {c.entity} · {c.value}
                              {c.source_name ? ` (${c.source_name})` : ''}
                            </span>
                          </button>
                        ))}
                      </div>
                    )}

                    {/* Conflict Notice */}
                    {conflictNotes.length > 0 && (
                      <div className="space-y-1 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-3 text-xs text-[#9F361C]">
                        <div className="flex items-center justify-between">
                          <span className="inline-flex items-center gap-1.5 font-semibold">
                            <ShieldAlert className="h-4 w-4 text-[#E76F51]" />
                            Unresolved Conflicting Information
                          </span>
                          <Link
                            to="/explorer?tab=conflicts"
                            className="text-xs font-medium text-[#625BF6] hover:underline"
                          >
                            Review Conflicts →
                          </Link>
                        </div>
                        <ul className="list-disc space-y-0.5 pl-4 text-xs">
                          {conflictNotes.map((note, idx) => (
                            <li key={idx}>{note}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {res?.clarification_needed && res?.suggested_clarification && (
                      <div className="rounded-xl border border-[#625BF6]/25 bg-[#625BF6]/8 p-3 text-xs text-[#4338CA]">
                        <strong>Clarification helpful:</strong> {res.suggested_clarification}
                      </div>
                    )}

                    {limitations.length > 0 && (
                      <div className="rounded-xl border border-[#1C201C]/10 bg-white p-2.5 text-xs text-[#4B524B]">
                        <span className="font-semibold text-[#1C201C]">Note: </span>
                        {limitations.join(' · ')}
                      </div>
                    )}

                    {/* Expandable "Why this answer?" Section */}
                    {res && (
                      <div className="border-t border-[#1C201C]/10 pt-2">
                        <button
                          type="button"
                          onClick={() =>
                            setExpandedWhyMap((p) => ({
                              ...p,
                              [msg.message_id]: !p[msg.message_id],
                            }))
                          }
                          aria-expanded={whyOpen}
                          className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#625BF6] hover:underline"
                        >
                          {whyOpen ? (
                            <ChevronUp className="h-3.5 w-3.5" />
                          ) : (
                            <ChevronDown className="h-3.5 w-3.5" />
                          )}
                          Why this answer?
                        </button>

                        {whyOpen && (
                          <WhyThisAnswerPanel
                            res={res}
                            onInspectCitation={(id) => setModalMemoryId(id)}
                          />
                        )}
                      </div>
                    )}
                  </div>
                </div>
              );
            })
          )}

          {asking && (
            <div className="flex items-center gap-2.5 rounded-xl border border-[#625BF6]/25 bg-[#625BF6]/8 p-4 text-xs font-medium text-[#4338CA]">
              <Loader2 className="h-4 w-4 animate-spin text-[#625BF6]" aria-hidden="true" />
              <span>Retrieving supporting evidence and verifying citations...</span>
            </div>
          )}
          <div ref={threadEndRef} />
        </div>

        {error && (
          <div className="mx-4 mb-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E76F51]/40 bg-orange-50 px-3.5 py-2.5 text-xs text-[#9F361C]">
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0 text-[#E76F51]" />
              <span>{error}</span>
            </div>
            {lastFailedPayload && (
              <button
                type="button"
                onClick={() =>
                  submitQuestion(lastFailedPayload.trimmed, lastFailedPayload.overrides)
                }
                className="mm-btn-secondary rounded-lg px-2.5 py-1 font-semibold"
              >
                Retry
              </button>
            )}
          </div>
        )}

        {/* Input Form */}
        <form
          onSubmit={handleFormSubmit}
          className="border-t border-[#1C201C]/10 bg-white p-4"
        >
          <div className="flex items-end gap-2.5">
            <textarea
              rows={2}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  submitQuestion(question);
                }
              }}
              placeholder="Ask a question about current knowledge, past history, contexts, or conflicts..."
              aria-label="Ask MemoryMesh question input"
              className="flex-1 resize-none rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-4 py-2.5 text-sm text-[#1C201C] placeholder:text-[#6B726B] focus:border-[#625BF6] focus:bg-white focus:outline-none"
            />
            <button
              type="submit"
              disabled={asking || !question.trim()}
              className="mm-btn-primary inline-flex h-11 items-center gap-2 rounded-xl px-5 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Send className="h-4 w-4" aria-hidden="true" />
              Send
            </button>
          </div>
        </form>
      </section>

      {modalMemoryId && (
        <CitationEvidenceModal
          memoryId={modalMemoryId}
          onClose={() => setModalMemoryId('')}
        />
      )}
    </div>
  );
}

function WhyThisAnswerPanel({ res, onInspectCitation }) {
  const [showTech, setShowTech] = useState(false);
  const trace = res.retrieval_trace;
  const selected = res.selected_memories || [];
  const conflicting = res.conflicting_memories || [];
  const deps = res.dependency_paths || [];

  return (
    <div className="mt-3 space-y-3 rounded-xl border border-[#1C201C]/10 bg-white p-4 text-xs">
      {/* Temporal & Context Scope */}
      {trace && (
        <div className="grid grid-cols-1 gap-2 rounded-lg bg-[#F8F8F5] p-3 sm:grid-cols-2">
          <div>
            <span className="text-[#6B726B]">Context Filtering: </span>
            <span className="font-medium text-[#1C201C]">
              {formatContextSummary(trace.context)}
            </span>
          </div>
          <div>
            <span className="text-[#6B726B]">Temporal Filtering: </span>
            <span className="font-medium text-[#1C201C]">
              {trace.temporal_scope?.type || 'Current'}
              {trace.temporal_scope?.as_of ? ` (${trace.temporal_scope.as_of})` : ''}
            </span>
          </div>
        </div>
      )}

      {/* Supporting Memories */}
      <div>
        <p className="mb-1.5 font-semibold text-[#1C201C]">
          Supporting Memories ({selected.length})
        </p>
        {selected.length === 0 ? (
          <p className="text-[#6B726B]">No supporting memories matched this query.</p>
        ) : (
          <div className="space-y-1.5">
            {selected.map((item) => (
              <div
                key={item.memory_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#1C201C]/10 bg-[#F8F8F5] px-3 py-2"
              >
                <div className="space-y-0.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onInspectCitation(item.memory_id)}
                      className="font-mono font-semibold text-[#625BF6] hover:underline"
                    >
                      {item.memory_id}
                    </button>
                    <MemoryStatusBadge status={item.status} size="sm" />
                    <span className="font-medium text-[#1C201C]">
                      {item.entity} · {formatPropertyLabel(item.property)}: {item.value}
                    </span>
                  </div>
                  <p className="text-[11px] text-[#4B524B]">
                    Source: {item.source_name || item.source_id} · Context:{' '}
                    {formatContextSummary(item.context)}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Conflicting Evidence */}
      {conflicting.length > 0 && (
        <div>
          <p className="mb-1.5 font-semibold text-[#9F361C]">
            Conflicting Evidence ({conflicting.length})
          </p>
          <div className="space-y-1.5">
            {conflicting.map((item) => (
              <div
                key={item.memory_id}
                className="flex items-center justify-between rounded-lg border border-[#E76F51]/35 bg-orange-50 px-3 py-2 text-[#9F361C]"
              >
                <span>
                  {item.entity} · {formatPropertyLabel(item.property)}: <strong>{item.value}</strong>
                </span>
                <MemoryStatusBadge status={item.status} size="sm" />
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Dependency Paths */}
      {deps.length > 0 && (
        <div className="rounded-lg border border-[#625BF6]/20 bg-[#625BF6]/5 p-3">
          <p className="mb-1 flex items-center gap-1.5 font-semibold text-[#4338CA]">
            <GitBranch className="h-3.5 w-3.5" />
            Dependency Paths ({deps.length})
          </p>
          <ul className="space-y-0.5 text-[#1C201C]">
            {deps.map((d, i) => (
              <li key={i}>
                <strong>{d.canonical_name}</strong> (hop {d.depth} · {d.impact_note})
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Retrieval & Citation Validation Technical Details */}
      {trace && (
        <div>
          <button
            type="button"
            onClick={() => setShowTech((v) => !v)}
            className="text-[11px] font-medium text-[#6B726B] hover:text-[#1C201C]"
          >
            {showTech ? 'Hide retrieval & citation details' : 'Show retrieval & citation details'}
          </button>

          {showTech && (
            <div className="mt-2 space-y-2 rounded-lg border border-[#1C201C]/10 bg-[#F8F8F5] p-3 font-mono text-[11px] text-[#4B524B]">
              <div>
                Intent: {trace.query_intent} · Graph hits: {trace.graph_candidate_count} · Vector hits:{' '}
                {trace.vector_candidate_count} · Eligible: {trace.eligible_memory_count}
              </div>
              <div>
                Filtered out: {trace.historical_excluded_count} historical,{' '}
                {trace.context_excluded_count} context,{' '}
                {trace.rejected_or_archived_excluded_count} rejected/archived
              </div>
              <div>
                Citations verified: {res.citation_validation?.verified_ids?.length || 0} (rejected{' '}
                {res.citation_validation?.rejected_invalid_ids?.length || 0}) · Latency:{' '}
                {res.processing_time_ms} ms
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
