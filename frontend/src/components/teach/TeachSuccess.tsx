"use client";

import { useState } from "react";
import {
  acceptSkill,
  editSkill,
  rejectSkill,
  ApiError,
  type SavedSkill,
  type StepWarning,
  type UploadVideoResponse,
} from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { cn } from "@/lib/utils";
import { PRIVACY_STATUS_MESSAGE } from "@/lib/privacy-settings";

type SkillStep = {
  step_number: number;
  action: string;
  description: string;
  observed_data?: Record<string, unknown> | null;
};

function parseSteps(steps: Record<string, unknown>[]): SkillStep[] {
  return steps.map((step, index) => ({
    step_number:
      typeof step.step_number === "number" ? step.step_number : index + 1,
    action: typeof step.action === "string" ? step.action : "",
    description: typeof step.description === "string" ? step.description : "",
    observed_data:
      step.observed_data && typeof step.observed_data === "object"
        ? (step.observed_data as Record<string, unknown>)
        : null,
  }));
}

const STATUS: Record<string, { label: string; dot: string }> = {
  accepted: { label: "Ready to run", dot: "bg-success" },
  rejected: { label: "Rejected", dot: "bg-ink-muted" },
  pending: { label: "Needs your review", dot: "bg-warning" },
};

const ENV_LABEL: Record<string, string> = {
  macos: "on your Mac",
  windows: "on Windows",
  browser: "in the browser",
};

function suggestedCommand(skill: SavedSkill): string {
  return skill.name;
}

type SkillReviewCardProps = {
  skill: SavedSkill;
  onUpdate: (skill: SavedSkill) => void;
  warnings?: StepWarning[];
};

