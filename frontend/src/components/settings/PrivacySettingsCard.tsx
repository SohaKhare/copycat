"use client";

import { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";
import { Switch } from "@/components/ui/Switch";
import {
  getHidePersonalDetails,
  PRIVACY_SETTING_DESCRIPTION,
  PRIVACY_SETTING_LABEL,
  setHidePersonalDetails,
} from "@/lib/privacy-settings";

export function PrivacySettingsCard() {
  const [enabled, setEnabled] = useState(true);
  const [hydrated, setHydrated] = useState(false);

  // localStorage is only readable in the browser, so the saved value is loaded
  // after hydration (rendering it during SSR would cause a mismatch).
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setEnabled(getHidePersonalDetails());
    setHydrated(true);
  }, []);

  function handleChange(next: boolean) {
    setEnabled(next);
    setHidePersonalDetails(next);
  }

  return (
    <Card className="p-6">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          <h2 className="text-body-lg font-semibold text-ink">
            Recording privacy
          </h2>
          <p className="mt-2 max-w-2xl text-small text-ink-secondary">
            {PRIVACY_SETTING_DESCRIPTION}
          </p>
          <p className="mt-3 text-caption text-ink-muted">
            Original frames stay on your machine. Only redacted copies are sent
            for AI analysis.
          </p>
        </div>
        {hydrated ? (
          <Switch enabled={enabled} onChange={handleChange} label={PRIVACY_SETTING_LABEL} />
        ) : (
          <span
            className="inline-flex h-7 w-12 shrink-0 rounded-full border border-line bg-surface"
            aria-hidden
          />
        )}
      </div>
      <p className="mt-4 text-caption text-ink-secondary">
        <span className="font-medium text-ink">{PRIVACY_SETTING_LABEL}</span>
        {" — "}
        {hydrated
          ? enabled
            ? "On by default. Sensitive details are hidden before analysis."
            : "Off. Recordings are sent to AI without local redaction."
          : "Loading preference…"}
      </p>
    </Card>
  );
}
