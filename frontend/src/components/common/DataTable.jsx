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
    <div className="atlas-card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="min-w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-[#202420]/15 bg-[#EFEFE8] font-mono text-[10px] font-bold uppercase tracking-wider text-[#4C524C]">
              {columns.map((col) => {
                const isSorted = sortKey === col.key;
                return (
                  <th key={col.key} className={`whitespace-nowrap px-4 py-3 ${col.headerClass || ''}`}>
                    {col.sortable && onSort ? (
                      <button
                        type="button"
                        onClick={() => onSort(col.key)}
                        className="inline-flex items-center gap-1 text-left hover:text-[#625BF6]"
                      >
                        <span>{col.label}</span>
                        {isSorted ? (
                          sortDir === 'asc' ? (
                            <ArrowUp className="h-3 w-3 text-[#625BF6]" aria-hidden="true" />
                          ) : (
                            <ArrowDown className="h-3 w-3 text-[#625BF6]" aria-hidden="true" />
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
          <tbody className="divide-y divide-[#202420]/10 bg-white">
            {rows.map((row) => {
              const id = typeof rowKey === 'function' ? rowKey(row) : row[rowKey];
              const isSelected = selectedRowId && selectedRowId === id;
              return (
                <tr
                  key={id}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  className={`transition-colors ${
                    onRowClick ? 'cursor-pointer hover:bg-[#F7F7F2]' : 'hover:bg-[#F7F7F2]/80'
                  } ${isSelected ? 'bg-[#D5F24B]/35' : ''}`}
                >
                  {columns.map((col) => (
                    <td key={col.key} className={`px-4 py-3 align-middle text-[#202420] ${col.cellClass || ''}`}>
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
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#202420]/12 bg-[#EFEFE8] px-4 py-2.5 text-xs text-[#4C524C]">
          <span>
            Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, total || rows.length)} of{' '}
            {total || rows.length}
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
              className="inline-flex items-center gap-1 rounded-lg border border-[#202420]/20 bg-white px-2.5 py-1 font-medium text-[#202420] hover:bg-[#D5F24B] disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Prev</span>
            </button>
            <span className="px-2 font-mono text-[11px] font-semibold text-[#202420]">
              {page} / {totalPages}
            </span>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
              className="inline-flex items-center gap-1 rounded-lg border border-[#202420]/20 bg-white px-2.5 py-1 font-medium text-[#202420] hover:bg-[#D5F24B] disabled:cursor-not-allowed disabled:opacity-40"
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
