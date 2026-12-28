"use client";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import type { PlanPreviewItem, PlanPreviewStep } from "@/lib/api";

/**
 * "Here's what I'll do": the plan shown before anything changes, with the
 * problems preflight found. Run executes exactly this plan.
 */

const ENV_LABEL: Record<string, string> = {
  macos: "Mac",
  windows: "Windows",
  browser: "Browser",
};

function label(step: PlanPreviewStep): string {
  if (step.description && step.description !== step.action) return step.description;
  const text = step.action.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** The paths a step touches, e.g. "a.pdf → Study/OS". */
function target(step: PlanPreviewStep): string | null {
  const p = step.parameters as Record<string, string | undefined>;
  switch (step.action) {
    case "move_file":
    case "copy_file":
      return p.source_path && p.destination_folder
        ? `${p.source_path} → ${p.destination_folder}`
        : null;
    case "move_matching_files":
      return p.source_folder && p.pattern && p.destination_folder
        ? `${p.source_folder}/${p.pattern} → ${p.destination_folder}`
        : null;
    case "rename_file":
      return p.file_path && p.new_name ? `${p.file_path} → ${p.new_name}` : null;
    case "rename_folder":
      return p.folder_path && p.new_name ? `${p.folder_path} → ${p.new_name}` : null;
    case "create_folder":
    case "zip_folder":
    case "find_folder":
      return p.folder_path ?? null;
    case "find_file":
      return p.file_path ?? null;
    case "delete_to_trash":
    case "verify_exists":
      return p.path ?? null;
    default:
      return null;
  }
}

export function PlanPreviewCard({
  plans,
  onRun,
  onCancel,
}: {
  plans: PlanPreviewItem[];
  onRun: () => void;
  onCancel: () => void;
}) {
  const warnings = plans.reduce((n, plan) => n + plan.warnings.length, 0);
  const browserOnly = plans.every((plan) => plan.environment.toLowerCase() === "browser");

  return (
    <div className="min-w-0 flex-1">
      <p className="text-base text-ink">
        {browserOnly
          ? "Here\u2019s what I\u2019ll do. Nothing has run yet."
          : "Here\u2019s what I\u2019ll do. Nothing has changed yet."}
      </p>

      {plans.map((plan) => (
        <div
          key={`${plan.skill_id}-${plan.skill_name}`}
          className="mt-3 overflow-hidden rounded-lg border border-line bg-surface"
        >
          <div className="flex items-center justify-between gap-2 border-b border-line px-4 py-2.5">
            <span className="truncate text-small font-medium text-ink">
              {plan.skill_name}
            </span>
            <Badge>{ENV_LABEL[plan.environment] ?? plan.environment}</Badge>
          </div>

          {plan.environment.toLowerCase() === "browser" && (plan.sites?.length ?? 0) > 0 && (
            <div className="border-b border-line px-4 py-2.5">
              <p className="text-caption text-ink-muted">Will only open</p>
              <p className="mt-0.5 break-all font-mono text-small text-ink">
                {plan.sites!.join("  ·  ")}
              </p>
            </div>
          )}

          {plan.environment.toLowerCase() === "browser" && plan.steps.length === 0 ? (
            <p className="px-4 py-3 text-small text-ink-secondary">{plan.goal}</p>
          ) : (
            <ol className="divide-y divide-line">
              {plan.steps.map((step) => {
                const path = target(step);
                return (
                  <li key={step.step_number} className="flex gap-3 px-4 py-2.5 text-small">
                    <span className="w-4 shrink-0 font-mono text-caption leading-5 text-ink-muted">
                      {step.step_number}
                    </span>
                    <div className="min-w-0 flex-1">
                      <span className="text-ink">{label(step)}</span>
                      {step.action === "delete_to_trash" && (
                        <Badge tone="warning" className="ml-2">
                          Goes to trash, recoverable
                        </Badge>
                      )}
                      {path && (
                        <p className="mt-0.5 break-all font-mono text-caption text-ink-secondary">
                          {path}
                        </p>
                      )}
                    </div>
                  </li>
                );
              })}
            </ol>
          )}

          {(plan.success_criteria?.length ?? 0) > 0 && (
            <div className="border-t border-line px-4 py-2.5">
              <p className="text-caption text-ink-muted">Done when</p>
              <ul className="mt-1 space-y-0.5 text-small text-ink">
                {plan.success_criteria!.map((criterion) => (
                  <li key={criterion}>{criterion}</li>
                ))}
              </ul>
            </div>
          )}

          {(plan.notes?.length ?? 0) > 0 && (
            <div className="border-t border-line bg-warning/10 px-4 py-2.5">
              <p className="text-small font-medium text-warning">Worth knowing</p>
              <ul className="mt-1 space-y-0.5 text-small text-ink">
                {plan.notes!.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </div>
          )}

          {plan.warnings.length > 0 && (
            <div className="border-t border-line bg-warning/10 px-4 py-2.5">
              <p className="text-small font-medium text-warning">Heads up</p>
              <ul className="mt-1 space-y-0.5 text-small text-ink">
                {plan.warnings.map((warning, index) => (
                  <li key={index}>
                    Step {warning.step_number}: {warning.message}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      ))}

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <Button size="sm" onClick={onRun}>
          {warnings > 0 ? "Run anyway" : "Run it"}
        </Button>
        <Button size="sm" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
        <span className="text-caption text-ink-muted">
          {browserOnly
            ? "It can\u2019t upload files or open other sites."
            : "You can undo this afterwards from Steps."}
        </span>
      </div>
    </div>
  );
}
