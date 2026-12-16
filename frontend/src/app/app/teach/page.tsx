import type { Metadata } from "next";
import Link from "next/link";
import { PageContainer, PageHeader } from "@/components/app/PageHeader";
import { TeachUpload } from "@/components/teach/TeachUpload";

export const metadata: Metadata = {
  title: "New skill",
};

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

      <TeachUpload />
    </PageContainer>
  );
}
