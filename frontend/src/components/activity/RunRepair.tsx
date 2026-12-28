"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { Input } from "@/components/ui/Input";
import {
  ApiError,
  editSkill,
  repairExecution,
  type ExecutionHistoryRecord,
  type RepairProposal,
} from "@/lib/api";

/**
 * After a failed run: suggest a new version of the one step that went wrong,
 * show before and after, and change the skill only if the user accepts.
 */
export function RunRepair({ item }: { item: ExecutionHistoryRecord }) {
  const [hint, setHint] = useState("");
  const [proposal, setProposal] = useState<RepairProposal | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState<"suggest" | "save" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  async function act(kind: "suggest" | "save", work: () => Promise<void>) {
    setBusy(kind);
    setError(null);
    try {
      await work();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "That didn’t work. Please try again.");
    } finally {
      setBusy(null);
    }
  }

  const suggest = () =>
    act("suggest", async () => {
      setMessage(null);
      const response = await repairExecution(item.id, hint);
      setProposal(response.proposal);
      setMessage(response.proposal ? null : response.message);
    });

  const save = (fix: RepairProposal) =>
    act("save", async () => {
      await editSkill(fix.skill_id, { steps: fix.steps });
      setSaved(true);
    });

  if (saved) {
    return (
      <p className="mt-4 text-small text-ink-secondary" role="status">
        Step {proposal?.step_number} updated. Run the skill again to check it.
      </p>
    );
  }

  return (
    <div className="mt-4">
      {proposal ? (
        <div className="rounded-lg border border-line bg-surface px-4 py-3 text-small">
          <p className="font-medium text-ink">Suggested fix for step {proposal.step_number}</p>
          {proposal.reason && <p className="mt-1 text-ink-secondary">{proposal.reason}</p>}
          <dl className="mt-3 grid grid-cols-[3.5rem_1fr] gap-x-3 gap-y-2">
            <dt className="text-ink-muted">Now</dt>
            <dd className="text-ink-secondary">{proposal.before.description}</dd>
            <dt className="text-ink-muted">New</dt>
            <dd className="text-ink">{proposal.after.description}</dd>
          </dl>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button size="sm" disabled={busy !== null} onClick={() => save(proposal)}>
              {busy === "save" ? "Saving…" : "Update this step"}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setProposal(null)}>
              Keep as it is
            </Button>
          </div>
        </div>
      ) : (
        <form
          className="flex flex-wrap items-center gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            void suggest();
          }}
        >
          <Input
            value={hint}
            onChange={(event) => setHint(event.target.value)}
            placeholder="What should it do instead? (optional)"
            aria-label="What should it do instead?"
            className="min-w-0 flex-1"
          />
          <Button size="sm" variant="secondary" type="submit" disabled={busy !== null}>
            {busy === "suggest" ? "Looking…" : "Fix a step"}
          </Button>
        </form>
      )}

      {message && (
        <p className="mt-2 text-small text-ink-secondary" role="status">
          {message}
        </p>
      )}
      {error && (
        <div className="mt-3">
          <ErrorBanner>{error}</ErrorBanner>
        </div>
      )}
    </div>
  );
}
