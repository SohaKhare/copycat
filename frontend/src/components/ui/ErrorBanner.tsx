import type { ReactNode } from "react";
import { Button } from "@/components/ui/Button";

/** One pattern for errors: what happened, what to try, optional retry. */
export function ErrorBanner({
  children,
  onRetry,
}: {
  children: ReactNode;
  onRetry?: () => void;
}) {
  return (
    <div
      role="alert"
      className="flex items-start justify-between gap-4 rounded-lg border border-error/30 bg-error/10 px-4 py-3 text-small text-error"
    >
      <span className="whitespace-pre-wrap">{children}</span>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}
