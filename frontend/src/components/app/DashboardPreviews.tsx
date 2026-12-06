"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { IconArrowRight } from "@/components/ui/Icons";
import {
  getExecutionHistory,
  getSkills,
  type ExecutionHistoryRecord,
  type SavedSkill,
} from "@/lib/api";

type Loadable<T> = { status: "loading" } | { status: "error" } | { status: "ok"; data: T };

function useLoad<T>(load: () => Promise<T>): Loadable<T> {
  const [state, setState] = useState<Loadable<T>>({ status: "loading" });
  useEffect(() => {
    let cancelled = false;
    load()
      .then((data) => !cancelled && setState({ status: "ok", data }))
      .catch(() => !cancelled && setState({ status: "error" }));
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return state;
}

function timeAgo(iso?: string): string {
  if (!iso) return "";
  const seconds = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return "Just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} hr ago`;
  const days = Math.floor(hours / 24);
  return days === 1 ? "Yesterday" : `${days} days ago`;
}

function ViewAll({ href }: { href: string }) {
  return (
    <Link
      href={href}
      className="inline-flex items-center gap-1 text-small text-ink-secondary transition-colors duration-200 hover:text-accent"
    >
      View all
      <IconArrowRight className="h-3.5 w-3.5" />
    </Link>
  );
}

function Placeholder({ children }: { children: React.ReactNode }) {
  return <p className="mt-4 text-small text-ink-muted">{children}</p>;
}

export function DashboardPreviews() {
  const history = useLoad<ExecutionHistoryRecord[]>(getExecutionHistory);
  const skills = useLoad<SavedSkill[]>(getSkills);

  return (
    <section className="grid gap-6 lg:grid-cols-2">
      <Card className="p-6">
        <div className="flex items-center justify-between gap-4">
          <h2 className="font-heading text-base font-bold text-ink">Recent activity</h2>
          <ViewAll href="/app/activity" />
        </div>
        {history.status === "loading" && <Placeholder>Loading…</Placeholder>}
        {history.status === "error" && (
          <Placeholder>Couldn&rsquo;t load activity right now.</Placeholder>
        )}
        {history.status === "ok" && history.data.length === 0 && (
          <Placeholder>Nothing yet — run a skill and it will show up here.</Placeholder>
        )}
        {history.status === "ok" && history.data.length > 0 && (
          <ul className="mt-4 divide-y divide-line">
            {history.data.slice(0, 3).map((item) => (
              <li key={item.id} className="flex items-center gap-3 py-3">
                <Badge tone={item.success ? "success" : "info"}>
                  {item.success ? "Executed" : "Failed"}
                </Badge>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-small text-ink">
                    CopyCat ran &ldquo;{item.skill_name}&rdquo;
                  </p>
                  <p className="text-caption text-ink-muted">{timeAgo(item.created_at)}</p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card className="p-6">
        <div className="flex items-center justify-between gap-4">
          <h2 className="font-heading text-base font-bold text-ink">Skills overview</h2>
          <ViewAll href="/app/skills" />
        </div>
        {skills.status === "loading" && <Placeholder>Loading…</Placeholder>}
        {skills.status === "error" && (
          <Placeholder>Couldn&rsquo;t load skills right now.</Placeholder>
        )}
        {skills.status === "ok" && skills.data.length === 0 && (
          <Placeholder>No skills yet — teach CopyCat one to get started.</Placeholder>
        )}
        {skills.status === "ok" && skills.data.length > 0 && (
          <ul className="mt-4 divide-y divide-line">
            {skills.data.slice(0, 3).map((skill) => (
              <li key={skill.id} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="truncate text-small font-medium text-ink">{skill.name}</p>
                  <p className="text-caption text-ink-muted">{skill.steps.length} steps</p>
                </div>
                <Badge>
                  {skill.status === "accepted"
                    ? "Saved"
                    : skill.status === "pending"
                      ? "Pending"
                      : "Rejected"}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </section>
  );
}
