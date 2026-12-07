import { useState } from 'react';
import { CheckCircle2, Cpu, Loader2, ShieldCheck } from 'lucide-react';
import ConfidenceBreakdown from './ConfidenceBreakdown';
import DecisionBadge from './common/DecisionBadge';
import { evaluateConflict, resolveConflict } from '../services/reasoningService';
import { CONFLICT_RESOLUTION_ACTIONS } from '../utils/phase4Formatters';
import { formatDateTime, sanitizeClientError } from '../utils/formatters';

export default function ConflictResolutionPanel({ conflict, onResolved }) {
  const [evaluation, setEvaluation] = useState(conflict?.evaluation || null);
  const [evaluating, setEvaluating] = useState(false);

  const [selectedAction, setSelectedAction] = useState('retain_existing');
  const [reason, setReason] = useState('');
  const [confirmReplace, setConfirmReplace] = useState(false);
  const [resolving, setResolving] = useState(false);
  const [resolveError, setResolveError] = useState(null);

  async function handleEvaluate() {
    setEvaluating(true);
    setResolveError(null);
    try {
      const data = await evaluateConflict(conflict.conflict_id);
      setEvaluation(data);
    } catch (err) {
      setResolveError(sanitizeClientError(err, 'Failed to evaluate conflict.'));
    } finally {
      setEvaluating(false);
    }
  }

  async function handleResolve(e) {
    e.preventDefault();
    if (!reason.trim() || reason.trim().length < 3) {
      setResolveError('Please enter a brief explanation (at least 3 characters).');
      return;
    }
    setResolving(true);
    setResolveError(null);
    try {
      await resolveConflict(conflict.conflict_id, {
        action: selectedAction,
        reason: reason.trim(),
        actor: 'user',
        confirm_replace: Boolean(confirmReplace),
      });
      setReason('');
      setConfirmReplace(false);
      await onResolved?.();
    } catch (err) {
      setResolveError(sanitizeClientError(err, 'Failed to resolve conflict.'));
    } finally {
      setResolving(false);
    }
  }

  const recAction = evaluation?.recommended_action || conflict?.recommended_action;
  const recExplanation = evaluation?.explanation || conflict?.recommended_resolution;
  const isFinalized = conflict.status === 'resolved' || conflict.status === 'dismissed';

  return (
    <div className="space-y-3 border-t border-[#1C201C]/10 pt-4 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Cpu className="h-3.5 w-3.5 text-[#625BF6]" />
          <span className="font-heading font-semibold text-[#1C201C]">
            Recommended Resolution
          </span>
          {recAction && <DecisionBadge action={recAction} size="sm" />}
        </div>

        {!evaluation && !isFinalized && (
          <button
            type="button"
            onClick={handleEvaluate}
            disabled={evaluating}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#625BF6]/30 bg-[#625BF6]/8 px-3 py-1.5 text-xs font-semibold text-[#4338CA] hover:bg-[#625BF6]/15 disabled:opacity-50"
          >
            {evaluating && <Loader2 className="h-3 w-3 animate-spin" />}
            Analyze Conflict
          </button>
        )}
      </div>

      {recExplanation && (
        <p className="rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3 leading-relaxed text-[#1C201C]">
          {recExplanation}
        </p>
      )}

      {evaluation?.confidence && (
        <ConfidenceBreakdown confidence={evaluation.confidence} compact />
      )}

      {isFinalized ? (
        <div className="space-y-1 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-emerald-900">
          <div className="flex items-center gap-2 font-semibold">
            <CheckCircle2 className="h-4 w-4 text-emerald-700" />
            <span>
              Conflict {conflict.status} ({conflict.resolution_action || 'resolved'})
            </span>
            {conflict.resolved_at && (
              <span className="ml-auto font-mono text-[11px] text-emerald-700">
                {formatDateTime(conflict.resolved_at)}
              </span>
            )}
          </div>
          {conflict.resolution && <p>{conflict.resolution}</p>}
        </div>
      ) : (
        <form
          onSubmit={handleResolve}
          className="space-y-3 rounded-xl border border-[#1C201C]/10 bg-[#F8F8F5] p-3.5"
        >
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-[11px] font-semibold text-[#1C201C]">
                Resolution Action
              </label>
              <select
                value={selectedAction}
                onChange={(e) => setSelectedAction(e.target.value)}
                className="w-full rounded-xl border border-[#1C201C]/15 bg-white px-2.5 py-2 text-xs text-[#1C201C] focus:border-[#625BF6] focus:outline-none"
              >
                {CONFLICT_RESOLUTION_ACTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-[11px] font-semibold text-[#1C201C]">
                Reason (required)
              </label>
              <input
                type="text"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="e.g., Confirmed against deployment log..."
                className="w-full rounded-xl border border-[#1C201C]/15 bg-white px-2.5 py-2 text-xs text-[#1C201C] placeholder:text-[#6B726B] focus:border-[#625BF6] focus:outline-none"
              />
            </div>
          </div>

          {selectedAction === 'accept_incoming_correction' && (
            <label className="flex cursor-pointer items-start gap-2 rounded-xl border border-[#E76F51]/40 bg-orange-50 p-2.5 text-[#9F361C]">
              <input
                type="checkbox"
                checked={confirmReplace}
                onChange={(e) => setConfirmReplace(e.target.checked)}
                className="mt-0.5 rounded accent-[#E76F51]"
              />
              <span>
                <strong>Confirm Replacement:</strong> Close the existing memory as historical and
                promote the incoming claim to Current.
              </span>
            </label>
          )}

          {resolveError && (
            <p className="text-[11px] font-medium text-[#9F361C]">{resolveError}</p>
          )}

          <div className="flex items-center justify-end">
            <button
              type="submit"
              disabled={resolving}
              className="mm-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-1.5 text-xs font-semibold disabled:opacity-50"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              {resolving ? 'Applying...' : 'Resolve Conflict'}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
