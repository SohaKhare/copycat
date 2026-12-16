import { Button } from "@/components/ui/Button";
import { Wordmark } from "@/components/ui/Brand";
import { LandingMotion } from "@/components/landing/LandingMotion";
import { ReplayDemo } from "@/components/landing/ReplayDemo";

/**
 * Landing page. One idea: a copy has an original. Ink is what you showed,
 * cocoa is what CopyCat did. The headline is plain; the demo does the talking.
 */

const GITHUB_URL = "https://github.com/SohaKhare/copycat";

const SAFETY = [
  {
    title: "You see the plan first",
    body: "Before CopyCat moves, renames, copies, zips or deletes anything, it lists each step and waits for you to press Run.",
  },
  {
    title: "Every step is checked",
    body: "After each file step it looks at the disk to confirm it happened, and stops at the first one that didn't.",
  },
  {
    title: "Undo the whole run",
    body: "A run that changed files can be undone from the chat or from Activity. Anything that changed since is left alone, and it tells you why.",
  },
  {
    title: "Deleting means trash",
    body: "Deleted items go to a trash folder inside your workspace, so you can get them back.",
  },
];

const QUICK_START = `git clone ${GITHUB_URL}.git
cd copycat/backend && uv sync && uv run uvicorn backend.main:app --app-dir src
cd ../frontend && npm install && npm run dev`;

export default function Home() {
  return (
    <LandingMotion>
      <noscript>
        <style>{`.landing [data-hero-title],.landing [data-reveal-lines]{visibility:visible!important}.landing [data-hero-fade],.landing [data-row],.landing [data-reveal]{opacity:1!important;transform:none!important}`}</style>
      </noscript>
      <header>
        <div className="mx-auto flex h-16 w-full max-w-6xl items-center justify-between px-4 md:px-8">
          <Wordmark />
          <nav aria-label="Site" className="flex items-center gap-1">
            <Button href={GITHUB_URL} external variant="ghost" size="sm">
              GitHub
            </Button>
            <Button href="/app" size="sm">
              Open app
            </Button>
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl px-4 md:px-8">
        <section className="pt-14 pb-12 md:pt-24 md:pb-16">
          <h1 data-hero-title className="max-w-[15ch] text-[clamp(2.75rem,8vw,5.75rem)] leading-[0.98] text-ink">
            Do the chore once. Then just ask for it.
          </h1>
          <p data-hero-fade className="mt-6 max-w-xl text-[18px] leading-7 text-ink-secondary">
            Record your screen, or describe the task by voice or text. CopyCat
            writes down the steps, lets you edit them, and repeats them on your
            Mac, your Windows PC or in your browser.
          </p>
          <div data-hero-fade className="mt-8 flex flex-wrap gap-3">
            <Button href="/app" size="lg">
              Open the app
            </Button>
            <Button href="#run-it" variant="secondary" size="lg">
              Run it yourself
            </Button>
          </div>
        </section>

        <section aria-label="Demo" className="pb-14 md:pb-16">
          <ReplayDemo />
        </section>

        <section
          aria-labelledby="watch"
          className="grid gap-10 border-t border-line py-14 md:grid-cols-[1fr_2fr] md:py-20"
        >
          <div>
            <h2 id="watch" data-reveal-lines className="max-w-[12ch] text-[clamp(1.75rem,3.6vw,2.5rem)] leading-[1.05] text-ink">
              Watch it do a chore.
            </h2>
            <p data-reveal className="mt-4 max-w-sm text-[16px] leading-6 text-ink-secondary">
              Recorded in the real app, not a mock-up: describe the chore, check
              the plan, run it, and undo it from Activity.
            </p>
          </div>
          <video
            data-reveal
            className="aspect-video w-full self-start rounded-xl border border-line bg-surface"
            controls
            playsInline
            muted
            preload="none"
            poster="/demo/copycat-demo-poster.jpg"
            aria-label="CopyCat sorting PDFs into folders: describe the chore, review the plan, run it, then undo it from Activity"
          >
            <source src="/demo/copycat-demo.mp4" type="video/mp4" />
          </video>
        </section>

        <section
          aria-labelledby="safe"
          className="grid gap-10 border-t border-line py-14 md:grid-cols-[1fr_2fr] md:py-20"
        >
          <h2 id="safe" data-reveal-lines className="max-w-[12ch] text-[clamp(1.75rem,3.6vw,2.5rem)] leading-[1.05] text-ink">
            Nothing changes behind your back.
          </h2>
          <dl className="divide-y divide-line border-y border-line">
            {SAFETY.map((item) => (
              <div key={item.title} data-row className="grid gap-1 py-5 md:grid-cols-[14rem_1fr] md:gap-8">
                <dt className="text-[17px] font-semibold text-ink">{item.title}</dt>
                <dd className="max-w-lg text-[16px] leading-6 text-ink-secondary">{item.body}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section
          id="run-it"
          aria-labelledby="run"
          className="grid gap-10 border-t border-line py-14 md:grid-cols-[1fr_2fr] md:py-20"
        >
          <div>
            <h2 id="run" data-reveal-lines className="text-[clamp(1.75rem,3.6vw,2.5rem)] leading-[1.05] text-ink">
              Run it yourself.
            </h2>
            <p data-reveal className="mt-4 max-w-sm text-[16px] leading-6 text-ink-secondary">
              CopyCat works on files on your own computer, so you run it
              yourself. You need a free Supabase project and an API key from
              any supported AI provider.
            </p>
            <div data-reveal className="mt-5">
              <Button href={GITHUB_URL} external variant="secondary" size="sm">
                Read the README
              </Button>
            </div>
          </div>
          <pre data-reveal className="self-start overflow-x-auto rounded-xl border border-line bg-surface p-5 font-mono text-small leading-6 text-ink">
            {QUICK_START}
          </pre>
        </section>
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-6 text-small text-ink-secondary md:px-8">
          <Wordmark />
          <p>Free and open source</p>
        </div>
      </footer>
    </LandingMotion>
  );
}
