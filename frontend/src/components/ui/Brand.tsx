import Link from "next/link";

/** Plain text wordmark. No logo tile, no symbol. */
export function Wordmark({
  href = "/",
  className = "",
}: {
  href?: string;
  className?: string;
}) {
  return (
    <Link
      href={href}
      aria-label="CopyCat home"
      className={`font-heading text-[20px] font-bold tracking-[-0.035em] text-ink ${className}`}
    >
      CopyCat
    </Link>
  );
}

/** Assistant marker: a flat cat-head silhouette, the only nod to the name. */
export function Orb({ className = "h-6 w-6" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden="true"
      className={`shrink-0 p-[3px] text-accent ${className}`}
      fill="currentColor"
    >
      <path d="M3.5 3.5 9 7.2h6l5.5-3.7v10.2a8.5 8.5 0 0 1-17 0z" />
    </svg>
  );
}
