export const DECISION_ACTION_STYLES = {
  ADD: {
    label: 'ADD',
    badgeClass: 'border-[#202420]/30 bg-[#D5F24B]/80 text-[#202420]',
    badge: 'border-[#202420]/30 bg-[#D5F24B]/80 text-[#202420]',
    description: 'Create new memory cleanly',
  },
  UPDATE: {
    label: 'UPDATE',
    badgeClass: 'border-[#625BF6]/35 bg-[#625BF6]/12 text-[#3F37C9]',
    badge: 'border-[#625BF6]/35 bg-[#625BF6]/12 text-[#3F37C9]',
    description: 'Supersede prior version historically',
  },
  MERGE: {
    label: 'MERGE',
    badgeClass: 'border-[#202420]/25 bg-[#E0F2FE] text-[#075985]',
    badge: 'border-[#202420]/25 bg-[#E0F2FE] text-[#075985]',
    description: 'Attach corroborating provenance without duplicate row',
  },
  COEXIST: {
    label: 'COEXIST',
    badgeClass: 'border-[#625BF6]/40 bg-[#625BF6] text-white',
    badge: 'border-[#625BF6]/40 bg-[#625BF6] text-white',
    description: 'Keep distinct context / multi-valued facts active',
  },
  REPLACE: {
    label: 'REPLACE',
    badgeClass: 'border-[#E76F51]/45 bg-[#E76F51] text-white',
    badge: 'border-[#E76F51]/45 bg-[#E76F51] text-white',
    description: 'Authorized factual correction (requires explicit confirmation)',
  },
  REJECT: {
    label: 'REJECT',
    badgeClass: 'border-[#C84A2A] bg-[#E76F51]/20 text-[#8C2D15]',
    badge: 'border-[#C84A2A] bg-[#E76F51]/20 text-[#8C2D15]',
    description: 'Record claim as rejected while preserving authoritative state',
  },
  DISPUTE: {
    label: 'DISPUTE',
    badgeClass: 'border-[#E76F51]/50 bg-[#E76F51]/15 text-[#9F361C]',
    badge: 'border-[#E76F51]/50 bg-[#E76F51]/15 text-[#9F361C]',
    description: 'Preserve active state and register unresolved Conflict',
  },
  FLAG: {
    label: 'FLAG',
    badgeClass: 'border-[#202420]/25 bg-[#EFEFE8] text-[#4C524C]',
    badge: 'border-[#202420]/25 bg-[#EFEFE8] text-[#4C524C]',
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
