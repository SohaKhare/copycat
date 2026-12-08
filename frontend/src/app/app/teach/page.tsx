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
        className="mb-3 inline-block text-small font-medium text-ink-secondary hover:text-ink"
      >
        ← Skills
      </Link>
      <PageHeader
        title="New skill"
        description="Show CopyCat a workflow with a screen recording, or describe it by voice or text."
      />

      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_260px]">
        <TeachUpload />

        <aside aria-labelledby="teach-tips" className="text-small text-ink-secondary">
          <h2 id="teach-tips" className="mb-2 text-small font-semibold text-ink">
            For best results
          </h2>
          <ul className="flex list-disc flex-col gap-1.5 pl-4">
            {TIPS.map((tip) => (
              <li key={tip}>{tip}</li>
            ))}
          </ul>
        </aside>
      </div>
    </PageContainer>
  );
}
