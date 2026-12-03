export const DECISION_ACTION_STYLES = {
  ADD: {
    label: 'ADD',
    badgeClass: 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300',
    description: 'Create new memory cleanly',
  },
  UPDATE: {
    label: 'UPDATE',
    badgeClass: 'border-cyan-500/40 bg-cyan-500/15 text-cyan-300',
    description: 'Supersede prior version historically',
  },
  MERGE: {
    label: 'MERGE',
    badgeClass: 'border-indigo-500/40 bg-indigo-500/15 text-indigo-300',
    description: 'Attach corroborating provenance without duplicate row',
  },
  COEXIST: {
    label: 'COEXIST',
    badgeClass: 'border-teal-500/40 bg-teal-500/15 text-teal-300',
    description: 'Keep distinct context / multi-valued facts active',
  },
  REPLACE: {
    label: 'REPLACE',
    badgeClass: 'border-purple-500/40 bg-purple-500/15 text-purple-300',
    description: 'Authorized factual correction (requires explicit confirmation)',
  },
  REJECT: {
    label: 'REJECT',
    badgeClass: 'border-rose-500/40 bg-rose-500/15 text-rose-300',
    description: 'Record claim as rejected while preserving authoritative state',
  },
  DISPUTE: {
    label: 'DISPUTE',
    badgeClass: 'border-amber-500/40 bg-amber-500/15 text-amber-300',
    description: 'Preserve active state and register unresolved Conflict',
  },
  FLAG: {
    label: 'FLAG',
    badgeClass: 'border-orange-500/40 bg-orange-500/15 text-orange-300',
    description: 'Flag ambiguous claim as pending_review',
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
  return DECISION_ACTION_STYLES[action] || DECISION_ACTION_STYLES.FLAG;
}
