"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useChats } from "@/components/app/ChatsProvider";
import { PageContainer, PageHeader } from "@/components/app/PageHeader";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { ErrorBanner } from "@/components/ui/ErrorBanner";
import {
  IconChevronRight,
  IconPlus,
  IconSearch,
  IconSparkles,
} from "@/components/ui/Icons";
import { Input } from "@/components/ui/Input";
import { SkeletonRows } from "@/components/ui/Skeleton";
import {
  acceptSkill,
  ApiError,
  deleteSkill,
  getSkills,
  rejectSkill,
  type SavedSkill,
} from "@/lib/api";
import { cn } from "@/lib/utils";

type Filter = "all" | "review" | "ready";

const STATUS: Record<string, { label: string; tone: "success" | "warning" | "neutral" }> = {
  accepted: { label: "Ready", tone: "success" },
  pending: { label: "Needs review", tone: "warning" },
  rejected: { label: "Rejected", tone: "neutral" },
};

const ENV_LABEL: Record<string, string> = {
  macos: "Mac",
  windows: "Windows",
  browser: "Browser",
};

type SkillStep = { step_number: number; action: string; description: string };

function parseSteps(raw: Record<string, unknown>[]): SkillStep[] {
  return raw.map((step, index) => ({
    step_number:
      typeof step.step_number === "number" ? step.step_number : index + 1,
    action: typeof step.action === "string" ? step.action : "",
    description: typeof step.description === "string" ? step.description : "",
  }));
}

function matchesFilter(skill: SavedSkill, filter: Filter): boolean {
  if (filter === "review") return skill.status === "pending";
  if (filter === "ready") return skill.status === "accepted";
  return true;
}

