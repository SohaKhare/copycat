"use client";

import { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { Switch } from "@/components/ui/Switch";
import {
  CONFIRM_CHANGES_DESCRIPTION,
  CONFIRM_CHANGES_LABEL,
  getConfirmChanges,
  setConfirmChanges,
} from "@/lib/run-settings";

export function RunSettingsCard() {
  const [enabled, setEnabled] = useState(true);
  const [hydrated, setHydrated] = useState(false);

  // localStorage is only readable in the browser, so load it after hydration.
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setEnabled(getConfirmChanges());
    setHydrated(true);
  }, []);

  function handleChange(next: boolean) {
    setEnabled(next);
    setConfirmChanges(next);
  }

  return (
    <Card className="p-6">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          <h2 className="text-body-lg font-semibold text-ink">Safe runs</h2>
          <p className="mt-2 max-w-2xl text-small text-ink-secondary">
            {CONFIRM_CHANGES_DESCRIPTION}
          </p>
          <p className="mt-3 text-caption text-ink-muted">
            Deleted items go to a trash folder inside your workspace, and any run
            that changed files can be undone from Activity or from the reply.
          </p>
        </div>
        {hydrated ? (
          <Switch enabled={enabled} onChange={handleChange} label={CONFIRM_CHANGES_LABEL} />
        ) : (
          <span
            className="inline-flex h-7 w-12 shrink-0 rounded-full border border-line bg-surface"
            aria-hidden
          />
        )}
      </div>
      <p className="mt-4 text-caption text-ink-secondary">
        <span className="font-medium text-ink">{CONFIRM_CHANGES_LABEL}</span>
        {" — "}
        {hydrated
          ? enabled
            ? "On. You see the plan and press Run first."
            : "Off. File changes run straight away (you can still undo them)."
          : "Loading preference…"}
      </p>
    </Card>
  );
}
