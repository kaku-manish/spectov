import { useCallback, useEffect, useState } from 'react';
import ConfidenceBreakdown from '../ConfidenceBreakdown';
import ConfidenceIndicator from '../common/ConfidenceIndicator';
import DataTable from '../common/DataTable';
import DecisionBadge from '../common/DecisionBadge';
import Drawer from '../common/Drawer';
import ErrorState from '../common/ErrorState';
import FilterBar from '../common/FilterBar';
import SearchInput from '../common/SearchInput';
import { listDecisions } from '../../services/reasoningService';
import { formatDateTime, formatPropertyLabel } from '../../utils/formatters';
import { formatErrorDetails } from '../../utils/phase6Helpers';

const OPERATIONS = ['ADD', 'UPDATE', 'MERGE', 'COEXIST', 'REPLACE', 'REJECT', 'DISPUTE', 'FLAG'];

export default function ExplorerDecisionsTab({ onOpenMemory }) {
  const [decisions, setDecisions] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedDecision, setSelectedDecision] = useState(null);

  const [actionFilter, setActionFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [entityQuery, setEntityQuery] = useState('');
  const [page, setPage] = useState(1);
  const pageSize = 15;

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
      if (entityQuery.trim()) params.entity = entityQuery.trim();

      const res = await listDecisions(params);
      setDecisions(Array.isArray(res?.items) ? res.items : []);
      setTotal(Number(res?.total || 0));
    } catch (err) {
      setError(formatErrorDetails(err, 'Unable to load decision history.'));
      setDecisions([]);
    } finally {
      setLoading(false);
    }
  }, [page, actionFilter, statusFilter, entityQuery]);

  useEffect(() => {
    loadDecisions();
  }, [loadDecisions]);

  const hasFilters = Boolean(actionFilter || statusFilter || entityQuery);

  const columns = [
    {
      key: 'entity',
      label: 'Memory Claim',
      render: (row) => {
        const inc = row.incoming_memory || {};
        return (
          <div className="max-w-[260px]">
            <p className="truncate font-heading font-semibold text-[#1C201C]">
              {inc.entity || 'Unspecified'}
            </p>
            <p className="truncate text-[11px] text-[#6B726B]">
              {formatPropertyLabel(inc.property)}: {inc.value || '—'}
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
      label: 'Applied',
      render: (row) =>
        row.selected_action ? (
          <DecisionBadge action={row.selected_action} size="sm" />
        ) : (
          <span className="text-[#6B726B]">Pending</span>
        ),
    },
    {
      key: 'conflict_type',
      label: 'Reason Category',
      render: (row) => (
        <span className="rounded-md bg-[#F2F2ED] px-2 py-0.5 text-[11px] font-medium text-[#4B524B]">
          {String(row.conflict_type || '').toLowerCase().replace(/_/g, ' ')}
        </span>
      ),
    },
    {
      key: 'confidence',
      label: 'Confidence',
      render: (row) => (
        <ConfidenceIndicator
          score={row.confidence?.confidence_score}
          band={row.confidence?.strength_band}
          compact
        />
      ),
    },
    {
      key: 'created_at',
      label: 'When',
      render: (row) => (
        <span className="whitespace-nowrap font-mono text-[11px] text-[#6B726B]">
          {formatDateTime(row.created_at || row.executed_at)}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <FilterBar
        hasActiveFilters={hasFilters}
        onReset={() => {
          setActionFilter('');
          setStatusFilter('');
          setEntityQuery('');
          setPage(1);
        }}
      >
        <SearchInput
          value={entityQuery}
          onDebouncedChange={(val) => {
            setEntityQuery(val);
            setPage(1);
          }}
          placeholder="Filter by entity or explanation..."
          ariaLabel="Filter decisions by entity"
          className="w-full sm:w-64"
        />
        <select
          value={actionFilter}
          onChange={(e) => {
            setActionFilter(e.target.value);
            setPage(1);
          }}
          aria-label="Filter by decision operation"
          className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs font-medium text-[#1C201C]"
        >
          <option value="">All Operations</option>
          {OPERATIONS.map((op) => (
            <option key={op} value={op}>
              {op}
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
          className="rounded-xl border border-[#1C201C]/15 bg-[#F8F8F5] px-3 py-2 text-xs font-medium text-[#1C201C]"
        >
          <option value="">All States</option>
          <option value="applied">Applied</option>
          <option value="pending_review">Pending Review</option>
          <option value="flagged">Flagged</option>
          <option value="rejected">Rejected</option>
        </select>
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
        emptyDescription="Add memories via Add Memory to view decision history and explanations."
      />

      <Drawer
        open={Boolean(selectedDecision)}
        title={selectedDecision ? `Decision ${selectedDecision.decision_id}` : ''}
        subtitle={
          selectedDecision
            ? `${String(selectedDecision.conflict_type || '').replace(/_/g, ' ')} · ${selectedDecision.execution_status}`
            : ''
        }
        onClose={() => setSelectedDecision(null)}
      >
        {selectedDecision && (
          <div className="space-y-4 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <DecisionBadge action={selectedDecision.recommended_action} showSummary />
              {selectedDecision.selected_action &&
                selectedDecision.selected_action !== selectedDecision.recommended_action && (
                  <span className="text-[#4B524B]">
                    Applied: <DecisionBadge action={selectedDecision.selected_action} size="sm" />
                  </span>
                )}
            </div>

            <div className="mm-card p-4">
              <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
                Explanation
              </p>
              <p className="leading-relaxed text-[#1C201C]">{selectedDecision.explanation}</p>
            </div>

            {selectedDecision.confidence && (
              <ConfidenceBreakdown confidence={selectedDecision.confidence} />
            )}

            {selectedDecision.resulting_memory_ids?.length > 0 && (
              <div className="space-y-2">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B726B]">
                  Resulting Memories
                </p>
                <div className="flex flex-wrap gap-2">
                  {selectedDecision.resulting_memory_ids.map((mid) => (
                    <button
                      key={mid}
                      type="button"
                      onClick={() => {
                        setSelectedDecision(null);
                        onOpenMemory?.(mid);
                      }}
                      className="rounded-lg border border-[#625BF6]/30 bg-[#625BF6]/10 px-2.5 py-1 font-mono text-xs font-semibold text-[#4338CA] hover:bg-[#625BF6] hover:text-white"
                    >
                      {mid}
                    </button>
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
