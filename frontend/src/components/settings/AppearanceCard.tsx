"use client";

import { useSyncExternalStore } from "react";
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
    <section>
      <h2 className="text-[1.5rem] leading-tight text-ink">Appearance</h2>
      <p className="mt-2 max-w-xl text-small text-ink-secondary">Choose how CopyCat looks on this device.</p>
      <div
        role="radiogroup"
        aria-label="Theme"
        className="mt-6 divide-y divide-line border-y border-line"
      >
        {OPTIONS.map((option) => {
          const selected = preference === option.value;
          return (
            <button
              key={option.value}
              type="button"
              role="radio"
              aria-checked={selected}
              onClick={() => setThemePreference(option.value)}
              className="group flex w-full items-center gap-4 py-4 text-left"
            >
              <span
                aria-hidden="true"
                className={cn(
                  "flex h-4 w-4 shrink-0 items-center justify-center rounded-full border transition-colors duration-150",
                  selected ? "border-accent" : "border-line group-hover:border-ink-muted",
                )}
              >
                {selected && <span className="h-2 w-2 rounded-full bg-accent" />}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block text-[16px] font-medium text-ink">{option.label}</span>
                <span className="block text-small text-ink-secondary">{option.hint}</span>
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
