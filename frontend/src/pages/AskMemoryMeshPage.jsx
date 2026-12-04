import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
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
  Plus,
  RefreshCw,
  Send,
  ShieldAlert,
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
    cls: 'border-[#202420]/30 bg-[#D5F24B] text-[#202420] font-bold',
  },
  deterministic_fallback: {
    label: 'Deterministic Evidence Synthesis',
    cls: 'border-[#625BF6]/35 bg-[#EEF0FF] text-[#3F37C9] font-semibold',
  },
  abstention: {
    label: 'Safe Abstention',
    cls: 'border-[#E76F51]/45 bg-[#FDF0EC] text-[#9F361C] font-semibold',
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
    <p className="whitespace-pre-wrap text-sm leading-relaxed text-[#202420]">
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
              className="mx-0.5 inline-flex items-center rounded-md border border-[#625BF6]/40 bg-[#EEF0FF] px-1.5 py-0.5 font-mono text-[11px] font-bold text-[#3F37C9] transition hover:border-[#202420] hover:bg-[#D5F24B] hover:text-[#202420]"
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
      ? 'border-[#E76F51]/50 bg-[#FDF0EC]'
      : tone === 'scheduled'
      ? 'border-[#625BF6]/40 bg-[#EEF0FF]'
      : 'border-[#202420]/15 bg-[#F7F7F2]';

  const factors = item.ranking_factors || {};

  return (
    <div className={`space-y-2 rounded-xl border p-3 text-xs ${borderCls}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => onInspectCitation(item.memory_id)}
          className="font-mono text-xs font-bold text-[#625BF6] hover:underline"
        >
          {item.memory_id}
        </button>
        <div className="flex items-center gap-1.5">
          <MemoryStatusBadge status={item.status} size="sm" />
          <span className="rounded border border-[#202420]/15 bg-white px-1.5 py-0.5 font-mono text-[10px] font-semibold text-[#202420]">
            Score {(item.ranking_score ?? 0).toFixed(2)}
          </span>
        </div>
      </div>

      <p className="font-heading font-bold text-[#202420]">
        {item.entity} · <span className="font-medium text-[#5C635C]">{item.property}</span> ={' '}
        <span className="font-mono text-[#625BF6]">{item.value}</span>
      </p>
      <p className="line-clamp-2 text-[11px] text-[#4C524C]">{item.raw_text}</p>

      <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-[#5C635C]">
        <span className="font-mono">{formatContextSummary(item.context)}</span>
        <span className="font-mono">
          via {(item.retrieval_sources || []).join(' + ') || 'hybrid'}
        </span>
      </div>

      {item.ranking_factors && (
        <div className="grid grid-cols-3 gap-1.5 pt-1">
          {FACTOR_LABELS.map(({ key, label }) => {
            const val = Number(factors[key] ?? 0);
            return (
              <div key={key} className="space-y-0.5">
                <div className="flex items-center justify-between text-[10px] text-[#5C635C]">
                  <span>{label}</span>
                  <span className="font-mono font-semibold text-[#202420]">
                    {Math.round(val * 100)}%
                  </span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-[#E6E6DE]">
                  <div
                    className="h-1.5 rounded-full bg-[#625BF6]"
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
  const [inspectorTab, setInspectorTab] = useState('evidence');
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
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#202420]/25 bg-white px-3.5 py-2 text-xs font-semibold text-[#202420] hover:bg-[#EFEFE8]"
            >
              {showInspector ? (
                <>
                  <EyeOff className="h-3.5 w-3.5 text-[#625BF6]" />
                  Hide Evidence Panel
                </>
              ) : (
                <>
                  <Eye className="h-3.5 w-3.5 text-[#625BF6]" />
                  Show Evidence Panel
                </>
              )}
            </button>
            <button
              type="button"
              onClick={handleNewConversation}
              className="atlas-pill-lime inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold"
            >
              <Plus className="h-3.5 w-3.5" />
              New Chat
            </button>
          </div>
        }
      />

      {/* Horizontal Session Rail (Replaces legacy 3rd vertical sidebar column) */}
      <div className="atlas-card flex flex-wrap items-center justify-between gap-2 px-4 py-2.5">
        <div className="flex min-w-0 flex-1 items-center gap-2 overflow-x-auto py-0.5">
          <span className="shrink-0 font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
            Sessions ({conversations.length}):
          </span>
          {conversations.length === 0 ? (
            <span className="text-xs text-[#6C726B]">
              Local runtime session starts automatically on first question
            </span>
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
                  className={`inline-flex shrink-0 cursor-pointer items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold transition ${
                    active
                      ? 'border-[#202420] bg-[#D5F24B] text-[#202420]'
                      : 'border-[#202420]/15 bg-[#F7F7F2] text-[#4C524C] hover:bg-white hover:text-[#202420]'
                  }`}
                >
                  <span className="max-w-[160px] truncate">{conv.title}</span>
                  <span className="font-mono text-[10px] opacity-75">({conv.message_count})</span>
                  <button
                    type="button"
                    onClick={(e) => handleDeleteConversation(conv.conversation_id, e)}
                    aria-label={`Delete ${conv.title}`}
                    className="rounded-full p-0.5 text-[#5C635C] hover:bg-[#E76F51] hover:text-white"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              );
            })
          )}
        </div>
        <button
          type="button"
          onClick={refreshConversations}
          title="Refresh sessions"
          className="shrink-0 rounded-lg border border-[#202420]/15 bg-[#F7F7F2] p-1.5 text-[#5C635C] hover:bg-white hover:text-[#202420]"
        >
          <RefreshCw className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* Main Two-Pane Editorial Grounded QA Workbench */}
      <div className="flex flex-col gap-5 lg:flex-row lg:items-stretch">
        <section className="atlas-card-tactile flex min-w-0 flex-1 flex-col bg-white">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#202420]/12 bg-[#EFEFE8]/70 px-4 py-3">
            <div className="flex flex-wrap items-center gap-2">
              <label className="inline-flex items-center gap-1.5 text-xs font-medium text-[#202420]">
                <Calendar className="h-3.5 w-3.5 text-[#625BF6]" />
                <span>As-of Date:</span>
                <input
                  type="text"
                  value={asOfDate}
                  onChange={(e) => setAsOfDate(e.target.value)}
                  placeholder="YYYY-MM-DD"
                  aria-label="As-of date filter"
                  className="w-28 rounded-lg border border-[#202420]/20 bg-white px-2.5 py-1 font-mono text-xs text-[#202420] placeholder:text-[#6C726B] focus:border-[#625BF6] focus:outline-none"
                />
              </label>

              <label className="inline-flex items-center gap-1.5 text-xs text-[#202420]">
                <Layers className="h-3.5 w-3.5 text-[#625BF6]" />
                <select
                  value={contextEnv}
                  onChange={(e) => setContextEnv(e.target.value)}
                  aria-label="Context environment override"
                  className="rounded-lg border border-[#202420]/20 bg-white px-2.5 py-1 text-xs font-medium text-[#202420] focus:border-[#625BF6] focus:outline-none"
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
                  className="text-[11px] font-semibold text-[#625BF6] hover:underline"
                >
                  Reset filters
                </button>
              )}
            </div>

            <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#5C635C]">
              Read-only factual QA · Zero write mutations
            </span>
          </div>

          <div className="min-h-[380px] max-h-[560px] flex-1 space-y-4 overflow-y-auto p-4 sm:p-5">
            {thread.length === 0 ? (
              <div className="space-y-5 py-3">
                <div className="space-y-2 rounded-2xl border border-[#202420]/15 bg-[#F7F7F2] p-6 text-center">
                  <Sparkles className="mx-auto h-7 w-7 text-[#625BF6]" />
                  <h3 className="font-heading text-base font-bold text-[#202420]">
                    Ask a Verified Question About Stored Memories
                  </h3>
                  <p className="mx-auto max-w-xl text-xs text-[#4C524C]">
                    MemoryMesh combines Neo4j graph traversal, ChromaDB semantic retrieval,
                    temporal validity filtering, context scoping, and conflict disclosure.
                  </p>
                </div>

                <div>
                  <p className="mb-2.5 font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                    Suggested Dataset Queries
                  </p>
                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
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
                        className="flex flex-col items-start rounded-xl border border-[#202420]/15 bg-[#F7F7F2] p-3 text-left transition hover:border-[#202420] hover:bg-[#D5F24B]/45"
                      >
                        <span className="font-mono text-[11px] font-bold text-[#625BF6]">
                          {s.label}
                        </span>
                        <span className="mt-1 text-xs font-medium text-[#202420]">{s.question}</span>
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
                      <div className="max-w-2xl rounded-2xl border border-[#202420] bg-[#202420] px-4 py-3 text-sm text-[#F7F7F2] shadow-[2px_2px_0px_0px_#D5F24B]">
                        <p>{msg.content}</p>
                        {(msg.as_of_date || msg.context_override) && (
                          <div className="mt-1.5 flex flex-wrap gap-2 font-mono text-[10px] text-[#D5F24B]">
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
                      className={`w-full max-w-3xl space-y-3 rounded-2xl border p-4 ${
                        isInspected
                          ? 'border-[#625BF6] bg-[#F7F7F2]'
                          : 'border-[#202420]/15 bg-[#F7F7F2]'
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className={`rounded-full border px-2.5 py-0.5 ${modeInfo.cls}`}>
                            {modeInfo.label}
                          </span>
                          {(res?.intent || msg.intent) && (
                            <span className="rounded border border-[#202420]/15 bg-white px-2 py-0.5 font-mono text-[#202420]">
                              {res?.intent || msg.intent}
                            </span>
                          )}
                          {res?.processing_time_ms !== undefined && (
                            <span className="inline-flex items-center gap-1 font-mono text-[#5C635C]">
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
                              className="inline-flex items-center gap-1 text-[11px] font-bold text-[#625BF6] hover:underline"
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
                              className="inline-flex items-center gap-1 text-[11px] font-bold text-[#202420] hover:underline"
                            >
                              <FileSearch className="h-3.5 w-3.5 text-[#625BF6]" />
                              Inspect Evidence ({res.selected_memories?.length || 0})
                            </button>
                          </div>
                        )}
                      </div>

                      <AnswerWithClickableCitations
                        text={msg.content}
                        citations={citations}
                        onSelectCitation={(id) => setModalMemoryId(id)}
                      />

                      {citations.length > 0 && (
                        <div className="space-y-1.5 border-t border-[#202420]/10 pt-2.5">
                          <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                            Verified Citations (Click to inspect provenance &amp; history)
                          </span>
                          <div className="flex flex-wrap gap-1.5">
                            {citations.map((c) => (
                              <button
                                key={c.memory_id}
                                type="button"
                                onClick={() => setModalMemoryId(c.memory_id)}
                                className="inline-flex items-center gap-1.5 rounded-lg border border-[#202420]/20 bg-white px-2.5 py-1 text-[11px] text-[#202420] transition hover:border-[#202420] hover:bg-[#D5F24B]"
                              >
                                <span className="font-mono font-bold text-[#625BF6]">
                                  [{c.memory_id}]
                                </span>
                                <span className="max-w-[210px] truncate font-medium">
                                  {c.entity} · {c.property} = {c.value}
                                </span>
                              </button>
                            ))}
                          </div>
                        </div>
                      )}

                      {conflictNotes.length > 0 && (
                        <div className="space-y-1 rounded-xl border border-[#E76F51]/50 bg-[#FDF0EC] p-3 text-xs text-[#8C2D15]">
                          <div className="flex items-center justify-between">
                            <span className="inline-flex items-center gap-1.5 font-bold text-[#9F361C]">
                              <ShieldAlert className="h-4 w-4 text-[#E76F51]" />
                              Conflict / Disputed Claim Notice
                            </span>
                            <Link
                              to="/conflicts"
                              className="text-[11px] font-semibold text-[#625BF6] hover:underline"
                            >
                              Conflict Center →
                            </Link>
                          </div>
                          <ul className="list-disc space-y-0.5 pl-4 text-[11px]">
                            {conflictNotes.map((note, idx) => (
                              <li key={idx}>{note}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {res?.clarification_needed && res?.suggested_clarification && (
                        <div className="rounded-xl border border-[#625BF6]/35 bg-[#EEF0FF] p-3 text-xs text-[#2E27A6]">
                          <strong>Clarification helpful:</strong> {res.suggested_clarification}
                        </div>
                      )}

                      {limitations.length > 0 && (
                        <div className="rounded-xl border border-[#202420]/12 bg-white p-2.5 text-[11px] text-[#5C635C]">
                          <span className="font-semibold text-[#202420]">Limitations: </span>
                          {limitations.join(' · ')}
                        </div>
                      )}

                      {!res && msg.cited_memory_ids?.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 pt-1">
                          {msg.cited_memory_ids.map((id) => (
                            <button
                              key={id}
                              type="button"
                              onClick={() => setModalMemoryId(id)}
                              className="rounded border border-[#625BF6]/35 bg-[#EEF0FF] px-2 py-0.5 font-mono text-[11px] font-bold text-[#3F37C9] hover:bg-[#D5F24B] hover:text-[#202420]"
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
              <div className="flex items-center gap-2.5 rounded-2xl border border-[#625BF6]/35 bg-[#EEF0FF] p-4 text-xs font-medium text-[#3F37C9]">
                <Loader2 className="h-4 w-4 animate-spin text-[#625BF6]" />
                <span>
                  Running hybrid graph + vector retrieval, temporal/context filters, and citation checks...
                </span>
              </div>
            )}
            <div ref={threadEndRef} />
          </div>

          {error && (
            <div className="mx-4 mb-2 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E76F51]/50 bg-[#FDF0EC] px-3.5 py-2.5 text-xs text-[#8C2D15]">
              <div className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4 shrink-0 text-[#E76F51]" />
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
                  className="rounded-lg border border-[#E76F51] bg-white px-2.5 py-1 font-semibold text-[#9F361C] hover:bg-[#E76F51] hover:text-white"
                >
                  Retry Query
                </button>
              )}
            </div>
          )}

          <form
            onSubmit={handleFormSubmit}
            className="space-y-2 border-t border-[#202420]/12 bg-[#F7F7F2] p-4"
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
                className="flex-1 resize-none rounded-xl border border-[#202420]/20 bg-white px-3.5 py-2.5 text-sm text-[#202420] placeholder:text-[#6C726B] focus:border-[#625BF6] focus:outline-none"
              />
              <button
                type="submit"
                disabled={asking || !question.trim()}
                className="atlas-pill-lime inline-flex h-11 items-center gap-2 rounded-xl px-5 text-xs font-bold disabled:cursor-not-allowed disabled:opacity-50"
              >
                <Send className="h-4 w-4" />
                Ask
              </button>
            </div>
          </form>
        </section>

        {showInspector && (
          <aside className="atlas-card flex w-full shrink-0 flex-col gap-3 p-4 lg:w-96">
            <div className="flex items-center justify-between border-b border-[#202420]/12 pb-3">
              <div>
                <h2 className="font-heading text-sm font-bold text-[#202420]">
                  Evidence &amp; Retrieval Trace
                </h2>
                <p className="font-mono text-[11px] text-[#5C635C]">
                  {inspectedResponse
                    ? `Query ${inspectedResponse.query_id}`
                    : 'Run a question to inspect retrieval factors'}
                </p>
              </div>
              <div className="inline-flex rounded-xl border border-[#202420]/15 bg-[#EFEFE8] p-0.5 text-[11px] font-bold">
                <button
                  type="button"
                  onClick={() => setInspectorTab('evidence')}
                  className={`rounded-lg px-2.5 py-1 ${
                    inspectorTab === 'evidence'
                      ? 'bg-[#D5F24B] text-[#202420]'
                      : 'text-[#5C635C] hover:text-[#202420]'
                  }`}
                >
                  Evidence
                </button>
                <button
                  type="button"
                  onClick={() => setInspectorTab('trace')}
                  className={`rounded-lg px-2.5 py-1 ${
                    inspectorTab === 'trace'
                      ? 'bg-[#625BF6] text-white'
                      : 'text-[#5C635C] hover:text-[#202420]'
                  }`}
                >
                  Why This Answer
                </button>
              </div>
            </div>

            {!inspectedResponse ? (
              <div className="rounded-xl border border-dashed border-[#202420]/20 bg-[#F7F7F2] p-6 text-center text-xs text-[#5C635C]">
                Selected memories, conflicting candidates, dependency paths, and filtering traces will appear here.
              </div>
            ) : inspectorTab === 'evidence' ? (
              <div className="max-h-[600px] space-y-3 overflow-y-auto pr-1">
                <div>
                  <p className="mb-1.5 font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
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
                    <p className="rounded-xl border border-[#202420]/15 bg-[#F7F7F2] p-3 text-xs text-[#5C635C]">
                      No eligible supporting memories matched this query scope.
                    </p>
                  )}
                </div>

                {inspectedResponse.conflicting_memories?.length > 0 && (
                  <div>
                    <p className="mb-1.5 font-mono text-[10px] font-bold uppercase tracking-wider text-[#9F361C]">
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
                    <p className="mb-1.5 font-mono text-[10px] font-bold uppercase tracking-wider text-[#3F37C9]">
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
                  <div className="space-y-1.5 rounded-xl border border-[#625BF6]/30 bg-[#EEF0FF] p-3 text-xs">
                    <div className="flex items-center gap-1.5 font-heading font-bold text-[#3F37C9]">
                      <GitBranch className="h-3.5 w-3.5 text-[#625BF6]" />
                      <span>Dependency Paths ({inspectedResponse.dependency_paths.length})</span>
                    </div>
                    {inspectedResponse.dependency_paths.map((dep, idx) => (
                      <div key={idx} className="text-[11px] text-[#202420]">
                        <span className="font-bold">{dep.canonical_name}</span>{' '}
                        <span className="text-[#5C635C]">
                          (hop {dep.depth} · {dep.impact_note})
                        </span>
                      </div>
                    ))}
                  </div>
                )}

                {inspectedResponse.decision_explanations?.length > 0 && (
                  <div className="space-y-1.5 rounded-xl border border-[#202420]/15 bg-[#F7F7F2] p-3 text-xs">
                    <p className="font-heading font-bold text-[#202420]">
                      Phase 4 Decision Logs ({inspectedResponse.decision_explanations.length})
                    </p>
                    {inspectedResponse.decision_explanations.map((dec) => (
                      <div
                        key={dec.decision_id}
                        className="rounded-lg border border-[#202420]/10 bg-white p-2 text-[11px]"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-bold text-[#625BF6]">
                            {dec.selected_action || dec.recommended_action}
                          </span>
                          <span className="font-mono text-[#5C635C]">{dec.decision_id}</span>
                        </div>
                        <p className="mt-1 text-[#4C524C]">{dec.explanation}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="max-h-[600px] space-y-3 overflow-y-auto pr-1 text-xs">
                {inspectedResponse.retrieval_trace && (
                  <>
                    <div className="space-y-1.5 rounded-xl border border-[#202420]/15 bg-[#F7F7F2] p-3">
                      <p className="font-heading font-bold text-[#202420]">Query Parsing &amp; Scope</p>
                      <div className="space-y-1 text-[11px] text-[#3A3F3A]">
                        <div>
                          <span className="text-[#5C635C]">Intent: </span>
                          <span className="font-mono font-bold text-[#625BF6]">
                            {inspectedResponse.retrieval_trace.query_intent}
                          </span>
                        </div>
                        <div>
                          <span className="text-[#5C635C]">Entities: </span>
                          <span>
                            {(inspectedResponse.retrieval_trace.entities_resolved || []).join(', ') ||
                              'none resolved'}
                          </span>
                        </div>
                        <div>
                          <span className="text-[#5C635C]">Properties: </span>
                          <span className="font-mono">
                            {(inspectedResponse.retrieval_trace.properties_resolved || []).join(', ') ||
                              'unspecified'}
                          </span>
                        </div>
                        <div>
                          <span className="text-[#5C635C]">Context: </span>
                          <span className="font-mono font-semibold text-[#625BF6]">
                            {formatContextSummary(inspectedResponse.retrieval_trace.context)}
                          </span>
                        </div>
                        <div>
                          <span className="text-[#5C635C]">Temporal Scope: </span>
                          <span className="font-mono">
                            {inspectedResponse.retrieval_trace.temporal_scope?.type || 'current'}
                            {inspectedResponse.retrieval_trace.temporal_scope?.as_of
                              ? ` (${inspectedResponse.retrieval_trace.temporal_scope.as_of})`
                              : ''}
                          </span>
                        </div>
                      </div>
                    </div>

                    <div className="space-y-2 rounded-xl border border-[#202420]/15 bg-[#F7F7F2] p-3">
                      <p className="font-heading font-bold text-[#202420]">Candidate Funnel &amp; Exclusions</p>
                      <div className="grid grid-cols-2 gap-2 text-[11px]">
                        <div className="rounded-lg border border-[#202420]/10 bg-white p-2">
                          <span className="text-[#5C635C]">Graph hits</span>
                          <p className="font-heading text-sm font-bold text-[#202420]">
                            {inspectedResponse.retrieval_trace.graph_candidate_count}
                          </p>
                        </div>
                        <div className="rounded-lg border border-[#202420]/10 bg-white p-2">
                          <span className="text-[#5C635C]">Vector hits</span>
                          <p className="font-heading text-sm font-bold text-[#202420]">
                            {inspectedResponse.retrieval_trace.vector_candidate_count}
                          </p>
                        </div>
                        <div className="rounded-lg border border-[#202420]/10 bg-white p-2">
                          <span className="text-[#5C635C]">Merged unique</span>
                          <p className="font-heading text-sm font-bold text-[#202420]">
                            {inspectedResponse.retrieval_trace.merged_candidate_count}
                          </p>
                        </div>
                        <div className="rounded-lg border border-[#202420]/20 bg-[#D5F24B]/70 p-2">
                          <span className="font-semibold text-[#202420]">Eligible</span>
                          <p className="font-heading text-sm font-bold text-[#202420]">
                            {inspectedResponse.retrieval_trace.eligible_memory_count}
                          </p>
                        </div>
                      </div>
                      <div className="flex flex-wrap gap-1.5 pt-1 text-[10px] text-[#5C635C]">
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

                    <div className="space-y-2 rounded-xl border border-[#202420]/15 bg-[#F7F7F2] p-3">
                      <p className="font-heading font-bold text-[#202420]">Execution Timings &amp; Citation Audit</p>
                      <div className="space-y-1 font-mono text-[11px] text-[#3A3F3A]">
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
                      <div className="rounded-xl border border-[#202420]/15 bg-[#F7F7F2] p-3">
                        <button
                          type="button"
                          onClick={() => setShowExcluded((v) => !v)}
                          className="flex w-full items-center justify-between text-left font-heading font-bold text-[#202420]"
                        >
                          <span>
                            Excluded Candidates (
                            {inspectedResponse.retrieval_trace.excluded_candidates.length})
                          </span>
                          {showExcluded ? (
                            <ChevronUp className="h-4 w-4 text-[#5C635C]" />
                          ) : (
                            <ChevronDown className="h-4 w-4 text-[#5C635C]" />
                          )}
                        </button>

                        {showExcluded && (
                          <div className="mt-2 space-y-1.5">
                            {inspectedResponse.retrieval_trace.excluded_candidates.map((ex) => (
                              <div
                                key={`${ex.memory_id}-${(ex.reason_codes || []).join(',')}`}
                                className="rounded-xl border border-[#E76F51]/35 bg-white p-2.5 text-[11px]"
                              >
                                <div className="flex items-center justify-between">
                                  <span className="font-mono font-bold text-[#9F361C]">
                                    {ex.memory_id} ({ex.status})
                                  </span>
                                  <span className="font-mono text-[10px] text-[#5C635C]">
                                    {(ex.reason_codes || []).join(', ')}
                                  </span>
                                </div>
                                <p className="mt-1 text-[#4C524C]">{ex.reason}</p>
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

      {modalMemoryId && (
        <CitationEvidenceModal
          memoryId={modalMemoryId}
          onClose={() => setModalMemoryId('')}
        />
      )}
    </div>
  );
}
