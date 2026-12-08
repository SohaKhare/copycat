import type { ComponentType, ReactNode } from "react";

/** One pattern for "nothing here yet": icon, one sentence, one action. */
export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: ComponentType<{ className?: string }>;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed border-line px-6 py-12 text-center">
      <span className="flex h-10 w-10 items-center justify-center rounded-full bg-hover text-ink-secondary">
        <Icon className="h-5 w-5" />
      </span>
      <h2 className="text-body-lg font-semibold text-ink">{title}</h2>
      <p className="max-w-sm text-small text-ink-secondary">{description}</p>
      {action}
    </div>
  );
}
