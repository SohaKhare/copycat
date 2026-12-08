import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

/**
 * Shared text input (DESIGN.md v2 §6): 36px, surface fill, 1px border.
 * Focus shows a 2px accent ring (keyboard and pointer).
 */

const defaultStyles =
  "h-9 w-full rounded-md border border-line bg-surface px-3 text-base text-ink placeholder:text-ink-muted transition-colors duration-150 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent-soft disabled:cursor-not-allowed disabled:opacity-50";

export function Input({ className, ...props }: ComponentProps<"input">) {
  return <input className={cn(defaultStyles, className)} {...props} />;
}
