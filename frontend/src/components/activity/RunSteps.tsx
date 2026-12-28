"use client";

import { useState } from "react";
import { RunRepair } from "@/components/activity/RunRepair";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import {
  ApiError,
  resumeExecution,
  runDetails,
  undoExecution,
  type ExecutionHistoryRecord,
} from "@/lib/api";
import { cn } from "@/lib/utils";

/**
 * What happened, step by step, for a file run, with Undo and Resume.
 * Browser runs have no recorded steps; a failed one still gets "Fix a step".
 */

function label(action: string, description?: string): string {
  if (description && description !== action) return description;
  const text = action.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function StepMark({ ok }: { ok: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[10px] font-semibold",
        ok ? "bg-success/15 text-success" : "bg-error/15 text-error",
      )}
    >
      {ok ? "✓" : "✕"}
    </span>
  );
}

export function RunSteps({
  item,
  onChanged,
}: {
  item: ExecutionHistoryRecord;
  onChanged: () => void;
}) {
  const { steps, failedStep, undoable, undone, resumedAs } = runDetails(item);
  const [confirmUndo, setConfirmUndo] = useState(false);
  const [busy, setBusy] = useState<"undo" | "resume" | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (steps.length === 0) return item.success ? null : <RunRepair item={item} />;

  const canResume = failedStep !== null && undone === null && resumedAs === null;
  const canUndo = undoable && undone === null;
  const leftAlone = (undone ?? []).filter((o) => !o.ok);

  async function act(kind: "undo" | "resume") {
    setBusy(kind);
    setError(null);
    try {
      if (kind === "undo") {
        await undoExecution(item.id);
      } else {
        await resumeExecution(item.id);
      }
      setConfirmUndo(false);
      onChanged();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "That didn’t work. Please try again.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="mt-4">
      <ol className="space-y-2">
        {steps.map((step) => (
          <li key={step.step_number} className="flex gap-2.5 text-small">
            <StepMark ok={step.success} />
            <div className="min-w-0 flex-1">
              <span className="text-ink">{label(step.action, step.description)}</span>
              {step.success && step.verified && (
                <Badge tone="success" className="ml-2">
                  Checked
                </Badge>
              )}
              {step.error && <p className="mt-0.5 text-error">{step.error}</p>}
            </div>
          </li>
        ))}
      </ol>

      {undone !== null && (
        <p className="mt-4 text-small text-ink-secondary">
          This run was undone
          {leftAlone.length > 0 ? `, except ${leftAlone.length} thing${leftAlone.length > 1 ? "s" : ""} that had changed since:` : "."}
        </p>
      )}
      {leftAlone.length > 0 && (
        <ul className="mt-1 list-disc pl-5 text-small text-ink-secondary">
          {leftAlone.map((o, index) => (
            <li key={`${o.step_number}-${index}`}>{o.reason}</li>
          ))}
        </ul>
      )}

      {resumedAs !== null && (
        <p className="mt-4 text-small text-ink-secondary">
          This run was picked up from step {failedStep} in a newer run. See it in Activity.
        </p>
      )}

      {error && (
        <div className="mt-3">
          <ErrorBanner>{error}</ErrorBanner>
        </div>
      )}

      {(canUndo || canResume) && (
        <div className="mt-4 flex flex-wrap items-center gap-2">
          {canResume && (
            <Button size="sm" disabled={busy !== null} onClick={() => act("resume")}>
              {busy === "resume" ? "Resuming…" : `Resume from step ${failedStep}`}
            </Button>
          )}
          {canUndo && !confirmUndo && (
            <Button
              size="sm"
              variant="secondary"
              disabled={busy !== null}
              onClick={() => setConfirmUndo(true)}
            >
              Undo this run
            </Button>
          )}
          {canUndo && confirmUndo && (
            <>
              <span className="text-small text-ink-secondary">
                Put files back as they were?
              </span>
              <Button
                size="sm"
                variant="danger"
                disabled={busy !== null}
                onClick={() => act("undo")}
              >
                {busy === "undo" ? "Undoing…" : "Yes, undo"}
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setConfirmUndo(false)}>
                Cancel
              </Button>
            </>
          )}
        </div>
      )}

      {!item.success && <RunRepair item={item} />}
    </div>
  );
}
