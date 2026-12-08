/**
 * Supabase browser client — used only for magic-link sign-in and to read the
 * session's access token. All app data still goes through the FastAPI backend.
 *
 * Sign-in is skipped entirely when NEXT_PUBLIC_AUTH_DISABLED=true (this must
 * match AUTH_DISABLED on the backend: single-user local mode).
 */

import { createClient, type SupabaseClient } from "@supabase/supabase-js";

export const AUTH_DISABLED = process.env.NEXT_PUBLIC_AUTH_DISABLED === "true";

const SUPABASE_URL = process.env.NEXT_PUBLIC_SUPABASE_URL ?? "";
const SUPABASE_ANON_KEY = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY ?? "";

/** True when the env vars needed for sign-in are present. */
export const AUTH_CONFIGURED = Boolean(SUPABASE_URL && SUPABASE_ANON_KEY);

let client: SupabaseClient | null = null;

/** The shared client, or null when auth is disabled or not configured. */
export function getSupabase(): SupabaseClient | null {
  if (AUTH_DISABLED || !AUTH_CONFIGURED) return null;
  if (!client) {
    client = createClient(SUPABASE_URL, SUPABASE_ANON_KEY, {
      auth: {
        persistSession: true,
        autoRefreshToken: true,
        detectSessionInUrl: true,
      },
    });
  }
  return client;
}

/** The current access token, or null when signed out / auth is off. */
export async function getAccessToken(): Promise<string | null> {
  const supabase = getSupabase();
  if (!supabase) return null;
  const { data } = await supabase.auth.getSession();
  return data.session?.access_token ?? null;
}

/** Clear the local session and send the user to the sign-in page. */
export async function signOutAndRedirect(): Promise<void> {
  const supabase = getSupabase();
  // With sign-in off or unconfigured there is no session to clear and no
  // sign-in page to go to; redirecting would bounce /app <-> /login forever
  // (e.g. frontend AUTH_DISABLED while the backend still requires a token).
  if (!supabase) return;

  // "local" clears this browser only; it works even if the token is expired.
  await supabase.auth.signOut({ scope: "local" });
  // A full navigation (not router.push) on purpose: it drops all in-memory
  // state belonging to the previous user.
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  if (typeof window !== "undefined") window.location.assign("/login");
}
