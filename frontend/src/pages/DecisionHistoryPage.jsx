import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Scale } from 'lucide-react';
import PageHeader from '../components/PageHeader';
import ConfidenceBreakdown from '../components/ConfidenceBreakdown';
import ConfidenceIndicator from '../components/common/ConfidenceIndicator';
import DataTable from '../components/common/DataTable';
import DecisionBadge from '../components/common/DecisionBadge';
import Drawer from '../components/common/Drawer';
import ErrorState from '../components/common/ErrorState';
import FilterBar from '../components/common/FilterBar';
import SearchInput from '../components/common/SearchInput';
import { listDecisions } from '../services/reasoningService';
import { formatDateTime } from '../utils/formatters';
import { formatErrorDetails } from '../utils/phase6Helpers';

const OPERATIONS = ['ADD', 'UPDATE', 'MERGE', 'COEXIST', 'REPLACE', 'REJECT', 'DISPUTE', 'FLAG'];
const CONFLICT_TYPES = [
  'NO_CONFLICT',
  'SEMANTIC_DUPLICATE',
  'TEMPORAL_UPDATE',
  'TEMPORAL_OVERLAP',
  'CONTEXT_DIFFERENCE',
  'DIRECT_CONTRADICTION',
  'SOURCE_DISAGREEMENT',
  'NEGATION_CONFLICT',
  'PARTIAL_INFORMATION',
  'AMBIGUOUS_ENTITY',
  'AMBIGUOUS_CONTEXT',
  'INSUFFICIENT_EVIDENCE',
];