export default function SkillsPage() {
  const router = useRouter();
  const { openChat } = useChats();

  const [skills, setSkills] = useState<SavedSkill[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [query, setQuery] = useState("");
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let cancelled = false;
    getSkills()
      .then((rows) => {
        if (cancelled) return;
        setSkills(rows);
        setError(null);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof ApiError ? err.message : "Couldn’t load your skills.");
      });
    return () => {
      cancelled = true;
    };
  }, [reload]);

  const counts = useMemo(() => {
    const all = skills ?? [];
    return {
      all: all.length,
      review: all.filter((s) => s.status === "pending").length,
      ready: all.filter((s) => s.status === "accepted").length,
    };
  }, [skills]);

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return (skills ?? []).filter(
      (skill) =>
        matchesFilter(skill, filter) &&
        (!needle ||
          skill.name.toLowerCase().includes(needle) ||
          skill.description.toLowerCase().includes(needle)),
    );
  }, [skills, filter, query]);

  const act = useCallback(
    async (id: string, action: () => Promise<void>, failure: string) => {
      setBusyId(id);
      try {
        await action();
        setError(null);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : failure);
      } finally {
        setBusyId(null);
      }
    },
    [],
  );

  const setStatus = (id: string, run: typeof acceptSkill, failure: string) =>
    act(
      id,
      async () => {
        const { skill } = await run(id);
        setSkills((prev) => prev?.map((s) => (s.id === id ? skill : s)) ?? null);
      },
      failure,
    );

  function onDelete(skill: SavedSkill) {
    if (!window.confirm(`Delete “${skill.name}”? This can’t be undone.`)) return;
    void act(
      skill.id,
      async () => {
        await deleteSkill(skill.id);
        setSkills((prev) => prev?.filter((s) => s.id !== skill.id) ?? null);
        setOpenId(null);
      },
      "Couldn’t delete that skill.",
    );
  }

  function runInChat(skill: SavedSkill) {
    openChat(null);
    router.push(`/app?ask=${encodeURIComponent(skill.name)}`);
  }

  const tabs: { key: Filter; label: string }[] = [
    { key: "all", label: "All" },
    { key: "review", label: "Needs review" },
    { key: "ready", label: "Ready" },
  ];

  return (
    <PageContainer>
      <PageHeader
        title="Skills"
        description="Workflows CopyCat has learned from you."
        action={
          <Button href="/app/teach">
            <IconPlus className="h-4 w-4" />
            New skill
          </Button>
        }
      />

      {error && (
        <div className="mb-4">
          <ErrorBanner onRetry={() => setReload((n) => n + 1)}>{error}</ErrorBanner>
        </div>
      )}

      {skills === null && !error && <SkeletonRows />}

      {skills !== null && skills.length === 0 && (
        <EmptyState
          icon={IconSparkles}
          title="No skills yet"
          description="Show CopyCat a workflow once, with a screen recording or a description, and it becomes a skill you can run from chat."
          action={
            <Button href="/app/teach" size="sm">
              Teach a skill
            </Button>
          }
        />
      )}

      {skills !== null && skills.length > 0 && (
        <>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div role="tablist" aria-label="Filter skills" className="flex gap-1">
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
                  <span className="ml-1.5 text-ink-muted">{counts[tab.key]}</span>
                </button>
              ))}
            </div>
            <div className="relative w-full sm:w-64">
              <IconSearch className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
              <Input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search skills"
                aria-label="Search skills"
                className="pl-8"
              />
            </div>
          </div>

          {visible.length === 0 ? (
            <p className="rounded-lg border border-dashed border-line px-4 py-10 text-center text-small text-ink-secondary">
              No skills match. Try a different filter or search.
            </p>
          ) : (
            <ul className="divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface">
              {visible.map((skill) => {
                const open = openId === skill.id;
                const status = STATUS[skill.status] ?? STATUS.rejected;
                const steps = parseSteps(skill.steps);
                const busy = busyId === skill.id;
                return (
                  <li key={skill.id}>
                    <button
                      type="button"
                      onClick={() => setOpenId(open ? null : skill.id)}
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
                          {skill.name}
                        </span>
                        <span className="block truncate text-small text-ink-secondary">
                          {skill.description || "No description"}
                        </span>
                      </span>
                      <Badge>{ENV_LABEL[skill.environment] ?? skill.environment}</Badge>
                      <Badge tone={status.tone}>{status.label}</Badge>
                    </button>

                    {open && (
                      <div className="border-t border-line bg-cream px-4 py-4 pl-11">
                        <h2 className="text-small font-medium text-ink">
                          {steps.length} {steps.length === 1 ? "step" : "steps"}
                        </h2>
                        {steps.length === 0 ? (
                          <p className="mt-2 text-small text-ink-muted">
                            No steps were recorded for this skill.
                          </p>
                        ) : (
                          <ol className="mt-2 flex flex-col gap-1.5">
                            {steps.map((step) => (
                              <li key={step.step_number} className="flex gap-3 text-small">
                                <span className="w-5 shrink-0 text-right tabular-nums text-ink-muted">
                                  {step.step_number}
                                </span>
                                <span className="text-ink-secondary">
                                  <span className="font-medium text-ink">
                                    {step.action || "Step"}
                                  </span>
                                  {step.description ? `: ${step.description}` : ""}
                                </span>
                              </li>
                            ))}
                          </ol>
                        )}

                        <div className="mt-4 flex flex-wrap gap-2">
                          {skill.status === "pending" && (
                            <>
                              <Button
                                size="sm"
                                disabled={busy}
                                onClick={() =>
                                  void setStatus(skill.id, acceptSkill, "Couldn’t accept that skill.")
                                }
                              >
                                Accept
                              </Button>
                              <Button
                                size="sm"
                                variant="secondary"
                                disabled={busy}
                                onClick={() =>
                                  void setStatus(skill.id, rejectSkill, "Couldn’t reject that skill.")
                                }
                              >
                                Reject
                              </Button>
                            </>
                          )}
                          {skill.status === "accepted" && (
                            <Button size="sm" onClick={() => runInChat(skill)}>
                              Run in chat
                            </Button>
                          )}
                          <Button
                            size="sm"
                            variant="danger"
                            disabled={busy}
                            onClick={() => onDelete(skill)}
                          >
                            Delete
                          </Button>
                        </div>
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
