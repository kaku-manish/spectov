import { ArrowDown, ArrowUp, ArrowUpDown, ChevronLeft, ChevronRight } from 'lucide-react';
import EmptyState from './EmptyState';
import LoadingSkeleton from './LoadingSkeleton';

export default function DataTable({
  columns,
  rows,
  rowKey,
  loading = false,
  sortKey = null,
  sortDir = 'desc',
  onSort = null,
  page = 1,
  pageSize = 20,
  total = 0,
  onPageChange = null,
  onRowClick = null,
  selectedRowId = null,
  emptyTitle = 'No matching rows',
  emptyDescription = 'Adjust filters or create records to populate this table.',
}) {
  if (loading) {
    return <LoadingSkeleton rows={5} />;
  }

  if (!rows || rows.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  }

  const totalPages = Math.max(1, Math.ceil((total || rows.length) / pageSize));
  const showPagination = Boolean(onPageChange) && (total || rows.length) > pageSize;

  return (
    <div className="overflow-hidden rounded-xl border border-[#253247] bg-[#111d30]">
      <div className="overflow-x-auto">
        <table className="min-w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-[#253247] bg-[#0d1628] text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              {columns.map((col) => {
                const isSorted = sortKey === col.key;
                return (
                  <th key={col.key} className={`whitespace-nowrap px-4 py-3 ${col.headerClass || ''}`}>
                    {col.sortable && onSort ? (
                      <button
                        type="button"
                        onClick={() => onSort(col.key)}
                        className="inline-flex items-center gap-1 text-left hover:text-cyan-300"
                      >
                        <span>{col.label}</span>
                        {isSorted ? (
                          sortDir === 'asc' ? (
                            <ArrowUp className="h-3 w-3 text-cyan-400" aria-hidden="true" />
                          ) : (
                            <ArrowDown className="h-3 w-3 text-cyan-400" aria-hidden="true" />
                          )
                        ) : (
                          <ArrowUpDown className="h-3 w-3 opacity-50" aria-hidden="true" />
                        )}
                      </button>
                    ) : (
                      <span>{col.label}</span>
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1e2d45]">
            {rows.map((row) => {
              const id = typeof rowKey === 'function' ? rowKey(row) : row[rowKey];
              const isSelected = selectedRowId && selectedRowId === id;
              return (
                <tr
                  key={id}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  className={`transition-colors ${
                    onRowClick ? 'cursor-pointer hover:bg-[#172438]' : 'hover:bg-[#172438]/60'
                  } ${isSelected ? 'bg-cyan-500/10' : ''}`}
                >
                  {columns.map((col) => (
                    <td key={col.key} className={`px-4 py-3 align-middle ${col.cellClass || ''}`}>
                      {col.render ? col.render(row) : row[col.key] ?? '—'}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {showPagination && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#253247] bg-[#0d1628] px-4 py-2.5 text-xs text-slate-400">
          <span>
            Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, total || rows.length)} of{' '}
            {total || rows.length}
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
              className="inline-flex items-center gap-1 rounded-md border border-[#253247] bg-[#111d30] px-2.5 py-1 text-slate-300 hover:border-cyan-500/40 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Prev</span>
            </button>
            <span className="px-2 font-mono text-[11px] text-slate-300">
              {page} / {totalPages}
            </span>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
              className="inline-flex items-center gap-1 rounded-md border border-[#253247] bg-[#111d30] px-2.5 py-1 text-slate-300 hover:border-cyan-500/40 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <span>Next</span>
              <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
