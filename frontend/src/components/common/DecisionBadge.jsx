const DECISION_STYLES = {
  ADD: 'bg-[#D5F24B]/80 text-[#202420] border-[#202420]/30',
  UPDATE: 'bg-[#625BF6]/14 text-[#3F37C9] border-[#625BF6]/35',
  MERGE: 'bg-[#E0F2FE] text-[#075985] border-[#075985]/25',
  COEXIST: 'bg-[#625BF6] text-white border-[#202420]/25',
  REPLACE: 'bg-[#E76F51] text-white border-[#202420]/25',
  REJECT: 'bg-[#E76F51]/20 text-[#8C2D15] border-[#E76F51]/50',
  DISPUTE: 'bg-[#E76F51]/14 text-[#9F361C] border-[#E76F51]/45',
  FLAG: 'bg-[#EFEFE8] text-[#4C524C] border-[#202420]/25',
};

export default function DecisionBadge({ action, size = 'md' }) {
  const normalized = String(action || 'FLAG').toUpperCase();
  const tone = DECISION_STYLES[normalized] || DECISION_STYLES.FLAG;
  const pad = size === 'sm' ? 'px-2 py-0.5 text-[10px]' : 'px-2.5 py-1 text-xs';

  return (
    <span
      className={`inline-flex items-center rounded-md border font-mono font-bold uppercase tracking-wide ${pad} ${tone}`}
    >
      {normalized}
    </span>
  );
}
