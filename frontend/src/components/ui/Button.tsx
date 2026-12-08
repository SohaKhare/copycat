import Link from "next/link";
import type { ComponentProps } from "react";
import { cn } from "@/lib/utils";

/**
 * Shared button (DESIGN.md v2 §6).
 *
 * primary   accent fill: the one main action in a view
 * secondary surface + border
 * ghost     no border, hover fill (toolbars, low-emphasis actions)
 * danger    destructive actions
 * Sizes: sm 32px, md 36px, lg 44px (touch-friendly).
 */

type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "inverse";
type ButtonSize = "sm" | "md" | "lg";

const baseStyles =
  "inline-flex items-center justify-center gap-2 rounded-md font-medium whitespace-nowrap transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:pointer-events-none disabled:opacity-50";

const variantStyles: Record<ButtonVariant, string> = {
  primary: "bg-accent text-on-accent hover:bg-accent-hover",
  secondary:
    "border border-line bg-surface text-ink shadow-card hover:bg-hover",
  ghost: "text-ink-secondary hover:bg-hover hover:text-ink",
  danger: "border border-error/40 bg-surface text-error hover:bg-error/10",
  /* Kept so older call sites compile; same look as secondary. */
  inverse: "border border-line bg-surface text-ink hover:bg-hover",
};

const sizeStyles: Record<ButtonSize, string> = {
  sm: "h-8 px-3 text-small",
  md: "h-9 px-4 text-small",
  lg: "h-11 px-5 text-base",
};

type ButtonProps = ComponentProps<"button"> & {
  variant?: ButtonVariant;
  size?: ButtonSize;
  /** Renders a next/link when the target is internal, an <a> when external. */
  href?: string;
  external?: boolean;
};

export function Button({
  variant = "primary",
  size = "md",
  href,
  external,
  className,
  children,
  type,
  ...props
}: ButtonProps) {
  const classes = cn(baseStyles, variantStyles[variant], sizeStyles[size], className);

  if (href) {
    if (external) {
      return (
        <a
          href={href}
          target="_blank"
          rel="noopener noreferrer"
          className={classes}
        >
          {children}
        </a>
      );
    }
    return (
      <Link href={href} className={classes}>
        {children}
      </Link>
    );
  }

  return (
    <button type={type ?? "button"} className={classes} {...props}>
      {children}
    </button>
  );
}
