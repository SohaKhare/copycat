import type { Metadata } from "next";
import Link from "next/link";
import { PageContainer, PageHeader } from "@/components/app/PageHeader";
import { TeachUpload } from "@/components/teach/TeachUpload";

export const metadata: Metadata = {
  title: "New skill",
};

const TIPS = [
  "Start with the task already prepared.",
  "Show it in a recording, or describe the steps out loud.",
  "Include the important decisions and steps.",
  "Skip unrelated actions.",
];

/**
 * New skill: show CopyCat a workflow (screen recording) or describe it, then
 * review what it understood and accept it.
 */
export default function TeachPage() {
  return (
    <PageContainer>
      <Link
        href="/app/skills"
        className="mb-4 inline-block text-small font-medium text-ink-secondary transition-colors hover:text-ink"
      >
        ← Skills
      </Link>
      <PageHeader
        title="New skill"
        description="Show CopyCat a workflow with a screen recording, or describe it by voice or text."
      />

      <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_240px]">
        <TeachUpload />

        <aside aria-labelledby="teach-tips" className="lg:pt-1">
          <h2
            id="teach-tips"
            className="text-small font-medium text-ink-secondary"
            style={{ fontFamily: "inherit", letterSpacing: 0, fontWeight: 500 }}
          >
            For best results
          </h2>
          <ol className="mt-3 divide-y divide-line border-y border-line text-small text-ink">
            {TIPS.map((tip, index) => (
              <li key={tip} className="grid grid-cols-[1.25rem_1fr] gap-x-2 py-2.5">
                <span className="font-mono text-caption text-ink-muted">{index + 1}</span>
                <span>{tip}</span>
              </li>
            ))}
          </ol>
        </aside>
      </div>
    </PageContainer>
  );
}