export default function DecisionHistoryPage() {
  const [decisions, setDecisions] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedDecision, setSelectedDecision] = useState(null);

  const [actionFilter, setActionFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [conflictTypeFilter, setConflictTypeFilter] = useState('');
  const [entityQuery, setEntityQuery] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [page, setPage] = useState(1);
  const pageSize = 20;

  const loadDecisions = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = {
        limit: pageSize,
        offset: (page - 1) * pageSize,
      };
      if (actionFilter) params.action = actionFilter;
      if (statusFilter) params.execution_status = statusFilter;
      if (conflictTypeFilter) params.conflict_type = conflictTypeFilter;
      if (entityQuery.trim()) params.entity = entityQuery.trim();
      if (dateFrom) params.date_from = dateFrom;
      if (dateTo) params.date_to = dateTo;

      const res = await listDecisions(params);
      setDecisions(Array.isArray(res?.items) ? res.items : []);
      setTotal(Number(res?.total || 0));
    } catch (err) {
      setError(formatErrorDetails(err, 'Failed to load decision audit log.'));
      setDecisions([]);
    } finally {
      setLoading(false);
    }
  }, [page, actionFilter, statusFilter, conflictTypeFilter, entityQuery, dateFrom, dateTo]);

  useEffect(() => {
    loadDecisions();
  }, [loadDecisions]);

  const hasFilters = Boolean(
    actionFilter || statusFilter || conflictTypeFilter || entityQuery || dateFrom || dateTo
  );

  const resetFilters = () => {
    setActionFilter('');
    setStatusFilter('');
    setConflictTypeFilter('');
    setEntityQuery('');
    setDateFrom('');
    setDateTo('');
    setPage(1);
  };

  const columns = [
    {
      key: 'decision_id',
      label: 'Decision ID',
      render: (row) => (
        <span className="font-mono text-xs font-medium text-cyan-300">{row.decision_id}</span>
      ),
    },
    {
      key: 'entity',
      label: 'Entity / Claim',
      render: (row) => {
        const inc = row.incoming_memory || {};
        return (
          <div className="max-w-[260px]">
            <p className="truncate font-medium text-white">{inc.entity || 'Unspecified Entity'}</p>
            <p className="truncate text-[11px] text-slate-400">
              {inc.property || 'fact'}: {inc.value || '—'}
            </p>
          </div>
        );
      },
    },
    {
      key: 'recommended_action',
      label: 'Recommended',
      render: (row) => <DecisionBadge action={row.recommended_action} size="sm" />,
    },
    {
      key: 'selected_action',
      label: 'Executed Action',
      render: (row) =>
        row.selected_action ? (
          <DecisionBadge action={row.selected_action} size="sm" />
        ) : (
          <span className="text-slate-500">Pending</span>
        ),
    },
    {
      key: 'conflict_type',
      label: 'Classification',
      render: (row) => (
        <span className="rounded border border-[#253247] bg-[#080f1e] px-2 py-0.5 font-mono text-[11px] text-slate-300">
          {row.conflict_type}
        </span>
      ),
    },
    {
      key: 'confidence',
      label: 'Evidence Strength',
      render: (row) => (
        <ConfidenceIndicator
          score={row.confidence?.confidence_score}
          band={row.confidence?.strength_band}
          compact
        />
      ),
    },
    {
      key: 'execution_status',
      label: 'Status',
      render: (row) => (
        <span
          className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium capitalize ${
            row.execution_status === 'applied'
              ? 'bg-emerald-500/15 text-emerald-300'
              : row.execution_status === 'rejected'
              ? 'bg-rose-500/15 text-rose-300'
              : 'bg-amber-500/15 text-amber-300'
          }`}
        >
          {row.execution_status}
        </span>
      ),
    },
    {
      key: 'created_at',
      label: 'Timestamp',
      render: (row) => (
        <span className="whitespace-nowrap font-mono text-[11px] text-slate-400">
          {formatDateTime(row.created_at || row.executed_at)}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Decision History & Audit Log"
        subtitle="Inspect every persisted Phase 4 MemoryDecision node, heuristic confidence breakdown, conflict classification, and resulting memories."
        badge={
          <span className="inline-flex items-center gap-1.5 rounded-full border border-purple-500/35 bg-purple-500/15 px-3 py-1 text-xs font-medium text-purple-200">
            <Scale className="h-3.5 w-3.5" aria-hidden="true" />
            {total} Persisted Decisions
          </span>
        }
        actions={
          <Link
            to="/conflicts"
            className="rounded-lg border border-[#253247] bg-[#111d30] px-3.5 py-2 text-xs font-medium text-slate-200 hover:border-cyan-500/40"
          >
            Open Conflict Center →
          </Link>
        }
      />

      <FilterBar hasActiveFilters={hasFilters} onReset={resetFilters}>
        <SearchInput
          value={entityQuery}
          onDebouncedChange={(val) => {
            setEntityQuery(val);
            setPage(1);
          }}
          placeholder="Filter by entity or rationale..."
          ariaLabel="Filter decisions by entity"
          className="w-full sm:w-56"
        />

        <select
          value={actionFilter}
          onChange={(e) => {
            setActionFilter(e.target.value);
            setPage(1);
          }}
          aria-label="Filter by decision action"
          className="rounded-lg border border-[#253247] bg-[#080f1e] px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
        >
          <option value="">All Actions</option>
          {OPERATIONS.map((op) => (
            <option key={op} value={op}>
              {op}
            </option>
          ))}
        </select>

        <select
          value={conflictTypeFilter}
          onChange={(e) => {
            setConflictTypeFilter(e.target.value);
            setPage(1);
          }}
          aria-label="Filter by conflict classification"
          className="rounded-lg border border-[#253247] bg-[#080f1e] px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
        >
          <option value="">All Classifications</option>
          {CONFLICT_TYPES.map((ct) => (
            <option key={ct} value={ct}>
              {ct}
            </option>
          ))}
        </select>

        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          aria-label="Filter by execution status"
          className="rounded-lg border border-[#253247] bg-[#080f1e] px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
        >
          <option value="">All Execution States</option>
          <option value="applied">applied</option>
          <option value="pending_review">pending_review</option>
          <option value="flagged">flagged</option>
          <option value="rejected">rejected</option>
        </select>

        <div className="flex items-center gap-1.5">
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => {
              setDateFrom(e.target.value);
              setPage(1);
            }}
            aria-label="Filter decisions from date"
            className="rounded-lg border border-[#253247] bg-[#080f1e] px-2.5 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
          />
          <span className="text-xs text-slate-500">to</span>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => {
              setDateTo(e.target.value);
              setPage(1);
            }}
            aria-label="Filter decisions to date"
            className="rounded-lg border border-[#253247] bg-[#080f1e] px-2.5 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
          />
        </div>
      </FilterBar>

      {error && (
        <ErrorState
          title="Could not load decision history"
          message={error}
          onRetry={loadDecisions}
        />
      )}

      <DataTable
        columns={columns}
        rows={decisions}
        rowKey="decision_id"
        loading={loading}
        page={page}
        pageSize={pageSize}
        total={total}
        onPageChange={setPage}
        onRowClick={(row) => setSelectedDecision(row)}
        selectedRowId={selectedDecision?.decision_id}
        emptyTitle="No recorded memory decisions"
        emptyDescription="Submit memories in Add Memory or run the Live Demo Lab to populate persistent decision audit records."
      />

      <Drawer
        open={Boolean(selectedDecision)}
        title={selectedDecision ? `Decision ${selectedDecision.decision_id}` : ''}
        subtitle={
          selectedDecision
            ? `${selectedDecision.conflict_type} · ${selectedDecision.execution_status}`
            : ''
        }
        onClose={() => setSelectedDecision(null)}
      >
        {selectedDecision && (
          <div className="space-y-5 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <DecisionBadge action={selectedDecision.recommended_action} />
              {selectedDecision.selected_action && (
                <span className="text-slate-400">
                  Executed: <DecisionBadge action={selectedDecision.selected_action} size="sm" />
                </span>
              )}
              <span className="ml-auto font-mono text-[11px] text-slate-400">
                {selectedDecision.reasoning_latency_ms} ms · policy v
                {selectedDecision.policy_version}
              </span>
            </div>

            <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4">
              <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Reasoning Explanation
              </p>
              <p className="leading-relaxed text-slate-200">{selectedDecision.explanation}</p>
            </div>

            {selectedDecision.confidence && (
              <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4">
                <ConfidenceBreakdown confidence={selectedDecision.confidence} />
              </div>
            )}

            <div className="rounded-xl border border-[#253247] bg-[#111d30] p-4 space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Incoming Claim
              </p>
              <pre className="overflow-x-auto rounded-lg bg-[#080f1e] p-3 font-mono text-[11px] text-slate-300">
                {JSON.stringify(selectedDecision.incoming_memory || {}, null, 2)}
              </pre>
            </div>

            {selectedDecision.resulting_memory_ids?.length > 0 && (
              <div className="space-y-2">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Resulting Memories
                </p>
                <div className="flex flex-wrap gap-2">
                  {selectedDecision.resulting_memory_ids.map((mid) => (
                    <Link
                      key={mid}
                      to={`/explorer?memory_id=${encodeURIComponent(mid)}`}
                      className="rounded-lg border border-cyan-500/35 bg-cyan-500/10 px-2.5 py-1 font-mono text-xs text-cyan-200 hover:bg-cyan-500/20"
                    >
                      {mid}
                    </Link>
                  ))}
                </div>
              </div>
            )}

            {selectedDecision.reason_codes?.length > 0 && (
              <div className="space-y-2">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Policy Reason Codes
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {selectedDecision.reason_codes.map((code) => (
                    <span
                      key={code}
                      className="rounded border border-[#253247] bg-[#080f1e] px-2 py-0.5 font-mono text-[11px] text-slate-300"
                    >
                      {code}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Drawer>
    </div>
  );
}