function SkillReviewCard({ skill, onUpdate, warnings = [] }: SkillReviewCardProps) {
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState<"accept" | "reject" | "save" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [draftName, setDraftName] = useState(skill.name);
  const [draftDescription, setDraftDescription] = useState(skill.description);
  const [draftSteps, setDraftSteps] = useState<SkillStep[]>(() =>
    parseSteps(skill.steps),
  );

  const steps = parseSteps(skill.steps);
  const isPending = skill.status === "pending";
  const isAccepted = skill.status === "accepted";

  async function handleAccept() {
    setBusy("accept");
    setError(null);
    try {
      const response = await acceptSkill(skill.id);
      onUpdate(response.skill);
    } catch (actionError) {
      setError(
        actionError instanceof ApiError
          ? actionError.message
          : "Could not accept this skill. Please try again.",
      );
    } finally {
      setBusy(null);
    }
  }

  async function handleReject() {
    setBusy("reject");
    setError(null);
    try {
      const response = await rejectSkill(skill.id);
      onUpdate(response.skill);
    } catch (actionError) {
      setError(
        actionError instanceof ApiError
          ? actionError.message
          : "Could not reject this skill. Please try again.",
      );
    } finally {
      setBusy(null);
    }
  }

  async function handleSaveEdit() {
    setBusy("save");
    setError(null);
    try {
      const response = await editSkill(skill.id, {
        name: draftName.trim(),
        description: draftDescription.trim(),
        steps: draftSteps.map((step) => ({
          step_number: step.step_number,
          action: step.action,
          description: step.description,
          observed_data: step.observed_data ?? null,
        })),
      });
      onUpdate(response.skill);
      setEditing(false);
    } catch (actionError) {
      setError(
        actionError instanceof ApiError
          ? actionError.message
          : "Could not save your changes. Please try again.",
      );
    } finally {
      setBusy(null);
    }
  }

  function startEditing() {
    setDraftName(skill.name);
    setDraftDescription(skill.description);
    setDraftSteps(parseSteps(skill.steps));
    setEditing(true);
    setError(null);
  }

  function cancelEditing() {
    setEditing(false);
    setError(null);
  }

  return (
    <li className="py-6">
      <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2">
        <div className="min-w-0 flex-1">
          {editing ? (
            <Input
              value={draftName}
              onChange={(event) => setDraftName(event.target.value)}
              aria-label="Workflow name"
              className="font-medium"
            />
          ) : (
            <p className="font-heading text-[1.375rem] font-bold leading-tight tracking-[-0.03em] text-ink">
              {skill.name}
            </p>
          )}
          <p className="mt-1.5 font-mono text-caption text-ink-muted">
            {ENV_LABEL[skill.environment] ?? skill.environment} · {steps.length}{" "}
            {steps.length === 1 ? "step" : "steps"} · {skill.confidence}{" "}
            confidence
          </p>
        </div>
        <span className="flex shrink-0 items-center gap-2 text-small text-ink-secondary">
          <span
            aria-hidden="true"
            className={cn("h-1.5 w-1.5 rounded-full", (STATUS[skill.status] ?? STATUS.pending).dot)}
          />
          {(STATUS[skill.status] ?? STATUS.pending).label}
        </span>
      </div>

      {editing ? (
        <textarea
          value={draftDescription}
          onChange={(event) => setDraftDescription(event.target.value)}
          aria-label="Workflow description"
          rows={3}
          className={cn(
            "mt-3 w-full rounded-md border border-line bg-surface px-4 py-3 text-small text-ink",
            "placeholder:text-ink-muted transition-colors duration-200",
            "focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent-soft",
          )}
        />
      ) : (
        <p className="mt-3 max-w-xl text-small text-ink-secondary">{skill.description}</p>
      )}

      <div className="mt-5 flex flex-col gap-3">
        <p className="text-small font-medium text-ink-secondary">
          Steps it learned
        </p>
        {warnings.length > 0 && (
          <p className="max-w-xl text-small text-warning">
            {warnings.length === 1 ? "One step" : `${warnings.length} steps`} may not run as
            written. Edit {warnings.length === 1 ? "it" : "them"} before accepting.
          </p>
        )}
        <ol className="flex flex-col gap-2.5">
          {(editing ? draftSteps : steps).map((step, index) => (
            <li
              key={step.step_number}
              className="grid grid-cols-[1.5rem_1fr] items-baseline gap-x-3"
            >
              <span className="text-right font-mono text-caption text-ink-muted">
                {step.step_number}
              </span>
              <div>
              {editing ? (
                <textarea
                  value={draftSteps[index]?.description ?? ""}
                  onChange={(event) => {
                    const next = [...draftSteps];
                    next[index] = {
                      ...next[index],
                      description: event.target.value,
                    };
                    setDraftSteps(next);
                  }}
                  aria-label={`Step ${step.step_number} description`}
                  rows={2}
                  className={cn(
                    "w-full rounded-md border border-line bg-surface px-3 py-2 text-small text-ink",
                    "focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent-soft",
                  )}
                />
              ) : (
                <p className="text-[15px] text-ink">{step.description}</p>
              )}
              {warnings
                .filter((w) => w.step_number === step.step_number)
                .map((w) => (
                  <p key={w.message} className="mt-1 text-small text-warning" role="status">
                    {w.message}
                  </p>
                ))}
              </div>
            </li>
          ))}
        </ol>
      </div>

      {skill.environment === "browser" && (skill.success_criteria?.length ?? 0) > 0 && (
        <div className="mt-5">
          <p className="text-small font-medium text-ink-secondary">Done when</p>
          <ul className="mt-1.5 space-y-1 text-[15px] text-ink">
            {skill.success_criteria!.map((criterion) => (
              <li key={criterion}>{criterion}</li>
            ))}
          </ul>
        </div>
      )}

      {error && (
        <p className="mt-3 text-small text-error" role="alert">
          {error}
        </p>
      )}

      <div className="mt-6 flex flex-wrap gap-2">
        {editing ? (
          <>
            <Button
              size="sm"
              onClick={handleSaveEdit}
              disabled={busy !== null || !draftName.trim()}
            >
              {busy === "save" ? "Saving…" : "Save changes"}
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={cancelEditing}
              disabled={busy !== null}
            >
              Cancel
            </Button>
          </>
        ) : (
          <>
            {isPending && (
              <>
                <Button
                  size="sm"
                  onClick={handleAccept}
                  disabled={busy !== null}
                >
                  {busy === "accept" ? "Accepting…" : "Accept"}
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={handleReject}
                  disabled={busy !== null}
                >
                  {busy === "reject" ? "Rejecting…" : "Reject"}
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={startEditing}
                  disabled={busy !== null}
                >
                  Edit
                </Button>
              </>
            )}
            {isAccepted && (
              <Button
                size="sm"
                href={`/app?command=${encodeURIComponent(suggestedCommand(skill))}`}
              >
                Run in chat
              </Button>
            )}
          </>
        )}
      </div>
    </li>
  );
}

