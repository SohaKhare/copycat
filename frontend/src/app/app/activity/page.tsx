"use client";

import { useEffect, useMemo, useState } from "react";
import { PageContainer, PageHeader } from "@/components/app/PageHeader";
import { RunSteps } from "@/components/activity/RunSteps";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import { IconActivity, IconChevronRight } from "@/components/ui/Icons";
import { Markdown } from "@/components/ui/Markdown";
import { SkeletonRows } from "@/components/ui/Skeleton";
import { ApiError, getExecutionHistory, type ExecutionHistoryItem } from "@/lib/api";
import { cn } from "@/lib/utils";

type Filter = "all" | "ok" | "failed";

const ENV_LABEL: Record<string, string> = {
  macos: "Mac",
  windows: "Windows",
  browser: "Browser",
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

function when(value: string | undefined): string {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? ""
    : date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export default function ActivityPage() {
  const [history, setHistory] = useState<ExecutionHistoryItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [reload, setReload] = useState(0);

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

  const visible = useMemo(
    () =>
      (history ?? []).filter((item) =>
        filter === "all" ? true : filter === "ok" ? item.success : !item.success,
      ),
    [history, filter],
  );

  const tabs: { key: Filter; label: string }[] = [
    { key: "all", label: "All" },
    { key: "ok", label: "Succeeded" },
    { key: "failed", label: "Failed" },
  ];

  return (
    <PageContainer>
      <PageHeader
        title="Activity"
        description="Everything CopyCat has run for you, newest first."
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
          <div role="tablist" aria-label="Filter activity" className="mb-4 flex gap-1">
            {tabs.map((tab) => (
              <button
                key={tab.key}
                type="button"
                role="tab"
                aria-selected={filter === tab.key}
                onClick={() => setFilter(tab.key)}
                className={cn(
                  "h-8 rounded-md px-3 text-small font-medium transition-colors duration-150",
                  filter === tab.key
                    ? "bg-hover text-ink"
                    : "text-ink-secondary hover:bg-hover hover:text-ink",
                )}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {visible.length === 0 ? (
            <p className="rounded-lg border border-dashed border-line px-4 py-10 text-center text-small text-ink-secondary">
              Nothing matches this filter.
            </p>
          ) : (
            <ul className="divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface">
              {visible.map((item) => {
                const open = openId === item.id;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() => setOpenId(open ? null : item.id)}
                      aria-expanded={open}
                      className="flex w-full items-center gap-3 px-4 py-3 text-left transition-colors duration-150 hover:bg-hover"
                    >
                      <IconChevronRight
                        className={cn(
                          "h-4 w-4 shrink-0 text-ink-muted transition-transform duration-150",
                          open && "rotate-90",
                        )}
                      />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-base font-medium text-ink">
                          {item.skill_name}
                        </span>
                        <span className="block truncate text-small text-ink-secondary">
                          &ldquo;{item.command}&rdquo;
                          {when(item.created_at) ? ` · ${when(item.created_at)}` : ""}
                        </span>
                      </span>
                      <Badge>{ENV_LABEL[item.environment] ?? item.environment}</Badge>
                      <Badge tone={item.success ? "success" : "error"}>
                        {item.success ? "Succeeded" : "Failed"}
                      </Badge>
                    </button>
                    {open && (
                      <div className="border-t border-line bg-cream px-4 py-4 pl-11">
                        <Markdown className="text-small text-ink-secondary">
                          {resultMessage(item)}
                        </Markdown>
                        <RunSteps item={item} onChanged={() => setReload((n) => n + 1)} />
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </>
      )}
    </PageContainer>
  );
}
