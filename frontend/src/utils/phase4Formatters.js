export const DECISION_ACTION_STYLES = {
  ADD: {
    label: 'ADD',
    summary: 'Store as new memory',
    badgeClass: 'border-emerald-200 bg-emerald-50 text-emerald-800',
    badge: 'border-emerald-200 bg-emerald-50 text-emerald-800',
    description: 'Stores this fact as a new active memory.',
  },
  UPDATE: {
    label: 'UPDATE',
    summary: 'Update & preserve history',
    badgeClass: 'border-[#625BF6]/30 bg-[#625BF6]/10 text-[#4338CA]',
    badge: 'border-[#625BF6]/30 bg-[#625BF6]/10 text-[#4338CA]',
    description: 'Stores the newer version as current and preserves the prior version as historical.',
  },
  MERGE: {
    label: 'MERGE',
    summary: 'Corroborate existing memory',
    badgeClass: 'border-sky-200 bg-sky-50 text-sky-800',
    badge: 'border-sky-200 bg-sky-50 text-sky-800',
    description: 'Attaches corroborating source evidence to the matching memory without creating a duplicate.',
  },
  COEXIST: {
    label: 'COEXIST',
    summary: 'Keep active in distinct context',
    badgeClass: 'border-[#625BF6] bg-[#625BF6] text-white',
    badge: 'border-[#625BF6] bg-[#625BF6] text-white',
    description: 'Keeps both memories active because they apply to different contexts or multi-valued attributes.',
  },
  REPLACE: {
    label: 'REPLACE',
    summary: 'Correct inaccurate memory',
    badgeClass: 'border-red-300 bg-red-600 text-white',
    badge: 'border-red-300 bg-red-600 text-white',
    description: 'Replaces an inaccurate active memory after explicit user confirmation.',
  },
  REJECT: {
    label: 'REJECT',
    summary: 'Reject low-authority claim',
    badgeClass: 'border-red-200 bg-red-50 text-red-800',
    badge: 'border-red-200 bg-red-50 text-red-800',
    description: 'Records the claim as rejected while keeping existing authoritative memory untouched.',
  },
  DISPUTE: {
    label: 'DISPUTE',
    summary: 'Flag contradiction for review',
    badgeClass: 'border-[#E76F51]/40 bg-orange-50 text-[#9F361C]',
    badge: 'border-[#E76F51]/40 bg-orange-50 text-[#9F361C]',
    description: 'Preserves the existing memory and opens a conflict record for review.',
  },
  FLAG: {
    label: 'FLAG',
    summary: 'Hold for human review',
    badgeClass: 'border-slate-200 bg-slate-100 text-slate-700',
    badge: 'border-slate-200 bg-slate-100 text-slate-700',
    description: 'Holds an ambiguous or uncertain claim as pending review.',
  },
};

export const CONFLICT_RESOLUTION_ACTIONS = [
  {
    value: 'retain_existing',
    label: 'Retain Existing Memory',
    description: 'Keep current authoritative record and mark incoming claim rejected.',
  },
  {
    value: 'accept_incoming_correction',
    label: 'Accept Incoming Correction',
    description: 'Close existing record historically and promote incoming claim (requires confirmation).',
  },
  {
    value: 'coexist_contexts',
    label: 'Mark Contextually Different (Coexist)',
    description: 'Promote both records as active facts under distinct operational scopes.',
  },
  {
    value: 'request_more_evidence',
    label: 'Request More Evidence',
    description: 'Keep conflict open under review while preserving existing active state.',
  },
  {
    value: 'dismiss_claim',
    label: 'Dismiss / Reject Incoming Claim',
    description: 'Dismiss conflict and archive incoming claim.',
  },
];

export function getDecisionStyle(action) {
  const key = String(action || 'FLAG').toUpperCase();
  return DECISION_ACTION_STYLES[key] || DECISION_ACTION_STYLES.FLAG;
}
