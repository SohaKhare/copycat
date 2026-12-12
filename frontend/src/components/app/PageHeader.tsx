import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

/** Standard page width and padding for list-style pages (960px max). */
export function PageContainer({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "mx-auto w-full max-w-[960px] px-4 py-6 md:px-8 md:py-10",
        className,
      )}
    >
      {children}
    </div>
  );
}

/** Page title, a short description, and an optional primary action. */
export function PageHeader({
  title,
  description,
  action,
  className,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <header
      className={cn(
        "mb-8 flex flex-wrap items-end justify-between gap-x-6 gap-y-3",
        className,
      )}
    >
      <div className="min-w-0">
        <h1 className="text-[clamp(1.875rem,4vw,2.5rem)] leading-[1.05] text-ink">{title}</h1>
        {description && (
          <p className="mt-2 max-w-xl text-body-lg text-ink-secondary">{description}</p>
        )}
      </div>
      {action && <div className="flex shrink-0 items-center gap-2">{action}</div>}
    </header>
  );
}
