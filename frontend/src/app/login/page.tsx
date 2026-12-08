"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import {
  AUTH_CONFIGURED,
  AUTH_DISABLED,
  getSupabase,
} from "@/lib/supabase";

/**
 * Magic-link sign-in. The user enters an email, Supabase mails a one-time
 * link, and the link returns them to /app with a session. No passwords.
 */
export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [state, setState] = useState<"idle" | "sending" | "sent">("idle");
  const [error, setError] = useState<string | null>(null);

  // Already signed in (or auth is off)? Go straight to the app.
  useEffect(() => {
    if (AUTH_DISABLED) {
      router.replace("/app");
      return;
    }
    const supabase = getSupabase();
    if (!supabase) return;
    let cancelled = false;
    supabase.auth.getSession().then(({ data }) => {
      if (!cancelled && data.session) router.replace("/app");
    });
    return () => {
      cancelled = true;
    };
  }, [router]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const supabase = getSupabase();
    if (!supabase) return;

    setState("sending");
    setError(null);
    const { error: signInError } = await supabase.auth.signInWithOtp({
      email: email.trim(),
      options: { emailRedirectTo: `${window.location.origin}/app` },
    });
    if (signInError) {
      setError(signInError.message);
      setState("idle");
      return;
    }
    setState("sent");
  }

  return (
    <main className="flex flex-1 items-center justify-center px-6 py-16">
      <Card className="w-full max-w-md p-8">
        <Link href="/" className="flex items-center gap-2">
          <span
            aria-hidden="true"
            className="flex h-6 w-6 items-center justify-center rounded-md bg-accent text-caption font-bold text-on-accent"
          >
            C
          </span>
          <span className="text-body-lg font-semibold text-ink">CopyCat</span>
        </Link>

        {!AUTH_CONFIGURED ? (
          <p className="mt-6 text-small text-ink-secondary">
            Sign-in isn&apos;t configured. Set{" "}
            <code>NEXT_PUBLIC_SUPABASE_URL</code> and{" "}
            <code>NEXT_PUBLIC_SUPABASE_ANON_KEY</code> in{" "}
            <code>frontend/.env.local</code>, then restart the dev server.
          </p>
        ) : state === "sent" ? (
          <div className="mt-6" role="status">
            <h1 className="text-h3 text-ink">
              Check your email
            </h1>
            <p className="mt-2 text-small text-ink-secondary">
              We sent a sign-in link to <strong>{email.trim()}</strong>. Open it
              on this device to continue. You can close this tab.
            </p>
            <button
              type="button"
              onClick={() => setState("idle")}
              className="mt-4 text-small font-medium text-accent hover:text-accent-hover"
            >
              Use a different email
            </button>
          </div>
        ) : (
          <form onSubmit={onSubmit} className="mt-6">
            <h1 className="text-h3 text-ink">
              Sign in
            </h1>
            <p className="mt-2 text-small text-ink-secondary">
              Enter your email and we&apos;ll send you a one-time sign-in link.
              No password needed.
            </p>
            <label
              htmlFor="email"
              className="mt-5 block text-small font-medium text-ink"
            >
              Email
            </label>
            <Input
              id="email"
              type="email"
              required
              autoComplete="email"
              placeholder="you@example.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="mt-1"
            />
            {error && (
              <p role="alert" className="mt-2 text-small text-error">
                {error}
              </p>
            )}
            <Button
              type="submit"
              disabled={state === "sending" || !email.trim()}
              className="mt-5 w-full"
            >
              {state === "sending" ? "Sending…" : "Email me a sign-in link"}
            </Button>
          </form>
        )}
      </Card>
    </main>
  );
}
