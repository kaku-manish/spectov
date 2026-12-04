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
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#202420] bg-[#D5F24B] px-3 py-1 text-xs font-bold text-[#202420]">
            <Lock className="h-3.5 w-3.5" aria-hidden="true" />
            Read-Only (Zero Secrets Exposed)
          </span>
        }
        actions={
          <button
            type="button"
            onClick={loadSettings}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#202420]/25 bg-white px-4 py-2 text-xs font-bold text-[#202420] hover:bg-[#D5F24B] disabled:opacity-50"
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
        <div className="space-y-5">
          {/* Top Architecture Spec Strip */}
          <section className="atlas-card-tactile grid grid-cols-1 gap-4 p-5 sm:grid-cols-4">
            <div>
              <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                Gemini Runtime Model
              </p>
              <p className="mt-1 font-mono text-sm font-bold text-[#625BF6]">
                {runtime?.gemini_model || 'gemini-3.5-flash-lite'}
              </p>
            </div>
            <div>
              <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                CPU Embedding Vector Space
              </p>
              <p className="mt-1 font-mono text-sm font-bold text-[#202420]">
                {runtime?.embedding_dimension ?? 384}-d ({runtime?.embedding_device || 'cpu'})
              </p>
            </div>
            <div>
              <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                Reasoning Policy Version
              </p>
              <p className="mt-1 font-mono text-sm font-bold text-[#202420]">
                v{reasoning.policy_version || '1.0'} · {reasoning.reasoning_enabled ? 'Enabled' : 'Disabled'}
              </p>
            </div>
            <div>
              <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                General Fallback
              </p>
              <p className="mt-1 font-mono text-sm font-bold text-[#E76F51]">
                {retrieval.allow_general_knowledge_fallback ? 'Enabled' : 'Strictly Off'}
              </p>
            </div>
          </section>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <section className="atlas-card space-y-4 p-5">
              <div className="flex items-center gap-2 font-heading text-sm font-bold text-[#202420]">
                <ShieldCheck className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
                Application &amp; Service Connectivity
              </div>
              <dl className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">Application</dt>
                  <dd className="mt-1 font-heading font-bold text-[#202420]">
                    {runtime?.app_name || 'MemoryMesh'} v{runtime?.app_version || health?.version || '0.1.0'}
                  </dd>
                </div>
                <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">Environment / Timezone</dt>
                  <dd className="mt-1 font-mono font-medium text-[#202420]">
                    {runtime?.environment || health?.environment || 'development'} ·{' '}
                    {runtime?.timezone || 'UTC'}
                  </dd>
                </div>
                <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">Configured Gemini Model</dt>
                  <dd className="mt-1 font-mono font-bold text-[#625BF6]">
                    {runtime?.gemini_model || 'gemini-3.5-flash-lite'}
                  </dd>
                  <dd className="mt-0.5 text-[11px] text-[#5C635C]">
                    API Key: {runtime?.gemini_configured ? 'Configured on backend' : 'Not configured'}
                  </dd>
                </div>
                <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">Neo4j &amp; Semantic Thresholds</dt>
                  <dd className="mt-1 font-semibold text-[#202420]">
                    Neo4j: {runtime?.neo4j_configured ? 'Configured' : 'Not configured'}
                  </dd>
                  <dd className="mt-0.5 font-mono text-[11px] text-[#5C635C]">
                    TopK {runtime?.semantic_top_k ?? 5} · Related{' '}
                    {runtime?.semantic_related_threshold ?? 0.45} · Strong{' '}
                    {runtime?.semantic_strong_threshold ?? 0.78}
                  </dd>
                </div>
              </dl>
            </section>

            <section className="atlas-card space-y-4 p-5">
              <div className="flex items-center gap-2 font-heading text-sm font-bold text-[#202420]">
                <Cpu className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
                Local Embedding &amp; Extraction Limits
              </div>
              <dl className="grid grid-cols-2 gap-3 text-xs">
                <div className="col-span-2 rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">SentenceTransformer Model</dt>
                  <dd className="mt-1 font-mono font-bold text-[#625BF6]">
                    {runtime?.embedding_model || 'sentence-transformers/all-MiniLM-L6-v2'}
                  </dd>
                </div>
                <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">Vector Dimension &amp; Device</dt>
                  <dd className="mt-1 font-mono font-bold text-[#202420]">
                    {runtime?.embedding_dimension ?? 384}-d ({runtime?.embedding_device || 'cpu'})
                  </dd>
                </div>
                <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">Extraction Safeguards</dt>
                  <dd className="mt-1 font-mono font-medium text-[#202420]">
                    max {runtime?.max_extraction_input_chars ?? 4000} chars ·{' '}
                    {runtime?.max_extracted_facts ?? 12} facts
                  </dd>
                </div>
              </dl>
            </section>

            <section className="atlas-card space-y-4 p-5">
              <div className="flex items-center gap-2 font-heading text-sm font-bold text-[#202420]">
                <Scale className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
                Phase 4 Reasoning &amp; Confidence Policy
              </div>
              <dl className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">Policy Version / Status</dt>
                  <dd className="mt-1 font-mono font-bold text-[#202420]">
                    v{reasoning.policy_version || '1.0'} ·{' '}
                    {reasoning.reasoning_enabled ? 'Enabled' : 'Disabled'}
                  </dd>
                </div>
                <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">Confidence Band Thresholds</dt>
                  <dd className="mt-1 font-mono font-bold text-[#202420]">
                    High &ge; {reasoning.confidence_high_threshold ?? 0.78} · Med &ge;{' '}
                    {reasoning.confidence_medium_threshold ?? 0.5}
                  </dd>
                </div>
                <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">Auto-Apply Policy</dt>
                  <dd className="mt-1 font-mono font-medium text-[#202420]">
                    {reasoning.auto_apply_decisions ? 'Enabled' : 'Review Required'}
                  </dd>
                </div>
                <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">Dependency BFS Max Depth</dt>
                  <dd className="mt-1 font-mono font-medium text-[#202420]">
                    {reasoning.dependency_max_depth ?? 5} hops
                  </dd>
                </div>
              </dl>
            </section>

            <section className="atlas-card space-y-4 p-5">
              <div className="flex items-center gap-2 font-heading text-sm font-bold text-[#202420]">
                <Sparkles className="h-4 w-4 text-[#625BF6]" aria-hidden="true" />
                Phase 5 Hybrid Retrieval &amp; Grounded QA Policy
              </div>
              <dl className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">Retrieval Budgets</dt>
                  <dd className="mt-1 font-mono font-bold text-[#202420]">
                    top_k={retrieval.query_top_k ?? 8} · context={retrieval.max_context_memories ?? 10} · depth={retrieval.retrieval_graph_max_depth ?? 3}
                  </dd>
                </div>
                <div className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="text-[#5C635C]">Grounding &amp; Abstention</dt>
                  <dd className="mt-1 font-mono font-bold text-[#E76F51]">
                    General fallback: {retrieval.allow_general_knowledge_fallback ? 'On' : 'Strictly Off'}
                  </dd>
                </div>
                <div className="col-span-2 rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3">
                  <dt className="mb-1.5 text-[#5C635C]">Multi-Signal Ranking Weights</dt>
                  <dd className="flex flex-wrap gap-2 font-mono text-[11px] text-[#202420]">
                    {Object.entries(weights).map(([k, v]) => (
                      <span
                        key={k}
                        className="rounded-md border border-[#202420]/20 bg-[#D5F24B]/65 px-2.5 py-0.5 font-semibold"
                      >
                        {k}: {v}
                      </span>
                    ))}
                  </dd>
                </div>
              </dl>
            </section>
          </div>
        </div>
      )}

      <div className="flex items-start gap-3 rounded-2xl border border-[#202420]/15 bg-[#EFEFE8] p-4 text-xs text-[#4C524C]">
        <Database className="mt-0.5 h-4 w-4 shrink-0 text-[#625BF6]" aria-hidden="true" />
        <p>
          Environment secrets (<code className="font-semibold text-[#202420]">GEMINI_API_KEY</code>,{' '}
          <code className="font-semibold text-[#202420]">NEO4J_URI</code>,{' '}
          <code className="font-semibold text-[#202420]">NEO4J_PASSWORD</code>) are intentionally omitted from
          this API response and remain exclusively in <code className="font-semibold text-[#202420]">backend/.env</code>.
        </p>
      </div>
    </div>
  );
}
