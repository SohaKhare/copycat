import type { Metadata } from "next";
import { PageContainer, PageHeader } from "@/components/app/PageHeader";
import { SettingsView } from "@/components/settings/SettingsView";

export const metadata: Metadata = {
  title: "Settings",
};

export default function SettingsPage() {
  return (
    <PageContainer>
      <PageHeader title="Settings" description="Providers, folders and how CopyCat behaves on this device." />
      <SettingsView />
    </PageContainer>
  );
}
