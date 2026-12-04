import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Calendar,
  ChevronDown,
  ChevronUp,
  Clock,
  Eye,
  EyeOff,
  FileSearch,
  GitBranch,
  Layers,
  Loader2,
  MessageSquare,
  Plus,
  RefreshCw,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import CitationEvidenceModal from '../components/CitationEvidenceModal';
import MemoryStatusBadge from '../components/MemoryStatusBadge';
import PageHeader from '../components/PageHeader';
import { fetchEntities } from '../services/memoryService';
import {
  askQuestion,
  createConversation,
  deleteConversation,
  fetchConversation,
  listConversations,
  sendConversationMessage,
} from '../services/queryService';
import { formatContextSummary, sanitizeClientError } from '../utils/formatters';

const CONTEXT_OPTIONS = [
  { label: 'Auto-detect context', value: '' },
  { label: 'Environment: production', value: 'production' },
  { label: 'Environment: staging', value: 'staging' },
  { label: 'Environment: development', value: 'development' },
];

const ANSWER_MODE_BADGES = {
  gemini_grounded: {
    label: 'Gemini Grounded',
    cls: 'border-emerald-500/30 bg-emerald-500/15 text-emerald-300',
  },
  deterministic_fallback: {
    label: 'Deterministic Evidence Synthesis',
    cls: 'border-cyan-500/30 bg-cyan-500/15 text-cyan-300',
  },
  abstention: {
    label: 'Safe Abstention',
    cls: 'border-amber-500/30 bg-amber-500/15 text-amber-300',
  },
};

const FACTOR_LABELS = [
  { key: 'semantic_relevance', label: 'Semantic' },
  { key: 'entity_match', label: 'Entity' },
  { key: 'property_match', label: 'Property' },
  { key: 'context_match', label: 'Context' },
  { key: 'temporal_match', label: 'Temporal' },
  { key: 'evidence_strength', label: 'Strength' },
];

