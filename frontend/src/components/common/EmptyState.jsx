import { Inbox } from 'lucide-react';

export default function EmptyState({
  icon: Icon = Inbox,
  title = 'No records available',
  description = 'Try clearing filters or adding a new memory.',
  action = null,
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#202420]/25 bg-white/80 px-6 py-12 text-center">
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl border border-[#202420]/20 bg-[#EFEFE8] text-[#625BF6]">
        <Icon className="h-5 w-5" aria-hidden="true" />
      </div>
      <h3 className="font-heading text-sm font-bold text-[#202420]">{title}</h3>
      {description && <p className="mt-1 max-w-md text-xs text-[#5C635C]">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
