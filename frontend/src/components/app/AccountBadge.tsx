"use client";

import { useEffect, useState } from "react";
import { IconLogOut } from "@/components/ui/Icons";
import { getSupabase, signOutAndRedirect } from "@/lib/supabase";

/** Signed-in email plus a sign-out button. Renders nothing when sign-in is off. */
export function AccountBadge() {
  const [email, setEmail] = useState<string | null>(null);

  useEffect(() => {
    const supabase = getSupabase();
    if (!supabase) return;
    let cancelled = false;
    supabase.auth.getSession().then(({ data }) => {
      if (!cancelled) setEmail(data.session?.user.email ?? null);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  if (!email) return null;

  return (
    <div className="flex items-center gap-3 border-t border-line px-3 py-3">
      <span
        aria-hidden="true"
        className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-accent-soft text-caption font-semibold text-accent"
      >
        {email[0]?.toUpperCase()}
      </span>
      <p className="min-w-0 flex-1 truncate text-small text-ink-secondary" title={email}>
        {email}
      </p>
      <button
        type="button"
        onClick={() => void signOutAndRedirect()}
        aria-label="Sign out"
        title="Sign out"
        className="rounded-md p-1.5 text-ink-muted transition-colors duration-150 hover:bg-hover hover:text-ink"
      >
        <IconLogOut className="h-4 w-4" />
      </button>
    </div>
  );
}
