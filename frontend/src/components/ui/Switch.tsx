"use client";

import { cn } from "@/lib/utils";

/** An on/off switch. `label` is the accessible name. */
export function Switch({
  enabled,
  onChange,
  label,
}: {
  enabled: boolean;
  onChange: (next: boolean) => void;
  label: string;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={enabled}
      aria-label={label}
      onClick={() => onChange(!enabled)}
      className={cn(
        "relative inline-flex h-7 w-12 shrink-0 rounded-full border transition-colors duration-200",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-soft",
        enabled ? "border-accent bg-accent" : "border-line bg-surface",
      )}
    >
      <span
        className={cn(
          "pointer-events-none absolute top-0.5 h-5 w-5 rounded-full bg-surface shadow-soft transition-transform duration-200",
          enabled ? "translate-x-5" : "translate-x-1",
        )}
      />
    </button>
  );
}
