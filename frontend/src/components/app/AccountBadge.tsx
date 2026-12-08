"use client";

import { useEffect, useState } from "react";
import { getSupabase, signOutAndRedirect } from "@/lib/supabase";

/** Signed-in email plus a sign-out button. Renders nothing when auth is off. */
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
    <div className="border-t border-line p-4">
      <p className="truncate text-small text-ink-secondary" title={email}>
        {email}
      </p>
      <button
        type="button"
        onClick={() => void signOutAndRedirect()}
        className="mt-1 text-small font-medium text-accent transition-colors duration-200 hover:text-accent-hover"
      >
        Sign out
      </button>
    </div>
  );
}
