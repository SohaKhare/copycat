"use client";

import { useState, type ReactNode } from "react";
import { AccountCard } from "@/components/settings/AccountCard";
import { AppearanceCard } from "@/components/settings/AppearanceCard";
import { MemoryCard } from "@/components/settings/MemoryCard";
import { RunSettingsCard } from "@/components/settings/RunSettingsCard";
import { PrivacySettingsCard } from "@/components/settings/PrivacySettingsCard";
import { ProvidersCard } from "@/components/settings/ProvidersCard";
import { WorkspaceSettingsCard } from "@/components/settings/WorkspaceSettingsCard";
import { cn } from "@/lib/utils";

/** One section visible at a time, chosen from a list on the left (a row of tabs on mobile). */
const SECTIONS: { id: string; label: string; render: () => ReactNode }[] = [
  { id: "providers", label: "AI providers", render: () => <ProvidersCard /> },
  { id: "workspace", label: "Workspace", render: () => <WorkspaceSettingsCard /> },
  { id: "runs", label: "Safe runs", render: () => <RunSettingsCard /> },
  { id: "privacy", label: "Privacy", render: () => <PrivacySettingsCard /> },
  { id: "memory", label: "Memory", render: () => <MemoryCard /> },
  { id: "appearance", label: "Appearance", render: () => <AppearanceCard /> },
  { id: "account", label: "Account", render: () => <AccountCard /> },
];

export function SettingsView() {
  const [active, setActive] = useState(SECTIONS[0].id);
  const section = SECTIONS.find((item) => item.id === active) ?? SECTIONS[0];

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-x-12 gap-y-6 md:grid-cols-[160px_minmax(0,1fr)]">
      <nav aria-label="Settings sections" className="min-w-0">
        <ul className="-mx-1 flex gap-1 overflow-x-auto px-1 md:mx-0 md:flex-col md:gap-0 md:overflow-visible md:px-0">
          {SECTIONS.map((item) => (
            <li key={item.id} className="shrink-0">
              <button
                type="button"
                onClick={() => setActive(item.id)}
                aria-current={item.id === active ? "page" : undefined}
                className={cn(
                  "h-9 w-full whitespace-nowrap border-b-2 px-1 text-left text-small font-medium transition-colors duration-150",
                  "md:border-b-0 md:border-l-2 md:pl-3",
                  item.id === active
                    ? "border-accent text-ink"
                    : "border-transparent text-ink-secondary hover:text-ink",
                )}
              >
                {item.label}
              </button>
            </li>
          ))}
        </ul>
      </nav>
      <div key={section.id} className="min-w-0 max-w-2xl animate-rise">
        {section.render()}
      </div>
    </div>
  );
}
