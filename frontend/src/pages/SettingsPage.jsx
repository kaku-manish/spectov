import { useEffect, useState } from 'react';
import { Cpu, Database, Lock, RefreshCw, Scale, ShieldCheck, Sparkles } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import ErrorState from '../components/common/ErrorState';
import LoadingSkeleton from '../components/common/LoadingSkeleton';
import { getRuntimeSettings } from '../services/phase6Service';
import { formatErrorDetails } from '../utils/phase6Helpers';

export default function SettingsPage({ systemState }) {
  const [runtime, setRuntime] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadSettings = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getRuntimeSettings();
      setRuntime(data);
    } catch (err) {
      setError(formatErrorDetails(err, 'Could not load runtime configuration from backend.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const health = systemState?.health;
  const reasoning = runtime?.reasoning_policy || {};
  const retrieval = runtime?.retrieval_policy || {};
  const weights = retrieval.ranking_weights || {};

  return (
    <div className="space-y-6">
      <PageHeader
        title="Runtime Configuration & Policy"
        subtitle="Read-only inspection of non-sensitive backend settings, Phase 4 reasoning thresholds, and Phase 5 retrieval ranking weights."
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#253247] bg-[#111d30] px-3 py-1 text-xs font-medium text-slate-300">
            <Lock className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
            Read-Only (Zero Secrets Exposed)
          </span>
        }
        actions={
          <button
            type="button"
            onClick={loadSettings}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#253247] bg-[#111d30] px-3.5 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/40 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            Refresh Settings
          </button>
        }
      />

      {error && (
        <ErrorState
          title="Runtime settings unavailable"
          message={error}
          onRetry={loadSettings}
        />
      )}

      {loading ? (
        <LoadingSkeleton variant="cards" rows={4} />
      ) : (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          {/* Runtime Metadata */}
          <section className="rounded-xl border border-[#253247] bg-[#111d30] p-5 space-y-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <ShieldCheck className="h-4 w-4 text-cyan-400" aria-hidden="true" />
              Application &amp; Service Connectivity
            </div>
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">Application</dt>
                <dd className="mt-1 font-medium text-white">
                  {runtime?.app_name || 'MemoryMesh'} v{runtime?.app_version || health?.version || '0.1.0'}
                </dd>
              </div>
              <div className="rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">Environment / Timezone</dt>
                <dd className="mt-1 font-mono text-slate-200">
                  {runtime?.environment || health?.environment || 'development'} ·{' '}
                  {runtime?.timezone || 'UTC'}
                </dd>
              </div>
              <div className="rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">Configured Gemini Model</dt>
                <dd className="mt-1 font-mono text-cyan-300">
                  {runtime?.gemini_model || 'gemini-3.5-flash-lite'}
                </dd>
                <dd className="mt-0.5 text-[11px] text-slate-500">
                  API Key: {runtime?.gemini_configured ? 'Configured on backend' : 'Not configured'}
                </dd>
              </div>
              <div className="rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">Neo4j &amp; Semantic Thresholds</dt>
                <dd className="mt-1 font-medium text-slate-200">
                  Neo4j: {runtime?.neo4j_configured ? 'Configured' : 'Not configured'}
                </dd>
                <dd className="mt-0.5 font-mono text-[11px] text-slate-400">
                  TopK {runtime?.semantic_top_k ?? 5} · Related{' '}
                  {runtime?.semantic_related_threshold ?? 0.45} · Strong{' '}
                  {runtime?.semantic_strong_threshold ?? 0.78}
                </dd>
              </div>
            </dl>
          </section>

          {/* Embeddings */}
          <section className="rounded-xl border border-[#253247] bg-[#111d30] p-5 space-y-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Cpu className="h-4 w-4 text-purple-400" aria-hidden="true" />
              Local Embedding &amp; Extraction Limits
            </div>
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div className="col-span-2 rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">SentenceTransformer Model</dt>
                <dd className="mt-1 font-mono text-purple-300">
                  {runtime?.embedding_model || 'sentence-transformers/all-MiniLM-L6-v2'}
                </dd>
              </div>
              <div className="rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">Vector Dimension &amp; Device</dt>
                <dd className="mt-1 font-mono text-white">
                  {runtime?.embedding_dimension ?? 384}-d ({runtime?.embedding_device || 'cpu'})
                </dd>
              </div>
              <div className="rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">Extraction Safeguards</dt>
                <dd className="mt-1 font-mono text-slate-200">
                  max {runtime?.max_extraction_input_chars ?? 4000} chars ·{' '}
                  {runtime?.max_extracted_facts ?? 12} facts
                </dd>
              </div>
            </dl>
          </section>

          {/* Phase 4 Reasoning Policy */}
          <section className="rounded-xl border border-[#253247] bg-[#111d30] p-5 space-y-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Scale className="h-4 w-4 text-emerald-400" aria-hidden="true" />
              Phase 4 Reasoning &amp; Confidence Policy
            </div>
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">Policy Version / Status</dt>
                <dd className="mt-1 font-mono text-emerald-300">
                  v{reasoning.policy_version || '1.0'} ·{' '}
                  {reasoning.reasoning_enabled ? 'Enabled' : 'Disabled'}
                </dd>
              </div>
              <div className="rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">Confidence Band Thresholds</dt>
                <dd className="mt-1 font-mono text-white">
                  High &ge; {reasoning.confidence_high_threshold ?? 0.78} · Med &ge;{' '}
                  {reasoning.confidence_medium_threshold ?? 0.5}
                </dd>
              </div>
              <div className="rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">Auto-Apply Policy</dt>
                <dd className="mt-1 font-mono text-slate-200">
                  {reasoning.auto_apply_decisions ? 'Enabled' : 'Review Required'}
                </dd>
              </div>
              <div className="rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">Dependency BFS Max Depth</dt>
                <dd className="mt-1 font-mono text-slate-200">
                  {reasoning.dependency_max_depth ?? 5} hops
                </dd>
              </div>
            </dl>
          </section>

          {/* Phase 5 Retrieval Policy */}
          <section className="rounded-xl border border-[#253247] bg-[#111d30] p-5 space-y-4">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Sparkles className="h-4 w-4 text-cyan-400" aria-hidden="true" />
              Phase 5 Hybrid Retrieval &amp; Grounded QA Policy
            </div>
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">Retrieval Budgets</dt>
                <dd className="mt-1 font-mono text-white">
                  top_k={retrieval.query_top_k ?? 8} · context={retrieval.max_context_memories ?? 10} · depth={retrieval.retrieval_graph_max_depth ?? 3}
                </dd>
              </div>
              <div className="rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400">Grounding &amp; Abstention</dt>
                <dd className="mt-1 font-mono text-slate-200">
                  General fallback: {retrieval.allow_general_knowledge_fallback ? 'On' : 'Strictly Off'}
                </dd>
              </div>
              <div className="col-span-2 rounded-lg border border-[#253247] bg-[#080f1e]/80 p-3">
                <dt className="text-slate-400 mb-1.5">Multi-Signal Ranking Weights</dt>
                <dd className="flex flex-wrap gap-2 font-mono text-[11px] text-cyan-200">
                  {Object.entries(weights).map(([k, v]) => (
                    <span key={k} className="rounded border border-[#253247] bg-[#111d30] px-2 py-0.5">
                      {k}: {v}
                    </span>
                  ))}
                </dd>
              </div>
            </dl>
          </section>
        </div>
      )}

      <div className="flex items-start gap-3 rounded-xl border border-[#253247] bg-[#0d1628] p-4 text-xs text-slate-400">
        <Database className="mt-0.5 h-4 w-4 shrink-0 text-cyan-400" aria-hidden="true" />
        <p>
          Environment secrets (<code className="text-slate-300">GEMINI_API_KEY</code>,{' '}
          <code className="text-slate-300">NEO4J_URI</code>,{' '}
          <code className="text-slate-300">NEO4J_PASSWORD</code>) are intentionally omitted from
          this API response and remain exclusively in <code className="text-slate-300">backend/.env</code>.
        </p>
      </div>
    </div>
  );
}
