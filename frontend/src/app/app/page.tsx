import type { Metadata } from "next";
import { Suspense } from "react";
import { ChatView } from "@/components/chat/ChatView";

export const metadata: Metadata = {
  title: "Chat",
};

/** Chat is home: after sign-in people land in a conversation. */
export default function HomePage() {
  return (
    <Suspense>
      <ChatView />
    </Suspense>
  );
}
