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
    <div className="space-y-3 border-t border-slate-800/80 pt-4 text-xs">
      {/* Recommended action & evaluation */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Cpu className="h-3.5 w-3.5 text-indigo-400" />
          <span className="font-semibold text-slate-200">Phase 4 Conflict Analysis</span>
          {recStyle && (
            <span className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${recStyle.badgeClass}`}>
              Recommended: {recAction}
            </span>
          )}
          {conflict.decision_id && (
            <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-400">
              {conflict.decision_id}
            </span>
          )}
        </div>

        {!evaluation && (
          <button
            type="button"
            onClick={handleEvaluate}
            disabled={evaluating}
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/35 bg-indigo-500/10 px-2.5 py-1 text-[11px] font-medium text-indigo-300 hover:bg-indigo-500/20 disabled:opacity-50"
          >
            {evaluating && <Loader2 className="h-3 w-3 animate-spin" />}
            Run Phase 4 Diagnosis
          </button>
        )}
      </div>

      {recExplanation && (
        <p className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-slate-300 leading-relaxed">
          {recExplanation}
        </p>
      )}

      {evaluation?.confidence && (
        <ConfidenceBreakdown confidence={evaluation.confidence} compact />
      )}

      {isFinalized ? (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-emerald-200 space-y-1">
          <div className="flex items-center gap-2 font-semibold">
            <CheckCircle2 className="h-4 w-4 text-emerald-400" />
            <span>
              Conflict {conflict.status} ({conflict.resolution_action || 'resolved'})
            </span>
            {conflict.resolved_at && (
              <span className="ml-auto font-mono text-[11px] text-emerald-300/80">
                {formatDateTime(conflict.resolved_at)}
              </span>
            )}
          </div>
          {conflict.resolution && <p className="text-slate-200">{conflict.resolution}</p>}
        </div>
      ) : (
        <form onSubmit={handleResolve} className="space-y-3 rounded-xl border border-slate-800 bg-slate-950/60 p-3.5">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-300">
                Resolution Workflow Action
              </label>
              <select
                value={selectedAction}
                onChange={(e) => setSelectedAction(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
              >
                {CONFLICT_RESOLUTION_ACTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-300">
                Resolution Justification (required)
              </label>
              <input
                type="text"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="e.g., Confirmed against deployment log v2..."
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-white"
              />
            </div>
          </div>

          {selectedAction === 'accept_incoming_correction' && (
            <label className="flex items-start gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5 text-rose-200 cursor-pointer">
              <input
                type="checkbox"
                checked={confirmReplace}
                onChange={(e) => setConfirmReplace(e.target.checked)}
                className="mt-0.5 rounded border-rose-500 bg-slate-950"
              />
              <span>
                <strong>Confirm Replacement:</strong> Close existing memory historically and promote incoming record to{' '}
                <code>current</code>.
              </span>
            </label>
          )}

          {resolveError && (
            <p className="text-[11px] text-rose-300">{resolveError}</p>
          )}

          <div className="flex items-center justify-end">
            <button
              type="submit"
              disabled={resolving}
              className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-cyan-500 disabled:opacity-50"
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
