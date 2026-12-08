"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { AUTH_DISABLED, getSupabase, signOutAndRedirect } from "@/lib/supabase";

export function AccountCard() {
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

  return (
    <Card className="p-5">
      <h2 className="text-body-lg font-semibold text-ink">Account</h2>
      {AUTH_DISABLED ? (
        <p className="mt-1 text-small text-ink-secondary">
          Sign-in is turned off for this install, so everything runs as a single
          local user.
        </p>
      ) : (
        <>
          <p className="mt-1 text-small text-ink-secondary">
            {email ? (
              <>
                Signed in as <strong className="text-ink">{email}</strong>.
              </>
            ) : (
              "Checking your account…"
            )}
          </p>
          <Button
            variant="secondary"
            size="sm"
            className="mt-4"
            onClick={() => void signOutAndRedirect()}
          >
            Sign out
          </Button>
        </>
      )}
    </Card>
  );
}
