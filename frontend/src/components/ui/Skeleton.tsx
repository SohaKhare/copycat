import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

/** Placeholder block shown while a list loads (preferred over spinners). */
export function Skeleton({ className, ...props }: ComponentProps<"div">) {
  return (
    <div
      aria-hidden="true"
      className={cn("animate-skeleton rounded-md bg-hover", className)}
      {...props}
    />
  );
}

/** A few skeleton list rows. */
export function SkeletonRows({ count = 4 }: { count?: number }) {
  return (
    <div role="status" aria-label="Loading" className="flex flex-col gap-2">
      {Array.from({ length: count }, (_, index) => (
        <Skeleton key={index} className="h-14 w-full rounded-lg" />
      ))}
    </div>
  );
}
