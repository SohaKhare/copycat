"use client";

import { useSyncExternalStore } from "react";
import { Card } from "@/components/ui/Card";
import {
  getThemePreference,
  setThemePreference,
  subscribeTheme,
  type ThemePreference,
} from "@/lib/theme";
import { cn } from "@/lib/utils";

const OPTIONS: { value: ThemePreference; label: string; hint: string }[] = [
  { value: "system", label: "System", hint: "Match your device" },
  { value: "light", label: "Light", hint: "Always light" },
  { value: "dark", label: "Dark", hint: "Always dark" },
];

export function AppearanceCard() {
  const preference = useSyncExternalStore(
    subscribeTheme,
    getThemePreference,
    () => "system" as ThemePreference,
  );

  return (
    <Card className="p-5">
      <h2 className="text-body-lg font-semibold text-ink">Appearance</h2>
      <p className="mt-1 text-small text-ink-secondary">
        Choose how CopyCat looks on this device.
      </p>
      <div role="radiogroup" aria-label="Theme" className="mt-4 grid gap-2 sm:grid-cols-3">
        {OPTIONS.map((option) => {
          const selected = preference === option.value;
          return (
            <button
              key={option.value}
              type="button"
              role="radio"
              aria-checked={selected}
              onClick={() => setThemePreference(option.value)}
              className={cn(
                "rounded-lg border px-3 py-2.5 text-left transition-colors duration-150",
                selected
                  ? "border-accent bg-accent-soft"
                  : "border-line bg-surface hover:bg-hover",
              )}
            >
              <span className="block text-small font-medium text-ink">{option.label}</span>
              <span className="block text-caption text-ink-secondary">{option.hint}</span>
            </button>
          );
        })}
      </div>
    </Card>
  );
}