function buildSuggestedQuestions(entities = []) {
  const names = entities.map((e) => e.canonical_name).filter(Boolean);
  const serverDemo = names.find((n) => n.toLowerCase().includes('server demo'));
  const serverA = names.find((n) => n.toLowerCase() === 'server a');
  const primary = serverDemo || serverA || names[0] || 'Server Demo';
  const secondary =
    names.find((n) => n !== primary && n.toLowerCase().includes('postgres')) ||
    names.find((n) => n !== primary) ||
    'Postgres Primary';

  return [
    {
      label: `Current production fact (${primary})`,
      question: `What Python version does ${primary} use in production?`,
      as_of_date: '',
      context_override: '',
    },
    {
      label: `Historical comparison (${primary})`,
      question: `What Python version did ${primary} use before the upgrade?`,
      as_of_date: '2024-06-01',
      context_override: '',
    },
    {
      label: `Context isolation (staging / dev)`,
      question: `What Python version is used in staging or development for ${primary}?`,
      as_of_date: '',
      context_override: '',
    },
    {
      label: 'Conflict inspection',
      question: `Are there any unresolved conflicts or disputed memories for ${primary}?`,
      as_of_date: '',
      context_override: '',
    },
    {
      label: `Dependency impact (${secondary})`,
      question: `Which systems or applications depend on ${primary} or ${secondary}?`,
      as_of_date: '',
      context_override: '',
    },
    {
      label: 'Safe abstention check',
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
    <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-100">
      {parts.map((part, idx) => {
        const match = part.match(/^\[([A-Za-z0-9_-]+)\]$/);
        if (match && citationMap[match[1]]) {
          const memId = match[1];
          return (
            <button
              key={`${memId}-${idx}`}
              type="button"
              onClick={() => onSelectCitation(memId)}
              title={`Inspect evidence for ${memId}`}
              className="mx-0.5 inline-flex items-center rounded border border-cyan-500/40 bg-cyan-500/15 px-1.5 py-0.5 font-mono text-[11px] font-semibold text-cyan-300 transition hover:bg-cyan-500/30"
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

function CandidateCard({ item, tone = 'eligible', onInspectCitation }) {
  const borderCls =
    tone === 'conflicting'
      ? 'border-amber-500/40 bg-amber-500/5'
      : tone === 'scheduled'
      ? 'border-sky-500/40 bg-sky-500/5'
      : 'border-slate-800 bg-slate-950/70';

  const factors = item.ranking_factors || {};

  return (
    <div className={`rounded-xl border p-3 text-xs space-y-2 ${borderCls}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => onInspectCitation(item.memory_id)}
          className="font-mono text-xs font-semibold text-cyan-300 hover:underline"
        >
          {item.memory_id}
        </button>
        <div className="flex items-center gap-1.5">
          <MemoryStatusBadge status={item.status} size="sm" />
          <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-slate-300">
            Score {(item.ranking_score ?? 0).toFixed(2)}
          </span>
        </div>
      </div>

      <p className="font-medium text-white">
        {item.entity} · <span className="text-slate-300">{item.property}</span> ={' '}
        <span className="font-mono text-cyan-300">{item.value}</span>
      </p>
      <p className="text-[11px] text-slate-400 line-clamp-2">{item.raw_text}</p>

      <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-400">
        <span>{formatContextSummary(item.context)}</span>
        <span>
          via {(item.retrieval_sources || []).join(' + ') || 'hybrid'}
        </span>
      </div>

      {item.ranking_factors && (
        <div className="grid grid-cols-3 gap-1.5 pt-1">
          {FACTOR_LABELS.map(({ key, label }) => {
            const val = Number(factors[key] ?? 0);
            return (
              <div key={key} className="space-y-0.5">
                <div className="flex items-center justify-between text-[10px] text-slate-400">
                  <span>{label}</span>
                  <span className="font-mono text-slate-300">
                    {Math.round(val * 100)}%
                  </span>
                </div>
                <div className="h-1 w-full rounded-full bg-slate-800">
                  <div
                    className="h-1 rounded-full bg-cyan-400"
                    style={{ width: `${Math.min(100, Math.round(val * 100))}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function AskMemoryMeshPage() {
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState('');
  const [thread, setThread] = useState([]);
  const [responseMap, setResponseMap] = useState({});
  const [inspectedQueryId, setInspectedQueryId] = useState('');

  const [entities, setEntities] = useState([]);
  const [question, setQuestion] = useState('');
  const [asOfDate, setAsOfDate] = useState('');
  const [contextEnv, setContextEnv] = useState('');

  const [asking, setAsking] = useState(false);
  const [lastFailedPayload, setLastFailedPayload] = useState(null);
  const [error, setError] = useState(null);

  const [showInspector, setShowInspector] = useState(true);
  const [inspectorTab, setInspectorTab] = useState('evidence'); // 'evidence' | 'trace'
  const [showExcluded, setShowExcluded] = useState(false);
  const [modalMemoryId, setModalMemoryId] = useState('');

  const threadEndRef = useRef(null);

  const suggestedQuestions = useMemo(
    () => buildSuggestedQuestions(entities),
    [entities]
  );

  const inspectedResponse = useMemo(() => {
    if (inspectedQueryId && responseMap[inspectedQueryId]) {
      return responseMap[inspectedQueryId];
    }
    for (let i = thread.length - 1; i >= 0; i -= 1) {
      const msg = thread[i];
      if (msg.query_id && responseMap[msg.query_id]) {
        return responseMap[msg.query_id];
      }
    }
    return null;
  }, [inspectedQueryId, responseMap, thread]);

  async function refreshConversations() {
    try {
      const res = await listConversations();
      setConversations(res.items || []);
    } catch {
      // Keep UI functional even if conversation list empty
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
      setError(sanitizeClientError(err, 'Unable to load conversation history.'));
    }
  }

  async function handleNewConversation() {
    setError(null);
    try {
      const detail = await createConversation();
      await refreshConversations();
      setActiveConversationId(detail.conversation_id);
      setThread(detail.messages || []);
      setInspectedQueryId('');
    } catch (err) {
      setError(sanitizeClientError(err, 'Unable to create conversation session.'));
    }
  }

  async function handleDeleteConversation(convId, e) {
    e.stopPropagation();
    try {
      await deleteConversation(convId);
      if (activeConversationId === convId) {
        setActiveConversationId('');
        setThread([]);
        setInspectedQueryId('');
      }
      await refreshConversations();
    } catch (err) {
      setError(sanitizeClientError(err, 'Unable to delete conversation.'));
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
      setInspectedQueryId(res.query_id);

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
          'Ask MemoryMesh query failed. Check backend connectivity and try again.'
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
    <div className="space-y-4">
      <PageHeader
        title="Ask MemoryMesh"
        subtitle="Evidence-based, conflict-aware conversational QA grounded in the Neo4j graph and ChromaDB vector store."
        actions={
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowInspector((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/50"
            >
              {showInspector ? (
                <>
                  <EyeOff className="h-3.5 w-3.5 text-cyan-400" />
                  Hide Evidence Panel
                </>
              ) : (
                <>
                  <Eye className="h-3.5 w-3.5 text-cyan-400" />
                  Show Evidence Panel
                </>
              )}
            </button>
            <button
              type="button"
              onClick={handleNewConversation}
              className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500 px-3.5 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
            >
              <Plus className="h-3.5 w-3.5" />
              New Chat
            </button>
          </div>
        }
      />

      <div className="flex flex-col gap-4 lg:flex-row lg:items-stretch">
        {/* Left Conversation Sidebar */}
        <aside className="w-full shrink-0 rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-3.5 lg:w-64 flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Sessions ({conversations.length})
            </span>
            <button
              type="button"
              onClick={refreshConversations}
              title="Refresh sessions"
              className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-2.5 text-[11px] text-slate-400">
            Sessions are stored in local backend runtime memory (isolated from factual memory).
          </div>

          <div className="max-h-72 space-y-1.5 overflow-y-auto lg:max-h-[540px]">
            {conversations.length === 0 ? (
              <p className="rounded-xl border border-dashed border-slate-800 p-4 text-center text-xs text-slate-500">
                Start asking below to open your first conversation thread.
              </p>
            ) : (
              conversations.map((conv) => {
                const active = conv.conversation_id === activeConversationId;
                return (
                  <div
                    key={conv.conversation_id}
                    onClick={() => handleSelectConversation(conv.conversation_id)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') handleSelectConversation(conv.conversation_id);
                    }}
                    className={`group flex cursor-pointer items-start justify-between gap-2 rounded-xl border p-2.5 text-left transition ${
                      active
                        ? 'border-cyan-500/60 bg-cyan-500/10 text-white'
                        : 'border-slate-800/80 bg-slate-950/50 text-slate-300 hover:border-slate-700'
                    }`}
                  >
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-medium">{conv.title}</p>
                      <p className="mt-0.5 text-[10px] text-slate-500">
                        {conv.message_count} messages
                        {conv.active_entities?.length > 0
                          ? ` · ${conv.active_entities[0]}`
                          : ''}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => handleDeleteConversation(conv.conversation_id, e)}
                      aria-label={`Delete ${conv.title}`}
                      className="rounded p-1 text-slate-500 opacity-70 hover:bg-rose-500/20 hover:text-rose-300 group-hover:opacity-100"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                );
              })
            )}
          </div>
        </aside>

        {/* Center Main QA Thread */}
        <section className="flex min-w-0 flex-1 flex-col rounded-2xl border border-slate-800/80 bg-[#0b1120]/90">
          {/* Temporal & Context Filters */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 px-4 py-3">
            <div className="flex flex-wrap items-center gap-2">
              <label className="inline-flex items-center gap-1.5 text-xs text-slate-300">
                <Calendar className="h-3.5 w-3.5 text-cyan-400" />
                <span>As-of Date:</span>
                <input
                  type="text"
                  value={asOfDate}
                  onChange={(e) => setAsOfDate(e.target.value)}
                  placeholder="YYYY-MM-DD"
                  aria-label="As-of date filter"
                  className="w-28 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs text-white placeholder:text-slate-600 focus:border-cyan-500 focus:outline-none"
                />
              </label>

              <label className="inline-flex items-center gap-1.5 text-xs text-slate-300">
                <Layers className="h-3.5 w-3.5 text-purple-400" />
                <select
                  value={contextEnv}
                  onChange={(e) => setContextEnv(e.target.value)}
                  aria-label="Context environment override"
                  className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs text-white focus:border-cyan-500 focus:outline-none"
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
                  className="text-[11px] text-cyan-400 hover:underline"
                >
                  Reset filters
                </button>
              )}
            </div>

            <span className="text-[11px] text-slate-500">
              Read-only factual QA · Zero write mutations
            </span>
          </div>

          {/* Chat Thread */}
          <div className="flex-1 space-y-4 overflow-y-auto p-4 min-h-[380px] max-h-[560px]">
            {thread.length === 0 ? (
              <div className="space-y-4 py-4">
                <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-5 text-center space-y-2">
                  <Sparkles className="mx-auto h-7 w-7 text-cyan-400" />
                  <h3 className="text-sm font-semibold text-white">
                    Ask a Verified Question About Stored Memories
                  </h3>
                  <p className="mx-auto max-w-xl text-xs text-slate-400">
                    MemoryMesh combines Neo4j graph traversal, ChromaDB semantic retrieval,
                    temporal validity filtering, context scoping, and conflict disclosure.
                  </p>
                </div>

                <div>
                  <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Suggested Dataset Queries
                  </p>
                  <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {suggestedQuestions.map((s) => (
                      <button
                        key={s.label}
                        type="button"
                        onClick={() => {
                          if (s.as_of_date) setAsOfDate(s.as_of_date);
                          else setAsOfDate('');
                          submitQuestion(s.question, {
                            as_of_date: s.as_of_date,
                            context_override: s.context_override,
                          });
                        }}
                        className="flex flex-col items-start rounded-xl border border-slate-800 bg-slate-950/70 p-3 text-left transition hover:border-cyan-500/50 hover:bg-slate-900"
                      >
                        <span className="text-[11px] font-semibold text-cyan-300">
                          {s.label}
                        </span>
                        <span className="mt-1 text-xs text-slate-200">{s.question}</span>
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
                      <div className="max-w-2xl rounded-2xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-3 text-sm text-white">
                        <p>{msg.content}</p>
                        {(msg.as_of_date || msg.context_override) && (
                          <div className="mt-1.5 flex flex-wrap gap-2 text-[10px] text-cyan-200">
                            {msg.as_of_date && <span>As of: {msg.as_of_date}</span>}
                            {msg.context_override && (
                              <span>Context: {msg.context_override}</span>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                }

                const res = msg.response || (msg.query_id && responseMap[msg.query_id]);
                const modeInfo =
                  ANSWER_MODE_BADGES[res?.answer_mode] ||
                  ANSWER_MODE_BADGES.deterministic_fallback;
                const citations = res?.citations || [];
                const conflictNotes = res?.conflict_notes || [];
                const limitations = res?.limitations || [];
                const isInspected = res?.query_id && res.query_id === inspectedResponse?.query_id;

                return (
                  <div key={msg.message_id} className="flex justify-start">
                    <div
                      className={`w-full max-w-3xl rounded-2xl border p-4 space-y-3 ${
                        isInspected
                          ? 'border-cyan-500/40 bg-slate-950/90'
                          : 'border-slate-800 bg-slate-950/70'
                      }`}
                    >
                      {/* Assistant Header Meta */}
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span
                            className={`rounded-full border px-2 py-0.5 font-medium ${modeInfo.cls}`}
                          >
                            {modeInfo.label}
                          </span>
                          {(res?.intent || msg.intent) && (
                            <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-slate-300">
                              {res?.intent || msg.intent}
                            </span>
                          )}
                          {res?.processing_time_ms !== undefined && (
                            <span className="inline-flex items-center gap-1 font-mono text-slate-400">
                              <Clock className="h-3 w-3" />
                              {res.processing_time_ms} ms
                            </span>
                          )}
                        </div>
                        {res && (
                          <div className="flex items-center gap-3">
                            <button
                              type="button"
                              onClick={() => {
                                setInspectedQueryId(res.query_id);
                                setInspectorTab('trace');
                                setShowInspector(true);
                              }}
                              className="inline-flex items-center gap-1 text-[11px] font-medium text-purple-300 hover:underline"
                            >
                              Why This Answer
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setInspectedQueryId(res.query_id);
                                setInspectorTab('evidence');
                                setShowInspector(true);
                              }}
                              className="inline-flex items-center gap-1 text-[11px] font-medium text-cyan-400 hover:underline"
                            >
                              <FileSearch className="h-3.5 w-3.5" />
                              Inspect Evidence ({res.selected_memories?.length || 0})
                            </button>
                          </div>
                        )}
                      </div>

                      {/* Grounded Answer Body */}
                      <AnswerWithClickableCitations
                        text={msg.content}
                        citations={citations}
                        onSelectCitation={(id) => setModalMemoryId(id)}
                      />

                      {/* Clickable Citation Pills */}
                      {citations.length > 0 && (
                        <div className="space-y-1.5 border-t border-slate-800/80 pt-2.5">
                          <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                            Verified Citations (Click to inspect provenance &amp; history)
                          </span>
                          <div className="flex flex-wrap gap-1.5">
                            {citations.map((c) => (
                              <button
                                key={c.memory_id}
                                type="button"
                                onClick={() => setModalMemoryId(c.memory_id)}
                                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] text-slate-200 transition hover:border-cyan-500/60 hover:text-cyan-200"
                              >
                                <span className="font-mono font-semibold text-cyan-300">
                                  [{c.memory_id}]
                                </span>
                                <span className="truncate max-w-[210px]">
                                  {c.entity} · {c.property} = {c.value}
                                </span>
                              </button>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Conflict Disclosure */}
                      {conflictNotes.length > 0 && (
                        <div className="rounded-xl border border-amber-500/35 bg-amber-500/10 p-3 text-xs text-amber-100 space-y-1">
                          <div className="flex items-center justify-between">
                            <span className="inline-flex items-center gap-1.5 font-semibold text-amber-300">
                              <ShieldAlert className="h-4 w-4" />
                              Conflict / Disputed Claim Notice
                            </span>
                            <Link
                              to="/conflicts"
                              className="text-[11px] font-medium text-cyan-300 hover:underline"
                            >
                              Conflict Center →
                            </Link>
                          </div>
                          <ul className="list-disc pl-4 space-y-0.5 text-[11px] text-amber-100/90">
                            {conflictNotes.map((note, idx) => (
                              <li key={idx}>{note}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {/* Clarification Prompt */}
                      {res?.clarification_needed && res?.suggested_clarification && (
                        <div className="rounded-xl border border-sky-500/35 bg-sky-500/10 p-3 text-xs text-sky-200">
                          <strong>Clarification helpful:</strong> {res.suggested_clarification}
                        </div>
                      )}

                      {/* Limitations */}
                      {limitations.length > 0 && (
                        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-2.5 text-[11px] text-slate-400">
                          <span className="font-semibold text-slate-300">Limitations: </span>
                          {limitations.join(' · ')}
                        </div>
                      )}

                      {/* Historical turn summary without live cached response */}
                      {!res && msg.cited_memory_ids?.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 pt-1">
                          {msg.cited_memory_ids.map((id) => (
                            <button
                              key={id}
                              type="button"
                              onClick={() => setModalMemoryId(id)}
                              className="rounded border border-slate-700 bg-slate-900 px-2 py-0.5 font-mono text-[11px] text-cyan-300 hover:border-cyan-500"
                            >
                              [{id}]
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })
            )}

            {asking && (
              <div className="flex items-center gap-2.5 rounded-2xl border border-slate-800 bg-slate-950/60 p-4 text-xs text-slate-300">
                <Loader2 className="h-4 w-4 animate-spin text-cyan-400" />
                <span>
                  Running hybrid graph + vector retrieval, temporal/context filters, and citation checks...
                </span>
              </div>
            )}
            <div ref={threadEndRef} />
          </div>

          {/* Error + Retry */}
          {error && (
            <div className="mx-4 mb-2 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200">
              <div className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
                <span>{error}</span>
              </div>
              {lastFailedPayload && (
                <button
                  type="button"
                  onClick={() =>
                    submitQuestion(
                      lastFailedPayload.trimmed,
                      lastFailedPayload.overrides
                    )
                  }
                  className="rounded-lg border border-rose-400/40 bg-rose-500/20 px-2.5 py-1 font-medium text-white hover:bg-rose-500/30"
                >
                  Retry Query
                </button>
              )}
            </div>
          )}

          {/* Input Composer */}
          <form
            onSubmit={handleFormSubmit}
            className="border-t border-slate-800 p-4 space-y-2"
          >
            <div className="flex items-end gap-2">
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
                placeholder="Ask about current facts, historical values, staging/dev contexts, unresolved conflicts, or dependency impact..."
                aria-label="Ask MemoryMesh question input"
                className="flex-1 resize-none rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-white placeholder:text-slate-500 focus:border-cyan-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={asking || !question.trim()}
                className="inline-flex h-11 items-center gap-2 rounded-xl bg-cyan-500 px-4 text-xs font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Send className="h-4 w-4" />
                Ask
              </button>
            </div>
          </form>
        </section>

        {/* Right Evidence & Retrieval Trace Panel */}
        {showInspector && (
          <aside className="w-full shrink-0 rounded-2xl border border-slate-800/80 bg-[#0b1120]/90 p-4 xl:w-96 flex flex-col gap-3">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div>
                <h2 className="text-sm font-semibold text-white">
                  Evidence &amp; Retrieval Trace
                </h2>
                <p className="text-[11px] text-slate-400">
                  {inspectedResponse
                    ? `Query ${inspectedResponse.query_id}`
                    : 'Run a question to inspect retrieval factors'}
                </p>
              </div>
              <div className="inline-flex rounded-lg border border-slate-800 bg-slate-950 p-0.5 text-[11px]">
                <button
                  type="button"
                  onClick={() => setInspectorTab('evidence')}
                  className={`rounded-md px-2.5 py-1 font-medium ${
                    inspectorTab === 'evidence'
                      ? 'bg-cyan-500/20 text-cyan-300'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Evidence
                </button>
                <button
                  type="button"
                  onClick={() => setInspectorTab('trace')}
                  className={`rounded-md px-2.5 py-1 font-medium ${
                    inspectorTab === 'trace'
                      ? 'bg-cyan-500/20 text-cyan-300'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Why This Answer
                </button>
              </div>
            </div>

            {!inspectedResponse ? (
              <div className="rounded-xl border border-dashed border-slate-800 bg-slate-950/40 p-6 text-center text-xs text-slate-500">
                Selected memories, conflicting candidates, dependency paths, and filtering traces will appear here.
              </div>
            ) : inspectorTab === 'evidence' ? (
              <div className="max-h-[600px] space-y-3 overflow-y-auto pr-1">
                <div>
                  <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    Selected Supporting Memories ({inspectedResponse.selected_memories?.length || 0})
                  </p>
                  {inspectedResponse.selected_memories?.length ? (
                    <div className="space-y-2">
                      {inspectedResponse.selected_memories.map((item) => (
                        <CandidateCard
                          key={item.memory_id}
                          item={item}
                          tone="eligible"
                          onInspectCitation={(id) => setModalMemoryId(id)}
                        />
                      ))}
                    </div>
                  ) : (
                    <p className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-500">
                      No eligible supporting memories matched this query scope.
                    </p>
                  )}
                </div>

                {inspectedResponse.conflicting_memories?.length > 0 && (
                  <div>
                    <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-amber-300">
                      Conflicting / Disputed ({inspectedResponse.conflicting_memories.length})
                    </p>
                    <div className="space-y-2">
                      {inspectedResponse.conflicting_memories.map((item) => (
                        <CandidateCard
                          key={item.memory_id}
                          item={item}
                          tone="conflicting"
                          onInspectCitation={(id) => setModalMemoryId(id)}
                        />
                      ))}
                    </div>
                  </div>
                )}

                {inspectedResponse.scheduled_memories?.length > 0 && (
                  <div>
                    <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-sky-300">
                      Scheduled / Future Plans ({inspectedResponse.scheduled_memories.length})
                    </p>
                    <div className="space-y-2">
                      {inspectedResponse.scheduled_memories.map((item) => (
                        <CandidateCard
                          key={item.memory_id}
                          item={item}
                          tone="scheduled"
                          onInspectCitation={(id) => setModalMemoryId(id)}
                        />
                      ))}
                    </div>
                  </div>
                )}

                {inspectedResponse.dependency_paths?.length > 0 && (
                  <div className="rounded-xl border border-purple-500/30 bg-purple-500/5 p-3 text-xs space-y-1.5">
                    <div className="flex items-center gap-1.5 font-semibold text-purple-200">
                      <GitBranch className="h-3.5 w-3.5 text-purple-400" />
                      <span>Dependency Paths ({inspectedResponse.dependency_paths.length})</span>
                    </div>
                    {inspectedResponse.dependency_paths.map((dep, idx) => (
                      <div key={idx} className="text-[11px] text-slate-300">
                        <span className="font-medium text-white">{dep.canonical_name}</span>{' '}
                        <span className="text-slate-400">
                          (hop {dep.depth} · {dep.impact_note})
                        </span>
                      </div>
                    ))}
                  </div>
                )}

                {inspectedResponse.decision_explanations?.length > 0 && (
                  <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs space-y-1.5">
                    <p className="font-semibold text-slate-200">
                      Phase 4 Decision Logs ({inspectedResponse.decision_explanations.length})
                    </p>
                    {inspectedResponse.decision_explanations.map((dec) => (
                      <div
                        key={dec.decision_id}
                        className="rounded-lg border border-slate-800 bg-[#0b1120] p-2 text-[11px]"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono text-cyan-300">
                            {dec.selected_action || dec.recommended_action}
                          </span>
                          <span className="text-slate-500">{dec.decision_id}</span>
                        </div>
                        <p className="mt-1 text-slate-400">{dec.explanation}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              /* Trace Tab */
              <div className="max-h-[600px] space-y-3 overflow-y-auto pr-1 text-xs">
                {inspectedResponse.retrieval_trace && (
                  <>
                    <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3 space-y-1.5">
                      <p className="font-semibold text-slate-200">Query Parsing &amp; Scope</p>
                      <div className="space-y-1 text-[11px] text-slate-300">
                        <div>
                          <span className="text-slate-500">Intent: </span>
                          <span className="font-mono text-cyan-300">
                            {inspectedResponse.retrieval_trace.query_intent}
                          </span>
                        </div>
                        <div>
                          <span className="text-slate-500">Entities: </span>
                          <span>
                            {(inspectedResponse.retrieval_trace.entities_resolved || []).join(', ') ||
                              'none resolved'}
                          </span>
                        </div>
                        <div>
                          <span className="text-slate-500">Properties: </span>
                          <span className="font-mono">
                            {(inspectedResponse.retrieval_trace.properties_resolved || []).join(', ') ||
                              'unspecified'}
                          </span>
                        </div>
                        <div>
                          <span className="text-slate-500">Context: </span>
                          <span className="text-purple-300">
                            {formatContextSummary(inspectedResponse.retrieval_trace.context)}
                          </span>
                        </div>
                        <div>
                          <span className="text-slate-500">Temporal Scope: </span>
                          <span className="font-mono">
                            {inspectedResponse.retrieval_trace.temporal_scope?.type || 'current'}
                            {inspectedResponse.retrieval_trace.temporal_scope?.as_of
                              ? ` (${inspectedResponse.retrieval_trace.temporal_scope.as_of})`
                              : ''}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3 space-y-2">
                      <p className="font-semibold text-slate-200">Candidate Funnel &amp; Exclusions</p>
                      <div className="grid grid-cols-2 gap-2 text-[11px]">
                        <div className="rounded-lg bg-[#0b1120] p-2">
                          <span className="text-slate-500">Graph hits</span>
                          <p className="font-mono text-sm font-bold text-white">
                            {inspectedResponse.retrieval_trace.graph_candidate_count}
                          </p>
                        </div>
                        <div className="rounded-lg bg-[#0b1120] p-2">
                          <span className="text-slate-500">Vector hits</span>
                          <p className="font-mono text-sm font-bold text-white">
                            {inspectedResponse.retrieval_trace.vector_candidate_count}
                          </p>
                        </div>
                        <div className="rounded-lg bg-[#0b1120] p-2">
                          <span className="text-slate-500">Merged unique</span>
                          <p className="font-mono text-sm font-bold text-white">
                            {inspectedResponse.retrieval_trace.merged_candidate_count}
                          </p>
                        </div>
                        <div className="rounded-lg bg-[#0b1120] p-2">
                          <span className="text-slate-500">Eligible</span>
                          <p className="font-mono text-sm font-bold text-emerald-300">
                            {inspectedResponse.retrieval_trace.eligible_memory_count}
                          </p>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-1.5 pt-1 text-[10px] text-slate-400">
                        <span>
                          Historical filtered: {inspectedResponse.retrieval_trace.historical_excluded_count}
                        </span>
                        <span>·</span>
                        <span>
                          Context filtered: {inspectedResponse.retrieval_trace.context_excluded_count}
                        </span>
                        <span>·</span>
                        <span>
                          Rejected/Archived:{' '}
                          {inspectedResponse.retrieval_trace.rejected_or_archived_excluded_count}
                        </span>
                      </div>
                    </div>

                    <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3 space-y-2">
                      <p className="font-semibold text-slate-200">Execution Timings &amp; Citation Audit</p>
                      <div className="space-y-1 text-[11px] text-slate-300 font-mono">
                        <div>Retrieval: {inspectedResponse.retrieval_latency_ms} ms</div>
                        <div>Answer gen: {inspectedResponse.generation_latency_ms} ms</div>
                        <div>End-to-end: {inspectedResponse.processing_time_ms} ms</div>
                        <div>
                          Citations verified:{' '}
                          {inspectedResponse.citation_validation?.verified_ids?.length || 0} (rejected{' '}
                          {inspectedResponse.citation_validation?.rejected_invalid_ids?.length || 0})
                        </div>
                      </div>
                    </div>

                    {inspectedResponse.retrieval_trace.excluded_candidates?.length > 0 && (
                      <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3">
                        <button
                          type="button"
                          onClick={() => setShowExcluded((v) => !v)}
                          className="flex w-full items-center justify-between text-left font-semibold text-slate-200"
                        >
                          <span>
                            Excluded Candidates (
                            {inspectedResponse.retrieval_trace.excluded_candidates.length})
                          </span>
                          {showExcluded ? (
                            <ChevronUp className="h-4 w-4 text-slate-400" />
                          ) : (
                            <ChevronDown className="h-4 w-4 text-slate-400" />
                          )}
                        </button>

                        {showExcluded && (
                          <div className="mt-2 space-y-1.5">
                            {inspectedResponse.retrieval_trace.excluded_candidates.map((ex) => (
                              <div
                                key={`${ex.memory_id}-${(ex.reason_codes || []).join(',')}`}
                                className="rounded-lg border border-slate-800 bg-[#0b1120] p-2 text-[11px]"
                              >
                                <div className="flex items-center justify-between">
                                  <span className="font-mono text-amber-300">
                                    {ex.memory_id} ({ex.status})
                                  </span>
                                  <span className="text-[10px] text-slate-500">
                                    {(ex.reason_codes || []).join(', ')}
                                  </span>
                                </div>
                                <p className="mt-1 text-slate-400">{ex.reason}</p>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </>
                )}
              </div>
            )}
          </aside>
        )}
      </div>

      {/* Clickable Citation Evidence Modal */}
      {modalMemoryId && (
        <CitationEvidenceModal
          memoryId={modalMemoryId}
          onClose={() => setModalMemoryId('')}
        />
      )}
    </div>
  );
}
