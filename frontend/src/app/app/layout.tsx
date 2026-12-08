import { AppShell } from "@/components/app/AppShell";
import { AuthGate } from "@/components/app/AuthGate";
import { ChatsProvider } from "@/components/app/ChatsProvider";

/**
 * Application layout: sign-in gate, shared chat list, then the shell (left rail
 * + content). The landing page keeps the root layout untouched.
 */
export default function AppLayout({ children }: LayoutProps<"/app">) {
  return (
    <AuthGate>
      <ChatsProvider>
        <AppShell>{children}</AppShell>
      </ChatsProvider>
    </AuthGate>
  );
}
