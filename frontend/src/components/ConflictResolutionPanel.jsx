import React, { useState } from 'react';
import { CheckCircle2, Cpu, Loader2, ShieldCheck } from 'lucide-react';
import ConfidenceBreakdown from './ConfidenceBreakdown';
import { evaluateConflict, resolveConflict } from '../services/reasoningService';
import { CONFLICT_RESOLUTION_ACTIONS, getDecisionStyle } from '../utils/phase4Formatters';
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
      setResolveError('Please enter a resolution explanation (at least 3 characters).');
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
  const recStyle = recAction ? getDecisionStyle(recAction) : null;
  const isFinalized = conflict.status === 'resolved' || conflict.status === 'dismissed';

  return (
    <div className="space-y-3 border-t border-[#202420]/12 pt-4 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Cpu className="h-3.5 w-3.5 text-[#625BF6]" />
          <span className="font-heading font-bold text-[#202420]">Phase 4 Conflict Analysis</span>
          {recStyle && (
            <span className={`rounded-md border px-2 py-0.5 font-mono text-[10px] font-bold ${recStyle.badgeClass}`}>
              Recommended: {recAction}
            </span>
          )}
          {conflict.decision_id && (
            <span className="rounded border border-[#202420]/15 bg-[#EFEFE8] px-2 py-0.5 font-mono text-[10px] text-[#4C524C]">
              {conflict.decision_id}
            </span>
          )}
        </div>

        {!evaluation && (
          <button
            type="button"
            onClick={handleEvaluate}
            disabled={evaluating}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#625BF6]/40 bg-[#625BF6]/10 px-3 py-1.5 text-[11px] font-semibold text-[#3F37C9] hover:bg-[#625BF6]/20 disabled:opacity-50"
          >
            {evaluating && <Loader2 className="h-3 w-3 animate-spin" />}
            Run Phase 4 Diagnosis
          </button>
        )}
      </div>

      {recExplanation && (
        <p className="rounded-xl border border-[#202420]/12 bg-[#F7F7F2] p-3 leading-relaxed text-[#202420]">
          {recExplanation}
        </p>
      )}

      {evaluation?.confidence && (
        <ConfidenceBreakdown confidence={evaluation.confidence} compact />
      )}

      {isFinalized ? (
        <div className="space-y-1 rounded-xl border border-[#202420]/25 bg-[#D5F24B]/60 p-3 text-[#202420]">
          <div className="flex items-center gap-2 font-semibold">
            <CheckCircle2 className="h-4 w-4 text-[#202420]" />
            <span>
              Conflict {conflict.status} ({conflict.resolution_action || 'resolved'})
            </span>
            {conflict.resolved_at && (
              <span className="ml-auto font-mono text-[11px] text-[#4C524C]">
                {formatDateTime(conflict.resolved_at)}
              </span>
            )}
          </div>
          {conflict.resolution && <p className="text-[#3A3F3A]">{conflict.resolution}</p>}
        </div>
      ) : (
        <form onSubmit={handleResolve} className="space-y-3 rounded-xl border border-[#202420]/15 bg-[#F7F7F2] p-3.5">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-[11px] font-semibold text-[#202420]">
                Resolution Workflow Action
              </label>
              <select
                value={selectedAction}
                onChange={(e) => setSelectedAction(e.target.value)}
                className="w-full rounded-xl border border-[#202420]/20 bg-white px-2.5 py-2 text-xs text-[#202420] focus:border-[#625BF6] focus:outline-none"
              >
                {CONFLICT_RESOLUTION_ACTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-[11px] font-semibold text-[#202420]">
                Resolution Justification (required)
              </label>
              <input
                type="text"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="e.g., Confirmed against deployment log v2..."
                className="w-full rounded-xl border border-[#202420]/20 bg-white px-2.5 py-2 text-xs text-[#202420] placeholder:text-[#6C726B] focus:border-[#625BF6] focus:outline-none"
              />
            </div>
          </div>

          {selectedAction === 'accept_incoming_correction' && (
            <label className="flex cursor-pointer items-start gap-2 rounded-xl border border-[#E76F51]/50 bg-[#E76F51]/12 p-2.5 text-[#8C2D15]">
              <input
                type="checkbox"
                checked={confirmReplace}
                onChange={(e) => setConfirmReplace(e.target.checked)}
                className="mt-0.5 rounded border-[#E76F51] accent-[#E76F51]"
              />
              <span>
                <strong>Confirm Replacement:</strong> Close existing memory historically and promote incoming record to{' '}
                <code>current</code>.
              </span>
            </label>
          )}

          {resolveError && (
            <p className="font-medium text-[11px] text-[#9F361C]">{resolveError}</p>
          )}

          <div className="flex items-center justify-end">
            <button
              type="submit"
              disabled={resolving}
              className="atlas-pill-lime inline-flex items-center gap-1.5 rounded-xl px-4 py-1.5 text-xs font-bold disabled:opacity-50"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              {resolving ? 'Applying Resolution...' : 'Resolve Conflict'}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
