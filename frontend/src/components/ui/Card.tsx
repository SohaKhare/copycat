import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

/**
 * Shared card (DESIGN.md v2 §4): surface, 1px border, 10px radius.
 * Borders carry the structure; `elevated` adds a soft shadow for things that
 * float (menus, dialogs). Use cards sparingly: prefer list rows.
 */

type CardProps = ComponentProps<"div"> & {
  elevated?: boolean;
};

export function Card({ elevated, className, ...props }: CardProps) {
  return (
    <div
      className={cn(
        "rounded-lg border border-line bg-surface",
        elevated && "shadow-soft",
        className,
      )}
      {...props}
    />
  );
}