/**
 * Success state of the teaching flow — Phase A (skill review + accept).
 *
 * Renders what the backend returned and lets the user accept, reject, or
 * edit candidate skills before CopyCat can run them from the dashboard.
 */
export function TeachSuccess({ result }: { result: UploadVideoResponse }) {
  const {
    analysis,
    frames_extracted,
    saved_skills,
    privacy_filter_applied,
    step_warnings,
    source,
  } = result;
  const fromDescription = source === "voice" || source === "text";
  const [skills, setSkills] = useState<SavedSkill[]>(saved_skills);

  function updateSkill(updated: SavedSkill) {
    setSkills((current) =>
      current.map((skill) => (skill.id === updated.id ? updated : skill)),
    );
  }

  const acceptedSkills = skills.filter((skill) => skill.status === "accepted");

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-3">
        <p className="text-small font-medium text-ink-secondary">
          {fromDescription ? "From your description" : "Learned from your recording"}
        </p>
        <h2 className="font-heading text-[clamp(1.5rem,3.2vw,2rem)] font-bold leading-[1.1] tracking-[-0.03em] text-ink">
          {analysis.goal || "CopyCat understood your workflow"}
        </h2>
        <p className="max-w-xl text-small text-ink-secondary">
          {fromDescription
            ? "CopyCat turned your description into a draft skill. CopyCat can only run skills you accept."
            : `CopyCat watched your recording (${frames_extracted} ${
                frames_extracted === 1 ? "moment" : "moments"
              } examined) and broke it into steps. CopyCat can only run skills you accept.`}
        </p>
        {privacy_filter_applied && (
          <p className="max-w-xl text-small text-ink-secondary" role="status">
            {PRIVACY_STATUS_MESSAGE}
          </p>
        )}
      </div>

      {skills.length > 0 ? (
        <ul className="divide-y divide-line border-y border-line">
          {skills.map((skill) => (
            <SkillReviewCard
              key={skill.id}
              skill={skill}
              onUpdate={updateSkill}
              warnings={(step_warnings ?? []).filter((w) => w.skill_name === skill.name)}
            />
          ))}
        </ul>
      ) : (
        <p className="border-y border-dashed border-line py-8 text-small text-ink-secondary">
          CopyCat couldn&rsquo;t identify a complete multi-step workflow. Try
          describing the full sequence, including the decisions in between, or
          upload a recording.
        </p>
      )}

      <div className="flex flex-wrap items-center gap-3">
        {acceptedSkills.length > 0 && (
          <Button
            size="sm"
            href={`/app?command=${encodeURIComponent(suggestedCommand(acceptedSkills[0]))}`}
          >
            Try accepted skill
          </Button>
        )}
        <Button variant="secondary" size="sm" href="/app/teach">
          Teach another workflow
        </Button>
        <Button variant="secondary" size="sm" href="/app/skills">
          See all skills
        </Button>
      </div>
    </div>
  );
}
