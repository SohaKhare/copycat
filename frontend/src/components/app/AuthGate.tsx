"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { Card } from "@/components/ui/Card";
import {
  AUTH_CONFIGURED,
  AUTH_DISABLED,
  getSupabase,
} from "@/lib/supabase";

/**
 * Keeps /app/* behind sign-in. Renders children only once there is a Supabase
 * session; otherwise redirects to /login. With NEXT_PUBLIC_AUTH_DISABLED=true
 * it renders children straight away (single-user local mode).
 */
export function AuthGate({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [status, setStatus] = useState<"loading" | "in" | "out">("loading");

  useEffect(() => {
    const supabase = getSupabase();
    if (!supabase) return;

    let cancelled = false;
    supabase.auth.getSession().then(({ data }) => {
      if (!cancelled) setStatus(data.session ? "in" : "out");
    });
    const { data: listener } = supabase.auth.onAuthStateChange(
      (_event, session) => {
        if (!cancelled) setStatus(session ? "in" : "out");
      },
    );
    return () => {
      cancelled = true;
      listener.subscription.unsubscribe();
    };
  }, []);

  useEffect(() => {
    if (status === "out") router.replace("/login");
  }, [status, router]);

  if (AUTH_DISABLED) return <>{children}</>;

  if (!AUTH_CONFIGURED) {
    return (
      <div className="mx-auto w-full max-w-lg px-6 py-16">
        <Card className="p-6">
          <h1 className="font-heading text-xl font-bold text-ink">
            Sign-in isn&apos;t configured
          </h1>
          <p className="mt-2 text-small text-ink-secondary">
            Set <code>NEXT_PUBLIC_SUPABASE_URL</code> and{" "}
            <code>NEXT_PUBLIC_SUPABASE_ANON_KEY</code> in{" "}
            <code>frontend/.env.local</code>, or set{" "}
            <code>NEXT_PUBLIC_AUTH_DISABLED=true</code> (and{" "}
            <code>AUTH_DISABLED=true</code> on the backend) to run without
            sign-in. Restart the dev server afterwards.
          </p>
        </Card>
      </div>
    );
  }

  if (status !== "in") {
    return (
      <div
        className="flex flex-1 items-center justify-center p-10 text-small text-ink-muted"
        role="status"
      >
        Checking your session…
      </div>
    );
  }

  return <>{children}</>;
}
