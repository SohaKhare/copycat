import type { ReactNode } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/Button";

/**
 * Landing page (DESIGN.md v2 §9): one headline, a look at the real app, three
 * steps, and the clone-and-run commands. Same tokens as the app.
 */

const GITHUB_URL = "https://github.com/SohaKhare/copycat";

const STEPS = [
  {
    title: "Show it",
    body: "Record your screen while you do a task once, or just describe it by voice or text.",
  },
  {
    title: "Review it",
    body: "CopyCat turns it into steps you can read, edit and accept. Personal details in recordings are hidden first.",
  },
  {
    title: "Ask for it",
    body: "From then on, say what you want in chat. CopyCat runs the skill on your Mac, Windows PC or in the browser.",
  },
];

const QUICK_START = `git clone ${GITHUB_URL}.git
cd copycat/backend && uv sync && uv run uvicorn backend.main:app --app-dir src
cd ../frontend && npm install && npm run dev`;

function Brand() {
  return (
    <Link href="/" className="flex items-center gap-2">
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

/** A static, theme-aware sketch of the chat screen. */
function ChatPreview(): ReactNode {
  return (
    <div
      aria-hidden="true"
      className="mx-auto w-full max-w-xl rounded-xl border border-line bg-surface p-5 shadow-soft"
    >
      <div className="flex justify-end">
        <p className="rounded-xl rounded-br-sm bg-accent-soft px-3.5 py-2 text-base text-ink">
          Sort my PDFs by subject
        </p>
      </div>
      <div className="mt-4 flex gap-3">
        <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-accent text-caption font-bold text-on-accent">
          C
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-base text-ink">
            Done. I sorted <strong>12 PDFs</strong> from Downloads into subject
            folders.
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg border border-line bg-surface px-3 py-2">
            <span className="rounded-md bg-success/15 px-2 py-0.5 text-caption font-medium text-success">
              ✓ Succeeded
            </span>
            <span className="text-small font-medium text-ink">Sort PDFs by subject</span>
            <span className="rounded-md bg-hover px-2 py-0.5 text-caption font-medium text-ink-secondary">
              Runs on your Mac
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function Home() {
  return (
    <>
      <header className="border-b border-line">
        <div className="mx-auto flex h-14 w-full max-w-5xl items-center justify-between px-4 md:px-6">
          <Brand />
          <nav aria-label="Site" className="flex items-center gap-2">
            <Button href={GITHUB_URL} external variant="ghost" size="sm">
              GitHub
            </Button>
            <Button href="/app" size="sm">
              Open app
            </Button>
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl px-4 md:px-6">
        <section className="py-16 text-center md:py-24">
          <h1 className="mx-auto max-w-2xl text-hero text-ink">
            Teach your computer a task once. Then just ask.
          </h1>
          <p className="mx-auto mt-4 max-w-xl text-body-lg text-ink-secondary">
            Show CopyCat a workflow, or describe it. It learns the steps and
            runs them for you from a chat.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            <Button href="/app" size="lg">
              Open the app
            </Button>
            <Button href="#run-it" variant="secondary" size="lg">
              Run it yourself
            </Button>
          </div>
          <div className="mt-14">
            <ChatPreview />
          </div>
        </section>

        <section aria-labelledby="how" className="border-t border-line py-16">
          <h2 id="how" className="text-h2 text-ink">
            How it works
          </h2>
          <ol className="mt-8 grid gap-8 md:grid-cols-3">
            {STEPS.map((step, index) => (
              <li key={step.title}>
                <span className="flex h-7 w-7 items-center justify-center rounded-full bg-accent-soft text-small font-semibold text-accent">
                  {index + 1}
                </span>
                <h3 className="mt-3 text-body-lg text-ink">{step.title}</h3>
                <p className="mt-1 text-base text-ink-secondary">{step.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="run-it" aria-labelledby="run" className="border-t border-line py-16">
          <h2 id="run" className="text-h2 text-ink">
            Run it on your machine
          </h2>
          <p className="mt-2 max-w-xl text-base text-ink-secondary">
            CopyCat works with files on your own computer, so you run it
            yourself. You&apos;ll need a free Supabase project and an API key
            for any AI provider. The README walks through setup.
          </p>
          <pre className="mt-6 overflow-x-auto rounded-lg border border-line bg-surface p-4 font-mono text-small text-ink">
            {QUICK_START}
          </pre>
          <div className="mt-4">
            <Button href={GITHUB_URL} external variant="secondary" size="sm">
              Read the README on GitHub
            </Button>
          </div>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto flex w-full max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-6 text-small text-ink-secondary md:px-6">
          <Brand />
          <p>Open source on GitHub</p>
        </div>
      </footer>
    </>
  );
}
