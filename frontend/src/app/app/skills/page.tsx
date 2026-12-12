"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useChats } from "@/components/app/ChatsProvider";
import { PageContainer, PageHeader } from "@/components/app/PageHeader";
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

type Group = { key: "pending" | "accepted" | "rejected"; title: string; dot: string };

/** Skills are grouped by what the person has to do: decide, run, or nothing. */
const GROUPS: Group[] = [
  { key: "pending", title: "Needs your review", dot: "bg-warning" },
  { key: "accepted", title: "Ready to run", dot: "bg-success" },
  { key: "rejected", title: "Rejected", dot: "bg-ink-muted" },
];

const STATUS_LABEL: Record<string, string> = {
  accepted: "Ready",
  pending: "Needs review",
  rejected: "Rejected",
};

const ENV_LABEL: Record<string, string> = {
  macos: "on your Mac",
  windows: "on Windows",
  browser: "in the browser",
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

function humanize(action: string): string {
  const text = action.replace(/_/g, " ").trim();
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : "Step";
}

function summary(skills: SavedSkill[]): string {
  const ready = skills.filter((s) => s.status === "accepted").length;
  const review = skills.filter((s) => s.status === "pending").length;
  const parts = [];
  if (ready) parts.push(`${ready} ready to run`);
  if (review) parts.push(`${review} waiting for your review`);
  const count = `${skills.length} ${skills.length === 1 ? "skill" : "skills"}.`;
  return parts.length ? `${count} ${parts.join(", ")}.` : count;
}

export default function SkillsPage() {
  const router = useRouter();
  const { openChat } = useChats();

  const [skills, setSkills] = useState<SavedSkill[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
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

  const grouped = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const matches = (skills ?? []).filter(
      (skill) =>
        !needle ||
        skill.name.toLowerCase().includes(needle) ||
        skill.description.toLowerCase().includes(needle),
    );
    return GROUPS.map((group) => ({
      ...group,
      skills: matches.filter((skill) => skill.status === group.key),
    })).filter((group) => group.skills.length > 0);
  }, [skills, query]);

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

  return (
    <PageContainer>
      <PageHeader
        title="Skills"
        description={skills && skills.length > 0 ? summary(skills) : "Workflows CopyCat has learned from you."}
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
          <div className="relative mb-2 w-full sm:w-72">
            <IconSearch className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
            <Input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search skills"
              aria-label="Search skills"
              className="pl-8"
            />
          </div>

          {grouped.length === 0 ? (
            <p className="mt-6 border-y border-dashed border-line px-1 py-10 text-small text-ink-secondary">
              No skills match that search.
            </p>
          ) : (
            grouped.map((group) => (
              <section key={group.key} className="mt-8" aria-labelledby={`group-${group.key}`}>
                <h2
                  id={`group-${group.key}`}
                  className="flex items-center gap-2 text-small font-medium text-ink-secondary"
                  style={{ fontFamily: "inherit", letterSpacing: 0, fontWeight: 500 }}
                >
                  <span className={cn("h-1.5 w-1.5 rounded-full", group.dot)} aria-hidden="true" />
                  {group.title}
                  <span className="text-ink-muted">{group.skills.length}</span>
                </h2>
                <ul className="mt-2 divide-y divide-line border-y border-line">
                  {group.skills.map((skill) => {
                    const open = openId === skill.id;
                    const steps = parseSteps(skill.steps);
                    const busy = busyId === skill.id;
                    const panelId = `skill-${skill.id}`;
                    return (
                      <li key={skill.id}>
                        <button
                          type="button"
                          onClick={() => setOpenId(open ? null : skill.id)}
                          aria-expanded={open}
                          aria-controls={panelId}
                          className="group flex w-full items-center gap-4 py-4 text-left"
                        >
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-[17px] font-medium text-ink">
                              {skill.name}
                            </span>
                            <span className="mt-0.5 block truncate text-small text-ink-secondary">
                              {skill.description || "No description"}
                            </span>
                          </span>
                          <span className="hidden shrink-0 font-mono text-caption text-ink-muted sm:block">
                            {ENV_LABEL[skill.environment] ?? skill.environment}
                          </span>
                          <span className="sr-only">{STATUS_LABEL[skill.status]}</span>
                          <IconChevronRight
                            className={cn(
                              "h-4 w-4 shrink-0 text-ink-muted transition-transform duration-200 group-hover:text-ink",
                              open && "rotate-90",
                            )}
                          />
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
                            <div className="pb-6 pt-1">
                              <h3 className="text-small font-medium text-ink-secondary">
                                {steps.length === 0
                                  ? "No steps were recorded for this skill."
                                  : `${steps.length} ${steps.length === 1 ? "step" : "steps"} it learned`}
                              </h3>
                              {steps.length > 0 && (
                                <ol className="mt-3 space-y-2.5">
                                  {steps.map((step) => (
                                    <li
                                      key={step.step_number}
                                      className="grid grid-cols-[1.5rem_1fr] items-baseline gap-x-3"
                                    >
                                      <span className="text-right font-mono text-caption text-ink-muted">
                                        {step.step_number}
                                      </span>
                                      <span className="text-[15px] text-ink">
                                        {step.description || humanize(step.action)}
                                        {step.description && step.action && (
                                          <span className="ml-2 font-mono text-caption text-ink-muted">
                                            {step.action}
                                          </span>
                                        )}
                                      </span>
                                    </li>
                                  ))}
                                </ol>
                              )}

                              <div className="mt-5 flex flex-wrap gap-2">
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
                          </div>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))
          )}
        </>
      )}
    </PageContainer>
  );
}
