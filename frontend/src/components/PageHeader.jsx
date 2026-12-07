export default function PageHeader({ title, subtitle, badge, actions }) {
  return (
    <div className="mb-6 flex flex-col gap-3 border-b border-[#1C201C]/10 pb-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="space-y-1">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="font-heading text-2xl font-bold tracking-tight text-[#1C201C]">
            {title}
          </h1>
          {badge}
        </div>
        {subtitle && (
          <p className="max-w-3xl text-sm text-[#4B524B]">{subtitle}</p>
        )}
      </div>
      {actions && (
        <div className="flex flex-wrap items-center gap-2.5">{actions}</div>
      )}
    </div>
  );
}
