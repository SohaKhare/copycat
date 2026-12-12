"use client";

import { useEffect, useState } from "react";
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
    <section>
      <h2 className="text-[1.5rem] leading-tight text-ink">Safe runs</h2>
      <p className="mt-2 max-w-xl text-small text-ink-secondary">{CONFIRM_CHANGES_DESCRIPTION}</p>
      <p className="mt-2 max-w-xl text-caption text-ink-muted">
        Deleted items go to a trash folder inside your workspace, and any run that changed files can be undone from Activity or from the reply.
      </p>

      <div className="mt-6 flex items-center justify-between gap-6 border-y border-line py-5">
        <div className="min-w-0">
          <p className="font-medium text-ink">{CONFIRM_CHANGES_LABEL}</p>
          <p className="mt-0.5 text-small text-ink-secondary">
            {hydrated
              ? enabled
                ? "On. You see the plan and press Run first."
                : "Off. File changes run straight away (you can still undo them)."
              : "Loading preference…"}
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
    </section>
  );
}
