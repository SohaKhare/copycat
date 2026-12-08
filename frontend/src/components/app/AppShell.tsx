"use client";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { IconMenu, IconX } from "@/components/ui/Icons";
import { AccountBadge } from "./AccountBadge";
import { SidebarNav } from "./SidebarNav";

/**
 * Application shell (DESIGN.md v2 §5).
 *
 * Desktop (lg+): a 248px left rail beside the content. Below lg: a slim top bar
 * opens the same rail as a slide-over drawer, closed by the close button, the
 * overlay, Escape, or navigating.
 */

function Brand({ className }: { className?: string }) {
  return (
    <Link href="/app" className={className}>
      <span
        aria-hidden="true"
        className="flex h-6 w-6 items-center justify-center rounded-md bg-accent text-caption font-bold text-on-accent"
      >
        C
      </span>
      <span className="text-body-lg font-semibold text-ink">CopyCat</span>
    </Link>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const pathname = usePathname();
  const [prevPathname, setPrevPathname] = useState(pathname);

  // Close the drawer on navigation. Adjusting state during render is the
  // React-recommended alternative to an effect keyed on the path.
  if (pathname !== prevPathname) {
    setPrevPathname(pathname);
    setDrawerOpen(false);
  }

  useEffect(() => {
    if (!drawerOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDrawerOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [drawerOpen]);

  useEffect(() => {
    document.body.style.overflow = drawerOpen ? "hidden" : "";
    return () => {
      document.body.style.overflow = "";
    };
  }, [drawerOpen]);

  return (
    <div className="flex w-full flex-1 flex-col lg:flex-row">
      {/* Mobile top bar */}
      <header className="sticky top-0 z-40 flex h-12 items-center justify-between border-b border-line bg-cream px-3 lg:hidden">
        <Brand className="flex items-center gap-2 px-1" />
        <button
          type="button"
          onClick={() => setDrawerOpen(true)}
          aria-label="Open menu"
          aria-expanded={drawerOpen}
          className="flex h-10 w-10 items-center justify-center rounded-md text-ink transition-colors duration-150 hover:bg-hover"
        >
          <IconMenu className="h-5 w-5" />
        </button>
      </header>

      {/* Desktop rail */}
      <aside className="sticky top-0 hidden h-dvh w-[248px] shrink-0 flex-col border-r border-line bg-beige lg:flex">
        <Brand className="flex items-center gap-2 px-5 py-4" />
        <SidebarNav className="flex-1" />
        <AccountBadge />
      </aside>

      {/* Mobile drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-black/40"
            aria-hidden="true"
            onClick={() => setDrawerOpen(false)}
          />
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Menu"
            className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col border-r border-line bg-beige shadow-soft"
          >
            <div className="flex items-center justify-between pr-2">
              <Brand className="flex items-center gap-2 px-5 py-4" />
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                aria-label="Close menu"
                className="flex h-10 w-10 items-center justify-center rounded-md text-ink transition-colors duration-150 hover:bg-hover"
              >
                <IconX className="h-5 w-5" />
              </button>
            </div>
            <SidebarNav
              className="flex-1"
              onNavigate={() => setDrawerOpen(false)}
            />
            <AccountBadge />
          </div>
        </div>
      )}

      <main className="min-w-0 flex-1">{children}</main>
    </div>
  );
}
