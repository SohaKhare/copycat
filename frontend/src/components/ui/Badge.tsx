import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

/**
 * Status / metadata chip (DESIGN.md v2 §6): small rounded rectangle with a
 * tinted background. Pair colour with text or an icon, never colour alone.
 */

type BadgeTone = "neutral" | "accent" | "success" | "warning" | "error" | "info";

const toneStyles: Record<BadgeTone, string> = {
  neutral: "bg-hover text-ink-secondary",
  accent: "bg-accent-soft text-accent",
  success: "bg-success/15 text-success",
  warning: "bg-warning/15 text-warning",
  error: "bg-error/15 text-error",
  info: "bg-accent-soft text-accent",
};

type BadgeProps = ComponentProps<"span"> & {
  tone?: BadgeTone;
};

export function Badge({ tone = "neutral", className, ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-caption font-medium",
        toneStyles[tone],
        className,
      )}
      {...props}
    />
  );
}
