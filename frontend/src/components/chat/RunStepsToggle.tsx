"use client";

import { useState } from "react";
import { RunSteps } from "@/components/activity/RunSteps";
import { ApiError, getExecution, type ExecutionHistoryRecord } from "@/lib/api";

/**
 * Under a reply: "Show steps" opens what each file run did, with Undo and
 * Resume. Loaded only when opened, and only for file runs (browser runs have
 * no recorded steps).
 */
export function RunStepsToggle({
  runs,
}: {
  runs: { id: string; environment: string }[];
}) {
  const fileRuns = runs.filter((run) => run.environment.toLowerCase() !== "browser");
  const [open, setOpen] = useState(false);
  const [records, setRecords] = useState<ExecutionHistoryRecord[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      setRecords(await Promise.all(fileRuns.map((run) => getExecution(run.id))));
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn’t load the steps.");
    }
  }

  function toggle() {
    const next = !open;
    setOpen(next);
    if (next && records === null) void load();
  }

  if (fileRuns.length === 0) return null;

  return (
    <div className="mt-2">
      <button
        type="button"
        aria-expanded={open}
        onClick={toggle}
        className="text-small font-medium text-accent hover:text-accent-hover"
      >
        {open ? "Hide steps" : "Show steps and undo"}
      </button>

      {open && (
        <div className="mt-1 rounded-lg border border-line bg-surface px-4 pb-4">
          {error && <p className="pt-3 text-small text-error">{error}</p>}
          {records === null && !error && (
            <p className="animate-skeleton pt-3 text-small text-ink-muted">Loading…</p>
          )}
          {records?.map((record) => (
            <RunSteps key={record.id} item={record} onChanged={() => void load()} />
          ))}
        </div>
      )}
    </div>
  );
}
