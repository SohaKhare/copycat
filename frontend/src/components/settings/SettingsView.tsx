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
    <div className="grid grid-cols-[minmax(0,1fr)] gap-6 md:grid-cols-[180px_minmax(0,1fr)]">
      <nav aria-label="Settings sections" className="min-w-0">
        <ul className="flex gap-1 overflow-x-auto md:flex-col">
          {SECTIONS.map((item) => (
            <li key={item.id} className="shrink-0">
              <button
                type="button"
                onClick={() => setActive(item.id)}
                aria-current={item.id === active ? "page" : undefined}
                className={cn(
                  "h-9 w-full rounded-md px-3 text-left text-small font-medium transition-colors duration-150",
                  item.id === active
                    ? "bg-hover text-ink"
                    : "text-ink-secondary hover:bg-hover hover:text-ink",
                )}
              >
                {item.label}
              </button>
            </li>
          ))}
        </ul>
      </nav>
      <div className="min-w-0">{section.render()}</div>
    </div>
  );
}
