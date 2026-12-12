"use client";

import { useEffect, useState } from "react";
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
    <section>
      <h2 className="text-[1.5rem] leading-tight text-ink">Recording privacy</h2>
      <p className="mt-2 max-w-xl text-small text-ink-secondary">{PRIVACY_SETTING_DESCRIPTION}</p>
      <p className="mt-2 max-w-xl text-caption text-ink-muted">
        Original frames stay on your machine. Only redacted copies are sent for AI analysis.
      </p>

      <div className="mt-6 flex items-center justify-between gap-6 border-y border-line py-5">
        <div className="min-w-0">
          <p className="font-medium text-ink">{PRIVACY_SETTING_LABEL}</p>
          <p className="mt-0.5 text-small text-ink-secondary">
            {hydrated
              ? enabled
                ? "On by default. Sensitive details are hidden before analysis."
                : "Off. Recordings are sent to AI without local redaction."
              : "Loading preference…"}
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
    </section>
  );
}
