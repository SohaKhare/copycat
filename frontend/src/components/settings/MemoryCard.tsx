"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import {
  ApiError,
  forgetAllMemory,
  forgetFact,
  getMemory,
  type MemoryFact,
} from "@/lib/api";

/**
 * "CopyCat remembers": lasting facts picked up from your chats (name,
 * preferred folders, ...). Passwords and other secrets are never stored, and
 * anything here can be forgotten at any time.
 */
export function MemoryCard() {
  const [facts, setFacts] = useState<MemoryFact[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    getMemory()
      .then((result) => {
        if (!cancelled) setFacts(result.facts);
      })
      .catch(() => {
        if (!cancelled) setError("Couldn’t load what CopyCat remembers.");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function run(action: () => Promise<{ facts: MemoryFact[] }>) {
    setBusy(true);
    setError(null);
    try {
      setFacts((await action()).facts);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Could not update memory.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="max-w-xl">
          <h2 className="font-heading text-lg font-bold text-ink">
            CopyCat remembers
          </h2>
          <p className="mt-1 text-small text-ink-secondary">
            Lasting details from your chats, like your name or where you keep
            files, so you don&apos;t have to repeat them. Passwords and other
            secrets are never saved.
          </p>
        </div>
        {facts && facts.length > 0 && (
          <Button
            variant="secondary"
            size="sm"
            disabled={busy}
            onClick={() => void run(forgetAllMemory)}
          >
            Forget everything
          </Button>
        )}
      </div>

      {error && (
        <p role="alert" className="mt-3 text-small text-error">
          {error}
        </p>
      )}

      {facts === null && !error && (
        <p className="mt-4 text-small text-ink-muted">Loading…</p>
      )}

      {facts && facts.length === 0 && (
        <p className="mt-4 text-small text-ink-muted">
          Nothing yet. CopyCat learns as you chat.
        </p>
      )}

      {facts && facts.length > 0 && (
        <ul className="mt-4 flex flex-col divide-y divide-line">
          {facts.map((fact) => (
            <li
              key={fact.id}
              className="flex items-center justify-between gap-4 py-2"
            >
              <span className="text-small text-ink">{fact.text}</span>
              <button
                type="button"
                disabled={busy}
                onClick={() => void run(() => forgetFact(fact.id))}
                className="shrink-0 text-small font-medium text-accent transition-colors duration-200 hover:text-accent-hover disabled:opacity-50"
              >
                Forget
              </button>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
