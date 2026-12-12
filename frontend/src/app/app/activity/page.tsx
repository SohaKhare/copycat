"use client";

import { useEffect, useMemo, useState } from "react";
import { PageContainer, PageHeader } from "@/components/app/PageHeader";
import { RunSteps } from "@/components/activity/RunSteps";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { IconActivity, IconChevronRight } from "@/components/ui/Icons";
import { Markdown } from "@/components/ui/Markdown";
import { SkeletonRows } from "@/components/ui/Skeleton";
import { ApiError, getExecutionHistory, type ExecutionHistoryItem } from "@/lib/api";
import { cn } from "@/lib/utils";

type Filter = "all" | "failed";

const ENV_LABEL: Record<string, string> = {
  macos: "on your Mac",
  windows: "on Windows",
  browser: "in the browser",
};

function resultMessage(item: ExecutionHistoryItem): string {
  const result = item.execution_result;
  if (
    result &&
    typeof result === "object" &&
    typeof (result as { message?: unknown }).message === "string"
  ) {
    return (result as { message: string }).message;
  }
  return "No details were recorded for this run.";
}

function timeOf(value: string | undefined): string {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? ""
    : date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
}

/** "Today", "Yesterday", or the date, for grouping the log by day. */
function dayLabel(value: string | undefined, now: number): string {
  if (!value) return "Earlier";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Earlier";
  const startOfToday = new Date(now).setHours(0, 0, 0, 0);
  const day = 86_400_000;
  if (date.getTime() >= startOfToday) return "Today";
  if (date.getTime() >= startOfToday - day) return "Yesterday";
  return date.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
}

function summary(history: ExecutionHistoryItem[]): string {
  const failed = history.filter((item) => !item.success).length;
  const runs = `${history.length} ${history.length === 1 ? "run" : "runs"}`;
  return failed === 0 ? `${runs}, all succeeded.` : `${runs}. ${failed} failed.`;
}

export default function ActivityPage() {
  const [history, setHistory] = useState<ExecutionHistoryItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [reload, setReload] = useState(0);
  // Day grouping only needs day precision, so "now" is read once per mount.
  const [now] = useState(() => Date.now());

  useEffect(() => {
    let cancelled = false;
    getExecutionHistory()
      .then((rows) => {
        if (cancelled) return;
        setHistory(rows);
        setError(null);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof ApiError ? err.message : "Couldn’t load your activity.");
      });
    return () => {
      cancelled = true;
    };
  }, [reload]);

  const failedCount = useMemo(
    () => (history ?? []).filter((item) => !item.success).length,
    [history],
  );

  const days = useMemo(() => {
    const rows = (history ?? []).filter((item) => (filter === "failed" ? !item.success : true));
    const groups: { label: string; items: ExecutionHistoryItem[] }[] = [];
    for (const item of rows) {
      const label = dayLabel(item.created_at, now);
      const last = groups[groups.length - 1];
      if (last && last.label === label) last.items.push(item);
      else groups.push({ label, items: [item] });
    }
    return groups;
  }, [history, filter, now]);

  return (
    <PageContainer>
      <PageHeader
        title="Activity"
        description={history && history.length > 0 ? summary(history) : "Everything CopyCat has run for you, newest first."}
      />

      {error && (
        <div className="mb-4">
          <ErrorBanner onRetry={() => setReload((n) => n + 1)}>{error}</ErrorBanner>
        </div>
      )}

      {history === null && !error && <SkeletonRows />}

      {history !== null && history.length === 0 && (
        <EmptyState
          icon={IconActivity}
          title="Nothing has run yet"
          description="When CopyCat runs a skill for you, it shows up here so you can check what happened."
          action={
            <Button href="/app" size="sm" variant="secondary">
              Go to chat
            </Button>
          }
        />
      )}

      {history !== null && history.length > 0 && (
        <>
          {failedCount > 0 && (
            <div role="tablist" aria-label="Filter activity" className="mb-2 flex gap-4 text-small">
              {(
                [
                  { key: "all", label: "All runs" },
                  { key: "failed", label: `Failed ${failedCount}` },
                ] as { key: Filter; label: string }[]
              ).map((tab) => (
                <button
                  key={tab.key}
                  type="button"
                  role="tab"
                  aria-selected={filter === tab.key}
                  onClick={() => setFilter(tab.key)}
                  className={cn(
                    "-mb-px border-b-2 pb-1.5 font-medium transition-colors duration-150",
                    filter === tab.key
                      ? "border-accent text-ink"
                      : "border-transparent text-ink-secondary hover:text-ink",
                  )}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          )}

          {days.map((day) => (
            <section key={day.label} className="mt-8 first:mt-4" aria-label={day.label}>
              <h2
                className="text-small font-medium text-ink-secondary"
                style={{ fontFamily: "inherit", letterSpacing: 0, fontWeight: 500 }}
              >
                {day.label}
              </h2>
              <ul className="mt-2 divide-y divide-line border-y border-line">
                {day.items.map((item) => {
                  const open = openId === item.id;
                  const panelId = `run-${item.id}`;
                  return (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => setOpenId(open ? null : item.id)}
                        aria-expanded={open}
                        aria-controls={panelId}
                        className="group grid w-full grid-cols-[4.25rem_1fr_auto] items-baseline gap-x-3 py-3.5 text-left"
                      >
                        <span className="font-mono text-caption text-ink-muted">
                          {timeOf(item.created_at)}
                        </span>
                        <span className="min-w-0">
                          <span className="flex items-center gap-2">
                            <span
                              aria-hidden="true"
                              className={cn(
                                "h-1.5 w-1.5 shrink-0 rounded-full",
                                item.success ? "bg-success" : "bg-error",
                              )}
                            />
                            <span className="truncate text-[16px] font-medium text-ink">
                              {item.skill_name}
                            </span>
                            <span
                              className={cn(
                                "shrink-0 text-small",
                                item.success ? "text-ink-muted" : "font-medium text-error",
                              )}
                            >
                              {item.success ? "Done" : "Failed"}
                            </span>
                          </span>
                          <span className="mt-0.5 block truncate text-small text-ink-secondary">
                            &ldquo;{item.command}&rdquo;
                          </span>
                        </span>
                        <span className="flex items-center gap-3">
                          <span className="hidden font-mono text-caption text-ink-muted sm:block">
                            {ENV_LABEL[item.environment] ?? item.environment}
                          </span>
                          <IconChevronRight
                            className={cn(
                              "h-4 w-4 shrink-0 text-ink-muted transition-transform duration-200 group-hover:text-ink",
                              open && "rotate-90",
                            )}
                          />
                        </span>
                      </button>

                      <div
                        id={panelId}
                        inert={!open}
                        className={cn(
                          "grid transition-[grid-template-rows] duration-200 ease-out",
                          open ? "grid-rows-[1fr]" : "grid-rows-[0fr]",
                        )}
                      >
                        <div className="overflow-hidden">
                          <div className="pb-5 pl-[4.75rem] pr-1">
                            <Markdown className="text-small text-ink-secondary">
                              {resultMessage(item)}
                            </Markdown>
                            <RunSteps item={item} onChanged={() => setReload((n) => n + 1)} />
                          </div>
                        </div>
                      </div>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))}
        </>
      )}
    </PageContainer>
  );
}
