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
        <span className="font-mono text-xs font-bold text-[#625BF6]">{row.decision_id}</span>
      ),
    },
    {
      key: 'entity',
      label: 'Entity / Claim',
      render: (row) => {
        const inc = row.incoming_memory || {};
        return (
          <div className="max-w-[260px]">
            <p className="truncate font-heading font-bold text-[#202420]">{inc.entity || 'Unspecified Entity'}</p>
            <p className="truncate text-[11px] text-[#5C635C]">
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
          <span className="text-[#6C726B]">Pending</span>
        ),
    },
    {
      key: 'conflict_type',
      label: 'Classification',
      render: (row) => (
        <span className="rounded border border-[#202420]/15 bg-[#EFEFE8] px-2 py-0.5 font-mono text-[11px] text-[#202420]">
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
          className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-semibold capitalize ${
            row.execution_status === 'applied'
              ? 'border-[#202420]/25 bg-[#D5F24B]/80 text-[#202420]'
              : row.execution_status === 'rejected'
              ? 'border-[#E76F51]/45 bg-[#E76F51]/14 text-[#9F361C]'
              : 'border-[#D97706]/40 bg-[#FEF3C7] text-[#78350F]'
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
        <span className="whitespace-nowrap font-mono text-[11px] text-[#5C635C]">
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
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#625BF6]/35 bg-[#625BF6]/10 px-3 py-1 text-xs font-bold text-[#3F37C9]">
            <Scale className="h-3.5 w-3.5 text-[#625BF6]" aria-hidden="true" />
            {total} Persisted Decisions
          </span>
        }
        actions={
          <Link
            to="/conflicts"
            className="rounded-xl border border-[#202420]/25 bg-white px-3.5 py-2 text-xs font-semibold text-[#202420] hover:bg-[#D5F24B]"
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
          className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs font-medium text-[#202420] focus:border-[#625BF6] focus:outline-none"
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
          className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs font-medium text-[#202420] focus:border-[#625BF6] focus:outline-none"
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
          className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-3 py-2 text-xs font-medium text-[#202420] focus:border-[#625BF6] focus:outline-none"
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
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-2.5 py-2 text-xs text-[#202420] focus:border-[#625BF6] focus:outline-none"
          />
          <span className="text-xs text-[#5C635C]">to</span>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => {
              setDateTo(e.target.value);
              setPage(1);
            }}
            aria-label="Filter decisions to date"
            className="rounded-xl border border-[#202420]/20 bg-[#F7F7F2] px-2.5 py-2 text-xs text-[#202420] focus:border-[#625BF6] focus:outline-none"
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
                <span className="text-[#4C524C]">
                  Executed: <DecisionBadge action={selectedDecision.selected_action} size="sm" />
                </span>
              )}
              <span className="ml-auto font-mono text-[11px] text-[#5C635C]">
                {selectedDecision.reasoning_latency_ms} ms · policy v
                {selectedDecision.policy_version}
              </span>
            </div>

            <div className="atlas-card p-4">
              <p className="mb-1 font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                Reasoning Explanation
              </p>
              <p className="leading-relaxed text-[#202420]">{selectedDecision.explanation}</p>
            </div>

            {selectedDecision.confidence && (
              <div className="atlas-card p-4">
                <ConfidenceBreakdown confidence={selectedDecision.confidence} />
              </div>
            )}

            <div className="atlas-card space-y-2 p-4">
              <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                Incoming Claim
              </p>
              <pre className="overflow-x-auto rounded-xl border border-[#202420]/10 bg-[#EFEFE8] p-3 font-mono text-[11px] text-[#202420]">
                {JSON.stringify(selectedDecision.incoming_memory || {}, null, 2)}
              </pre>
            </div>

            {selectedDecision.resulting_memory_ids?.length > 0 && (
              <div className="space-y-2">
                <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                  Resulting Memories
                </p>
                <div className="flex flex-wrap gap-2">
                  {selectedDecision.resulting_memory_ids.map((mid) => (
                    <Link
                      key={mid}
                      to={`/explorer?memory_id=${encodeURIComponent(mid)}`}
                      className="rounded-lg border border-[#202420]/25 bg-[#D5F24B] px-2.5 py-1 font-mono text-xs font-semibold text-[#202420]"
                    >
                      {mid}
                    </Link>
                  ))}
                </div>
              </div>
            )}

            {selectedDecision.reason_codes?.length > 0 && (
              <div className="space-y-2">
                <p className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C635C]">
                  Policy Reason Codes
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {selectedDecision.reason_codes.map((code) => (
                    <span
                      key={code}
                      className="rounded border border-[#202420]/15 bg-white px-2 py-0.5 font-mono text-[11px] text-[#202420]"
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
