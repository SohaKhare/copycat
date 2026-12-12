"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, type ComponentType } from "react";
import { useChats } from "@/components/app/ChatsProvider";
import {
  IconActivity,
  IconChat,
  IconPlus,
  IconSliders,
  IconSparkles,
  IconX,
} from "@/components/ui/Icons";
import { cn } from "@/lib/utils";

/**
 * Left rail content (DESIGN.md v2 §5): four destinations, New chat, and the
 * recent chats. Used by the desktop rail and the mobile drawer.
 */

type NavItem = {
  href: string;
  label: string;
  icon: ComponentType<{ className?: string }>;
  /** Extra paths that should also light this item up. */
  also?: string[];
};

const ITEMS: NavItem[] = [
  { href: "/app", label: "Chat", icon: IconChat },
  { href: "/app/skills", label: "Skills", icon: IconSparkles, also: ["/app/teach"] },
  { href: "/app/activity", label: "Activity", icon: IconActivity },
  { href: "/app/settings", label: "Settings", icon: IconSliders },
];

function isActive(pathname: string, item: NavItem): boolean {
  if (item.href === "/app") return pathname === "/app";
  return [item.href, ...(item.also ?? [])].some((p) => pathname.startsWith(p));
}

const DAY = 86_400_000;

/** Today / Yesterday / Earlier, by when the chat was last used. */
function dayGroup(updatedAt: string, now: number): "Today" | "Yesterday" | "Earlier" {
  const startOfToday = new Date(now).setHours(0, 0, 0, 0);
  const time = new Date(updatedAt).getTime();
  if (time >= startOfToday) return "Today";
  if (time >= startOfToday - DAY) return "Yesterday";
  return "Earlier";
}

export function SidebarNav({
  onNavigate,
  className,
}: {
  /** Called after a link is chosen; closes the mobile drawer. */
  onNavigate?: () => void;
  className?: string;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { chats, activeId, openChat, removeChat } = useChats();
  // Grouping uses "now" once per mount; it only needs day precision.
  const [now] = useState(() => Date.now());

  function go(chatId: string | null) {
    openChat(chatId);
    if (pathname !== "/app") router.push("/app");
    onNavigate?.();
  }

  async function onDelete(chatId: string, title: string) {
    if (!window.confirm(`Delete “${title}”? This can’t be undone.`)) return;
    try {
      await removeChat(chatId);
    } catch {
      window.alert("Couldn’t delete that chat. Please try again.");
    }
  }

  return (
    <nav aria-label="Main" className={cn("flex min-h-0 flex-col", className)}>
      <ul className="flex flex-col gap-0.5 px-3">
        {ITEMS.map((item) => {
          const Icon = item.icon;
          const active = isActive(pathname, item);
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                onClick={onNavigate}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex h-9 items-center gap-2.5 rounded-md px-2.5 text-small font-medium transition-colors duration-150",
                  active
                    ? "bg-hover text-ink"
                    : "text-ink-secondary hover:bg-hover hover:text-ink",
                )}
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            </li>
          );
        })}
      </ul>

      <div className="mt-4 px-3">
        <button
          type="button"
          onClick={() => go(null)}
          className="flex h-9 w-full items-center gap-2 rounded-md bg-accent px-2.5 text-small font-medium text-on-accent transition-colors duration-150 hover:bg-accent-hover"
        >
          <IconPlus className="h-4 w-4" />
          New chat
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-3 pb-3">
        {chats === null && (
          <p className="px-2.5 py-2 text-small text-ink-muted">Loading…</p>
        )}
        {chats && chats.length === 0 && (
          <p className="px-2.5 py-2 text-small text-ink-muted">No chats yet.</p>
        )}
        {(["Today", "Yesterday", "Earlier"] as const).map((group) => {
          const rows = (chats ?? [])
            .slice(0, 30)
            .filter((chat) => dayGroup(chat.updated_at, now) === group);
          if (rows.length === 0) return null;
          return (
            <section key={group} className="mt-4 first:mt-5">
              <h2 className="px-2.5 pb-1 text-caption font-medium text-ink-muted" style={{ fontFamily: "inherit", letterSpacing: 0, fontWeight: 500 }}>
                {group}
              </h2>
              <ul>
                {rows.map((chat) => {
                  const current = pathname === "/app" && chat.id === activeId;
                  return (
                    <li key={chat.id} className="group relative">
                      <button
                        type="button"
                        onClick={() => go(chat.id)}
                        aria-current={current ? "true" : undefined}
                        className={cn(
                          "h-8 w-full truncate rounded-md px-2.5 pr-8 text-left text-small transition-colors duration-150",
                          current
                            ? "bg-accent-soft font-medium text-ink"
                            : "text-ink-secondary hover:bg-hover hover:text-ink",
                        )}
                      >
                        {chat.title}
                      </button>
                      <button
                        type="button"
                        onClick={() => void onDelete(chat.id, chat.title)}
                        aria-label={`Delete chat “${chat.title}”`}
                        className="absolute right-1 top-1/2 -translate-y-1/2 rounded p-1 text-ink-muted opacity-0 transition-opacity duration-150 hover:text-error focus-visible:opacity-100 group-hover:opacity-100"
                      >
                        <IconX className="h-3.5 w-3.5" />
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>
          );
        })}
      </div>
    </nav>
  );
}
