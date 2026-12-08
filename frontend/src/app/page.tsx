import { Button } from "@/components/ui/Button";
import { Orb, Wordmark } from "@/components/ui/Brand";

/**
 * Landing page (DESIGN.md v2 §9). Flat, left-aligned, no gradients: a headline,
 * a real look at what CopyCat records and replays, three steps, quick start.
 */

const GITHUB_URL = "https://github.com/SohaKhare/copycat";

const STEPS = [
  {
    title: "Show it",
    body: "Record your screen while you do the task once, or describe it by voice or text. Personal details in recordings are hidden first.",
  },
  {
    title: "Review the steps",
    body: "CopyCat writes what it saw as plain steps you can read, edit and accept before anything runs.",
  },
  {
    title: "Ask for it",
    body: "Say what you want in chat. It runs on your Mac, Windows PC or in the browser, the same way every time.",
  },
];

const QUICK_START = `git clone ${GITHUB_URL}.git
cd copycat/backend && uv sync && uv run uvicorn backend.main:app --app-dir src
cd ../frontend && npm install && npm run dev`;

const RECORDED = [
  "Open Finder → Downloads",
  "Filter by kind: PDF",
  "Read the first page of each file",
  "Move each into ~/Documents/Study/<subject>",
];

/** A static sketch of a taught skill and the chat that runs it. */
function SkillPreview() {
  return (
    <div
      aria-hidden="true"
      className="overflow-hidden rounded-lg border border-line bg-surface text-left"
    >
      <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
        <span className="text-small font-medium text-ink">Sort PDFs by subject</span>
        <span className="rounded-md bg-hover px-2 py-0.5 font-mono text-caption text-ink-secondary">
          macOS
        </span>
      </div>
      <ol className="divide-y divide-line">
        {RECORDED.map((step, index) => (
          <li key={step} className="flex gap-3 px-4 py-2.5 text-small text-ink">
            <span className="w-4 shrink-0 font-mono text-caption leading-5 text-ink-muted">
              {index + 1}
            </span>
            {step}
          </li>
        ))}
      </ol>
      <div className="border-t border-line bg-cream px-4 py-3">
        <p className="rounded-lg bg-accent-soft px-3 py-2 text-small text-ink">
          Sort my PDFs by subject
        </p>
        <div className="mt-3 flex gap-2.5">
          <Orb className="mt-0.5 h-5 w-5" />
          <p className="text-small text-ink">
            Moved <strong>12 PDFs</strong> into 4 subject folders.
          </p>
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
          <Wordmark />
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
        <section className="grid items-center gap-12 py-16 md:grid-cols-[1.05fr_1fr] md:py-24">
          <div>
            <h1 className="text-[clamp(2.25rem,5.5vw,3.5rem)] font-semibold leading-[1.08] tracking-[-0.025em] text-ink">
              Show it once.
              <br />
              <span className="text-accent">It does the rest.</span>
            </h1>
            <p className="mt-5 max-w-md text-body-lg text-ink-secondary">
              Record a task on your computer one time. CopyCat turns it into
              steps you can read and edit, then repeats them whenever you ask.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Button href="/app" size="lg">
                Get started
              </Button>
              <Button href="#run-it" variant="secondary" size="lg">
                Run it yourself
              </Button>
            </div>
            <p className="mt-6 text-small text-ink-muted">
              Open source. Your files stay on your machine.
            </p>
          </div>
          <SkillPreview />
        </section>

        <section aria-labelledby="how" className="border-t border-line py-16">
          <h2 id="how" className="text-h2 text-ink">
            How it works
          </h2>
          <ol className="mt-8 grid gap-8 md:grid-cols-3">
            {STEPS.map((step, index) => (
              <li key={step.title} className="border-t border-ink pt-4">
                <span className="font-mono text-caption text-ink-muted">
                  0{index + 1}
                </span>
                <h3 className="mt-2 text-body-lg text-ink">{step.title}</h3>
                <p className="mt-1 text-base text-ink-secondary">{step.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="run-it" aria-labelledby="run" className="border-t border-line py-16">
          <h2 id="run" className="text-h2 text-ink">
            Run it yourself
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
          <Wordmark />
          <p>Open source on GitHub</p>
        </div>
      </footer>
    </>
  );
}
